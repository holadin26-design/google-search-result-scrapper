# ─── Scraper Configuration ───────────────────────────────────────────────────

# Max concurrent browser instances (each uses its own proxy).
# Playwright browsers are heavier than HTTP connections — keep this at 5–15
# to avoid overloading your machine RAM. Scale up carefully.
CONCURRENCY_LIMIT = 8

# Per-page request timeout (seconds) — used by Playwright page.goto()
REQUEST_TIMEOUT = 15

# Maximum retries per query page (on error / CAPTCHA / timeout)
MAX_RETRIES = 3

# Delay range in seconds between each browser request (jitter)
# Set to (0, 1) if you want maximum speed, or (1, 4) for more human-like pacing.
REQUEST_DELAY_RANGE = (1.0, 3.0)

# Google Search base URL
GOOGLE_BASE_URL = "https://www.google.com/search"
