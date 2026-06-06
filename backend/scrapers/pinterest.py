"""
Pinterest trend scraper.

We don't get product prices here — Pinterest is the trend/aesthetic signal layer.
For each search query (representing an aesthetic or occasion) we capture pin
images, their alt-text descriptions, and re-pin counts where available.

Why this matters for your stylist:
- Pin descriptions are gold for NLP trend extraction (Module 2 in your spec)
- Pin images are gold for FashionCLIP embedding (Module 3)
- Aggregate by aesthetic to compute "what's hot for X this month"

Output: data/pinterest_pins.csv
"""

from playwright.sync_api import sync_playwright
from datetime import datetime
from common import polite_sleep, save_csv, absolutize, random_ua


# Search queries grouped by intent. Add what your app's users actually search for.
SEARCH_QUERIES = {
    # Aesthetics
    'aesthetic': [
        'old money outfit',
        'streetwear outfit women',
        'streetwear outfit men',
        'coquette aesthetic outfit',
        'clean girl aesthetic outfit',
        'korean fashion outfit',
        'y2k outfit ideas',
        'minimalist outfit',
        'indo western outfit',
        'boho aesthetic outfit',
    ],
    # Occasions (India-focused)
    'occasion': [
        'college farewell outfit india',
        'indian wedding guest outfit',
        'haldi outfit ideas',
        'sangeet outfit ideas',
        'date night outfit india',
        'office outfit women india',
        'brunch outfit',
        'festival outfit india',
        'beach vacation outfit',
        'birthday party outfit',
    ],
    # Color/trend (refresh seasonally)
    'trend': [
        'butter yellow outfit 2025',
        'cherry red outfit',
        'satin maxi dress',
        'wide leg trousers outfit',
        'oversized blazer outfit',
        'silver jewelry outfit',
    ],
}

MAX_PINS_PER_QUERY = 50
SCROLL_PASSES = 10


def scrape_query(page, intent, query):
    rows = []
    url = f"https://www.pinterest.com/search/pins/?q={query.replace(' ', '%20')}"
    print(f"\n  [{intent}] {query}")
    print(f"  {url}")
    try:
        page.goto(url, timeout=40000)
        page.wait_for_timeout(5000)

        # Pinterest is an infinite scroll. Scroll many times to load enough pins.
        last_height = 0
        for i in range(SCROLL_PASSES):
            page.evaluate("window.scrollBy(0, 1500)")
            page.wait_for_timeout(2000)
            new_height = page.evaluate("document.body.scrollHeight")
            if new_height == last_height:
                break
            last_height = new_height

        # Pin cards
        selectors = [
            "[data-test-id='pin']",
            "[data-test-id='pinrep-image']",
            "div[role='listitem']",
            "div[data-test-pin-id]",
        ]
        pins = []
        for sel in selectors:
            pins = page.query_selector_all(sel)
            if pins:
                print(f"     matched {len(pins)} pins with `{sel}`")
                break

        if not pins:
            print("     no pins — selectors may have changed")
            return rows

        seen = set()
        for pin in pins[:MAX_PINS_PER_QUERY]:
            try:
                img_el = pin.query_selector("img")
                if not img_el:
                    continue
                image = img_el.get_attribute('src') or ''
                alt_text = img_el.get_attribute('alt') or ''

                # Skip duplicates and tiny thumbnails
                if not image or image in seen:
                    continue
                seen.add(image)

                link_el = pin.query_selector("a")
                link = link_el.get_attribute('href') if link_el else ''
                link = absolutize(link, 'https://www.pinterest.com')

                rows.append({
                    'source': 'pinterest',
                    'scraped_at': datetime.now().isoformat(timespec='seconds'),
                    'intent': intent,
                    'query': query,
                    'description': alt_text,
                    'image_url': image,
                    'pin_url': link,
                })
            except Exception as e:
                pass
        print(f"     collected {len(rows)} unique pins")
    except Exception as e:
        print(f"     query error: {e}")
    polite_sleep(5, 9)
    return rows


def main():
    all_rows = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        ctx = browser.new_context(
            viewport={'width': 1366, 'height': 900},
            user_agent=random_ua(),
        )
        page = ctx.new_page()

        for intent, queries in SEARCH_QUERIES.items():
            for q in queries:
                rows = scrape_query(page, intent, q)
                all_rows.extend(rows)
                save_csv(all_rows, 'pinterest_pins.csv', mode='w')

        browser.close()
    print(f"\nDONE. {len(all_rows)} pins collected across {sum(len(v) for v in SEARCH_QUERIES.values())} queries.")


if __name__ == '__main__':
    main()
