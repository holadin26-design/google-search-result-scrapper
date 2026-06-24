import urllib.parse
from bs4 import BeautifulSoup


def clean_google_url(url: str) -> str:
    """Strip Google redirect wrappers from a URL."""
    if not url:
        return ""
    if url.startswith("/url?"):
        parsed = urllib.parse.urlparse(url)
        qs = urllib.parse.parse_qs(parsed.query)
        if "q" in qs:
            return qs["q"][0]
    return url


def parse_google_results(html_content: str, query: str, page: int = 1) -> list[dict]:
    """
    Parses Google SERP HTML returned by Playwright (full JS-rendered page).
    Extracts Title, URL, Snippet, and Position from organic results.
    """
    soup = BeautifulSoup(html_content, "lxml")
    results = []

    # Playwright renders the full page — so Google's actual DOM is present.
    # Organic results live in #rso > div.g (or similar wrapper divs).
    # Each result block has:
    #   h3  — the page title
    #   a   — the link (closest ancestor or parent of h3)
    #   .VwiC3b / .yDqZjf / .MUFPAc — snippet text

    position = 1
    h3_elements = soup.select("h3")

    for h3 in h3_elements:
        title = h3.get_text(strip=True)
        if not title:
            continue

        # Find the enclosing <a> tag
        link_elem = h3.find_parent("a")
        if not link_elem:
            parent = h3.parent
            link_elem = parent.find("a") if parent else None

        if not link_elem or not link_elem.get("href"):
            continue

        raw_url = link_elem["href"]
        url = clean_google_url(raw_url)

        # Skip Google-internal links
        if (
            url.startswith("/")
            or "google.com/" in url
            or not url.startswith("http")
        ):
            continue

        # Find snippet: walk up to the result container and search for text blocks
        snippet = ""
        container = h3.find_parent(class_=lambda c: c and "g" in c.split())
        if not container:
            container = h3
            for _ in range(5):
                if container.parent:
                    container = container.parent

        if container:
            for sel in [
                "div.VwiC3b",
                "div.yDqZjf",
                "span.aCOpRe",
                "div[data-sncf]",
                "div.IsZvec",
            ]:
                snippet_elem = container.select_one(sel)
                if snippet_elem:
                    snippet = snippet_elem.get_text(strip=True)
                    break

        results.append({
            "query":    query,
            "page":     page,
            "position": position,
            "title":    title,
            "url":      url,
            "snippet":  snippet,
        })
        position += 1

    return results
