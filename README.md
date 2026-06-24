# Google Search Results Scraper

A robust, high-performance, asynchronous Google search results scraper built in Python using Playwright. Designed to execute concurrent queries by rotating through a massive pool of Webshare.io residential proxies.

## Features

- **Playwright Asynchronous Execution**: Uses headless Chromium to render pages and execute javascript, successfully bypassing Google's modern anti-scraping JS/challenge redirects.
- **Efficient Resource Loading**: Automatically blocks fonts, images, and stylesheets to maximize scraping speed and minimize bandwidth usage on residential proxies.
- **Webshare.io Integration**: Supports downloading your proxy list directly from Webshare's API or loading local lists.
- **Intelligent Formatting**: Reads various proxy list styles:
  - Downloaded lists (`host:port:user:pass` or `user:pass@host:port`).
  - Blocks of lines copied from dashboards (containing host, port, username, password).
- **Google Selector Extraction**: Pre-configured parsing logic to extract organic results (Title, URL, Snippet, Position/Rank) from modern Google search results markup.
- **Robust Anti-Bot Defenses**:
  - Automatically uses standard desktop User-Agents.
  - Introduces random delays (jitter) between requests.
  - Automatically identifies CAPTCHAs/unusual traffic blocks, blacklists the offending proxy, and retries the request using a fresh proxy.
- **Exporting Options**: Exports crawled data cleanly to `.csv`, `.json`, or `.xlsx`.

---

## Installation & Setup

1. **Clone or copy** the files into your directory.
2. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Install Playwright browser binaries:
   ```bash
   playwright install chromium
   ```

4. Configure your queries inside `queries.txt` (one query per line), e.g.:
   ```text
   python scraping tutorials
   residential proxy providers
   what is webshare io
   ```

5. Populate your proxies. There are two ways to do this:
   - **Option A (Recommended)**: Copy the API download link you generated on Webshare (e.g. `https://proxy.webshare.io/api/v2/proxy/list/download/...`) and pass it to the script using `--proxy-url`.
   - **Option B**: Copy the text from your Webshare.io Active Proxies list dashboard and paste it directly into `proxies.txt`.

---

## Usage

### Run with a Webshare API Download Link
This will download your latest active proxy list, save it locally to `proxies.txt`, and run the scraper:
```bash
python main.py --proxy-url "https://proxy.webshare.io/api/v2/proxy/list/download/tgtzbzyzwzjpekadnzlcvkyesmwloxoapqhwcynr/-/any/username/backbone/-/?plan_id=13553180" --pages 2 --concurrency 10
```

### Run using a Local Proxy File
If you have already populated `proxies.txt`:
```bash
python main.py --pages 1 --concurrency 15
```

### Command Line Arguments
- `--queries`: File with queries (default `queries.txt`).
- `--proxies`: File with proxy list (default `proxies.txt`).
- `--proxy-url`: Webshare API URL link to fetch proxies dynamically at startup.
- `--pages`: Number of pages (multiples of 10 organic results) to retrieve per query (default `1`).
- `--concurrency`: Max concurrent asynchronous browser workers (default `5`).
- `--output`: File output path (default `results.csv`, supports `.csv`, `.json`, `.xlsx`).

"# google-search-result-scrapper" 
"# google-search-result-scrapper" 
"# google-search-result-scrapper" 
