import asyncio
import argparse
import sys
import os
import io
import logging
import urllib.request
import pandas as pd
from scraper import ScraperEngine, parse_proxies_content
from config import CONCURRENCY_LIMIT

# Configure logging with UTF-8 output to avoid Windows cp1252 encoding errors
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")),
        logging.FileHandler("scraper.log", encoding="utf-8")
    ]
)
logger = logging.getLogger("google_scraper")


def download_proxies(url: str, filepath: str) -> list[str]:
    """
    Downloads proxies from the Webshare API link and saves them.
    """
    logger.info(f"Downloading proxy list from Webshare API...")
    try:
        req = urllib.request.Request(
            url, 
            headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
        )
        with urllib.request.urlopen(req) as response:
            content = response.read().decode('utf-8')
            
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        logger.info(f"Successfully downloaded and saved proxies to {filepath}")
        return parse_proxies_content(content)
    except Exception as e:
        logger.error(f"Failed to download proxies from URL: {e}")
        return []

def main():
    parser = argparse.ArgumentParser(description="Google Search Results Scraper using Rotating Webshare.io Proxies")
    parser.add_argument("--queries", default="queries.txt", help="Path to text file containing search queries (one per line)")
    parser.add_argument("--proxies", default="proxies.txt", help="Path to text file containing proxies")
    parser.add_argument("--proxy-url", default="", help="Webshare API URL to download proxy list directly")
    parser.add_argument("--pages", type=int, default=1, help="Number of pages to scrape per query (default 1 page / 10 results)")
    parser.add_argument("--concurrency", type=int, default=CONCURRENCY_LIMIT, help="Max concurrent scraper workers")
    parser.add_argument("--output", default="results.csv", help="Filename of the export results (supports .csv, .json, .xlsx)")
    
    args = parser.parse_args()
    
    # Load or download proxies
    proxies = []
    if args.proxy_url:
        proxies = download_proxies(args.proxy_url, args.proxies)
    elif os.path.exists(args.proxies):
        logger.info(f"Loading proxies from local file: {args.proxies}")
        with open(args.proxies, "r", encoding="utf-8") as f:
            content = f.read()
        proxies = parse_proxies_content(content)
    else:
        logger.warning(f"No proxy file '{args.proxies}' found, and no --proxy-url provided. Running without proxies.")
        
    logger.info(f"Loaded {len(proxies)} unique proxies.")
    
    # Load queries
    queries = []
    if os.path.exists(args.queries):
        with open(args.queries, "r", encoding="utf-8") as f:
            queries = [line.strip() for line in f if line.strip()]
    else:
        # Default fallback queries if file doesn't exist
        queries = ["residential proxies", "google scraper python"]
        with open(args.queries, "w", encoding="utf-8") as f:
            f.write("\n".join(queries))
        logger.info(f"Created sample '{args.queries}' with default queries.")
        
    logger.info(f"Loaded {len(queries)} search queries to scrape.")
    
    if not queries:
        logger.error("No queries to process. Exiting.")
        return

    # Execute scraping
    logger.info(f"Starting ScraperEngine with concurrency={args.concurrency}...")
    engine = ScraperEngine(proxies, concurrency=args.concurrency)
    
    # Run async loop
    results = asyncio.run(engine.run(queries, pages_limit=args.pages))
    
    if not results:
        logger.warning("No search results scraped. Check scraper.log for errors.")
        return
        
    # Export results
    logger.info(f"Scraped {len(results)} total result rows. Exporting to {args.output}...")
    df = pd.DataFrame(results)
    
    ext = os.path.splitext(args.output)[1].lower()
    if ext == ".csv":
        df.to_csv(args.output, index=False, encoding="utf-8")
    elif ext == ".json":
        df.to_json(args.output, orient="records", indent=4, force_ascii=False)
    elif ext in [".xlsx", ".xls"]:
        df.to_excel(args.output, index=False)
    else:
        # Default fallback
        df.to_csv(args.output, index=False, encoding="utf-8")
        
    logger.info("Scraping workflow completed successfully.")

if __name__ == "__main__":
    main()
