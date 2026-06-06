"""
Savana scraper (savana.com).

Verified via DevTools inspection:
- URL pattern is /activity/<slug>-<id>  (NOT /category/<id>)
- Product cards use CSS-Modules class names: VerticalCard--<part>--<hash>
  The hash changes per deploy; the prefix is stable.
- Three prices per card: current, MRP (struck), "Get it for" (best)

Output: data/savana_products.csv
"""

import re
from pathlib import Path
from playwright.sync_api import sync_playwright
from common import polite_sleep, normalize_product, save_csv, absolutize, random_ua


# Discovered category IDs via the /activity/<slug>-<id> pattern.
# Browse savana.com and grab more by inspecting category links.
KNOWN_CATEGORIES = {
    'Dresses':          'https://www.savana.com/activity/dresses-12769',
    'Tops and Blouses': 'https://www.savana.com/activity/tops-and-blouses-12025',
    'Denim':            'https://www.savana.com/activity/denim-12026',
    # Add more as you browse and discover them — the pattern is:
    # 'Name': 'https://www.savana.com/activity/<slug>-<id>',
}

# Search URLs as fallback for categories whose activity IDs we don't know yet
SEARCH_CATEGORIES = {
    'Maxi Dresses':        'maxi dress',
    'Mini Dresses':        'mini dress',
    'Tops':                'tops',
    'Crop Tops':           'crop top',
    'Shirts':              'shirts',
    'T-Shirts':            'tshirt',
    'Jeans':               'jeans',
    'Trousers':            'trousers',
    'Skirts':              'skirts',
    'Co-ord Sets':         'co-ord set',
    'Jumpsuits':           'jumpsuit',
    'Jackets':             'jacket',
    'Sweaters':            'sweater',
    'Party Wear':          'party wear',
    'Indo Western':        'indo western',
}

MAX_PRODUCTS_PER_CATEGORY = 30
SCROLL_PASSES = 6
PAGE_TIMEOUT = 25000

# Regex patterns for prices
RX_GET_IT_FOR = re.compile(r'Get\s*it\s*for\s*\u20b9\s*([\d,]+)', re.IGNORECASE)
RX_ALL_PRICES = re.compile(r'\u20b9\s*([\d,]+)')


def dismiss_overlays(page):
    """Close the 'download our app' banner and any cookie/login modals."""
    for selector in [
        # Savana shows an app-install banner at the top
        "[class*='banner'] [class*='close']",
        "button:has-text('Accept')",
        "button:has-text('Continue')",
        "[class*='close-modal']",
        "[class*='popup'] [class*='close']",
        "[aria-label='close']",
        "[aria-label='Close']",
    ]:
        try:
            page.click(selector, timeout=1500)
            print(f"     dismissed {selector}")
            break
        except Exception:
            continue


def dump_debug(page, name):
    safe = name.replace(' ', '_').replace('(', '').replace(')', '').replace('/', '_')
    out = Path(__file__).parent / 'data' / f'debug_savana_{safe}.html'
    out.parent.mkdir(exist_ok=True)
    try:
        html = page.content()
        out.write_text(html, encoding='utf-8', errors='ignore')
        print(f"     saved HTML for inspection -> {out.name}")
    except Exception as e:
        print(f"     could not save debug HTML: {e}")


def extract_prices(card_text):
    """Pull (current_price, mrp, best_price) from card text.

    Card text typically looks like:
      "10% OFF  Fast delivery  A-Line Dress  \u20b91,341  \u20b91,490  Get it for \u20b91,241"

    Strategy:
      - "Get it for X" = best_price
      - First standalone X = current_price (after the title section)
      - Second standalone X (often higher) = MRP (struck-through)
    """
    best_match = RX_GET_IT_FOR.search(card_text)
    best_price = best_match.group(1).replace(',', '') if best_match else ''

    # All other prices (excluding the "Get it for" capture)
    text_without_best = RX_GET_IT_FOR.sub('', card_text)
    all_other = [p.replace(',', '') for p in RX_ALL_PRICES.findall(text_without_best)]

    current_price = all_other[0] if all_other else ''
    # MRP is typically the higher of the two when there's a discount
    mrp = ''
    if len(all_other) >= 2:
        try:
            nums = [int(p) for p in all_other[:2]]
            mrp = str(max(nums)) if max(nums) > min(nums) else ''
            current_price = str(min(nums))
        except ValueError:
            pass

    return current_price, mrp, best_price


def scrape_url(page, name, url):
    rows = []
    print(f"\n=== Savana: {name} ===")
    print(f"  {url}")
    try:
        page.goto(url, timeout=PAGE_TIMEOUT, wait_until='domcontentloaded')
        page.wait_for_timeout(4000)
        dismiss_overlays(page)

        for _ in range(SCROLL_PASSES):
            page.evaluate("window.scrollBy(0, 1000)")
            page.wait_for_timeout(1500)

        # The card title is the most reliable anchor — find titles, then climb
        # to the enclosing card element.
        title_elements = page.query_selector_all("[class*='VerticalCard--title']")
        print(f"     found {len(title_elements)} card titles")

        if not title_elements:
            print("     no VerticalCard titles found — saving HTML")
            dump_debug(page, name)
            return rows

        seen = set()
        for title_el in title_elements[:MAX_PRODUCTS_PER_CATEGORY]:
            try:
                # Climb to the card container (parent <a> tag, typically)
                # In the screenshot the card is wrapped in </a>
                card = title_el.evaluate_handle(
                    "el => el.closest('a') || el.closest('[class*=\"VerticalCard\"]') "
                    "      || el.parentElement.parentElement"
                ).as_element()
                if not card:
                    card = title_el

                product_name = title_el.inner_text().strip()
                if not product_name or len(product_name) < 2:
                    continue

                # Extract all text from the card for price parsing
                card_text = card.inner_text()

                current_price, mrp, best_price = extract_prices(card_text)
                # Prefer best_price, then current_price
                display_price = best_price or current_price

                # Link from the <a> tag
                link = ''
                if card.evaluate("el => el.tagName") == 'A':
                    link = card.get_attribute('href') or ''
                else:
                    a = card.query_selector("a")
                    if a:
                        link = a.get_attribute('href') or ''
                link = absolutize(link, 'https://www.savana.com')

                # Image from picArea
                image = ''
                pic_area = card.query_selector("[class*='VerticalCard--picArea'] img")
                if not pic_area:
                    pic_area = card.query_selector("img")
                if pic_area:
                    image = (pic_area.get_attribute('src')
                             or pic_area.get_attribute('data-src')
                             or pic_area.get_attribute('data-lazy')
                             or '')
                    if image.startswith('//'):
                        image = 'https:' + image

                if link in seen:
                    continue
                seen.add(link)

                raw = {
                    'brand': 'Savana',
                    'name': product_name,
                    'price': f"\u20b9{display_price}" if display_price else '',
                    'image': image,
                    'product_url': link,
                    'category': name,
                }
                # Stash extra fields for debugging / future use
                normalized = normalize_product(raw, source='savana')
                normalized['tags'] = f"mrp={mrp}|best={best_price}|current={current_price}"
                rows.append(normalized)
            except Exception as e:
                print(f"     skip: {e}")
        print(f"     extracted {len(rows)} products")
    except Exception as e:
        print(f"     category error: {e}")
    polite_sleep(3, 6)
    return rows


def main():
    all_rows = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        ctx = browser.new_context(
            viewport={'width': 1366, 'height': 800},
            user_agent=random_ua(),
            locale='en-IN',
        )
        page = ctx.new_page()

        # Known activity URLs first (cleaner data)
        for name, url in KNOWN_CATEGORIES.items():
            rows = scrape_url(page, name, url)
            all_rows.extend(rows)
            save_csv(all_rows, 'savana_products.csv', mode='w')

        # Search fallback
        for name, query in SEARCH_CATEGORIES.items():
            url = f"https://www.savana.com/search/result/{query.replace(' ', '%20')}"
            rows = scrape_url(page, name, url)
            all_rows.extend(rows)
            save_csv(all_rows, 'savana_products.csv', mode='w')

        browser.close()
    print(f"\nDONE. {len(all_rows)} Savana products scraped.")


if __name__ == '__main__':
    main()
