import asyncio
import random
import logging
import urllib.parse
import re
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout
from parser import parse_google_results
from config import MAX_RETRIES, REQUEST_DELAY_RANGE, CONCURRENCY_LIMIT, REQUEST_TIMEOUT

logger = logging.getLogger("google_scraper")

# ------------------------------------------------------------------
# Proxy Parser — supports all Webshare formats
# ------------------------------------------------------------------
def parse_proxies_content(content: str) -> list[str]:
    """
    Parses proxy list from multiple formats:
      - Downloaded list:  p.webshare.io:80:username:password
      - Block format (copied from dashboard): host / port / user / pass on separate lines
      - Standard:        user:pass@host:port  or  http://user:pass@host:port
    Returns list of proxy dicts for Playwright:
      { "server": "http://host:port", "username": "...", "password": "..." }
    """
    proxies = []

    # --- Try standard single-line format: host:port:user:pass ---
    for line in content.splitlines():
        line = line.strip()
        if not line:
            continue
        # Skip lines that look like emoji/country/time (not proxy data)
        if re.search(r'[\U0001F1E0-\U0001F1FF]', line):
            continue
        
        # Format: host:port:user:pass
        parts = line.split(":")
        if len(parts) == 4:
            host, port, user, pwd = [p.strip() for p in parts]
            if port.isdigit() and "." in host:
                proxies.append({
                    "server": f"http://{host}:{port}",
                    "username": user,
                    "password": pwd
                })
                continue

        # Format: http://user:pass@host:port
        if "@" in line:
            m = re.match(r'(?:https?://)?([^:]+):([^@]+)@([^:]+):(\d+)', line)
            if m:
                user, pwd, host, port = m.groups()
                proxies.append({
                    "server": f"http://{host}:{port}",
                    "username": user,
                    "password": pwd
                })
                continue

    # --- Try block format (copied from dashboard) ---
    if not proxies:
        lines = [l.strip() for l in content.splitlines() if l.strip()]
        i = 0
        while i < len(lines) - 3:
            host  = lines[i]
            port  = lines[i + 1]
            user  = lines[i + 2]
            pwd   = lines[i + 3]
            if "." in host and port.isdigit() and " " not in user and " " not in pwd:
                proxies.append({
                    "server":   f"http://{host}:{port}",
                    "username": user,
                    "password": pwd
                })
                i += 4
            else:
                i += 1

    # Deduplicate
    seen = set()
    unique = []
    for p in proxies:
        key = p["server"] + p.get("username", "")
        if key not in seen:
            seen.add(key)
            unique.append(p)

    return unique


# ------------------------------------------------------------------
# Scraper Engine — Playwright async with proxy rotation
# ------------------------------------------------------------------
class ScraperEngine:
    def __init__(self, proxy_list: list[dict], concurrency: int = CONCURRENCY_LIMIT):
        self.proxies         = proxy_list
        self.concurrency     = concurrency
        self.results         = []
        self.semaphore       = asyncio.Semaphore(concurrency)
        self._captcha_bad    = set()  # servers that returned CAPTCHA - avoid on retry

    def _pick_proxy(self, exclude: set = None) -> dict | None:
        if not self.proxies:
            return None
        avoid = (exclude or set()) | self._captcha_bad
        candidates = [
            p for p in self.proxies 
            if f"{p.get('username', '')}@{p['server']}" not in avoid
        ]
        if not candidates:
            # All proxies exhausted — fall back to any proxy
            candidates = self.proxies
        return random.choice(candidates)

    async def _fetch_with_playwright(
        self,
        playwright,
        query: str,
        page_num: int,
        attempt: int = 1,
        used_proxies: set = None
    ) -> str:
        if used_proxies is None:
            used_proxies = set()
        proxy = self._pick_proxy(exclude=used_proxies)
        if proxy:
            used_proxies.add(f"{proxy.get('username', '')}@{proxy['server']}")
        start_param = (page_num - 1) * 10
        url = f"https://www.google.com/search?q={urllib.parse.quote(query)}&start={start_param}&hl=en"

        # Random delay (jitter)
        await asyncio.sleep(random.uniform(*REQUEST_DELAY_RANGE))

        proxy_info = f"{proxy.get('username', '')}@{proxy['server']}" if proxy else "direct"
        logger.info(f"[Attempt {attempt}/{MAX_RETRIES}] Scraping '{query}' page {page_num} via {proxy_info}")

        browser = None
        try:
            browser_args = {
                "headless": True,
                "args": [
                    "--no-sandbox",
                    "--disable-blink-features=AutomationControlled",
                    "--disable-dev-shm-usage",
                ]
            }
            if proxy:
                browser_args["proxy"] = proxy

            browser = await playwright.chromium.launch(**browser_args)
            context = await browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
                viewport={"width": 1280, "height": 800},
                locale="en-US",
            )
            page = await context.new_page()

            # Block images/fonts/media to speed up loading
            await page.route(
                "**/*.{png,jpg,jpeg,gif,svg,woff,woff2,ttf,mp4,webm}",
                lambda route: route.abort()
            )

            response = await page.goto(url, wait_until="domcontentloaded", timeout=REQUEST_TIMEOUT * 1000)

            if response and response.status == 429:
                raise Exception("HTTP 429 Too Many Requests")

            # Wait for search results or detect CAPTCHA
            try:
                await page.wait_for_selector("div#search, div#rso, form#captcha-form", timeout=10000)
            except PlaywrightTimeout:
                pass  # Page may still have content

            html = await page.content()

            # Detect CAPTCHA / challenge
            if (
                "google.com/recaptcha" in html
                or "detected unusual traffic" in html
                or "/sorry/index" in page.url
                or "challenge" in page.url
            ):
                if proxy:
                    pkey = f"{proxy.get('username', '')}@{proxy['server']}"
                    self._captcha_bad.add(pkey)
                    logger.warning(f"Proxy {pkey} returned CAPTCHA - added to blacklist.")
                raise Exception(f"CAPTCHA/challenge detected at {page.url}")

            return html

        except Exception as e:
            if attempt < MAX_RETRIES:
                logger.warning(f"Retry {attempt} for '{query}' page {page_num}: {e}")
                if browser:
                    await browser.close()
                return await self._fetch_with_playwright(
                    playwright, query, page_num, attempt + 1, used_proxies=used_proxies
                )
            else:
                logger.error(f"Failed '{query}' page {page_num} after {MAX_RETRIES} attempts: {e}")
                return ""
        finally:
            if browser:
                try:
                    await browser.close()
                except Exception:
                    pass

    async def _scrape_query(self, playwright, query: str, pages_limit: int):
        async with self.semaphore:
            for page_num in range(1, pages_limit + 1):
                html = await self._fetch_with_playwright(playwright, query, page_num)
                if html:
                    page_results = parse_google_results(html, query, page_num)
                    if page_results:
                        self.results.extend(page_results)
                        logger.info(
                            f"[OK] Scraped {len(page_results)} results for '{query}' page {page_num}"
                        )
                    else:
                        logger.warning(
                            f"[WARN] No organic results parsed for '{query}' page {page_num} "
                            f"(HTML length: {len(html)})"
                        )
                else:
                    logger.error(f"[FAIL] Skipping '{query}' page {page_num} - all attempts failed.")

    async def run(self, queries: list[str], pages_limit: int = 1) -> list[dict]:
        async with async_playwright() as playwright:
            tasks = [
                self._scrape_query(playwright, query, pages_limit)
                for query in queries
            ]
            await asyncio.gather(*tasks)
        return self.results
