"""
SHEIN scraper (shein.in).

==============================================================================
HONEST WARNING - READ FIRST
==============================================================================

SHEIN runs DataDome (one of the more aggressive anti-bot stacks). Expected
failure modes, ranked by likelihood:

  1. Cloudflare/DataDome challenge page returns before products load
     (you'll see captcha or "Verifying your browser" text)
  2. Page loads but product grid is rendered via XHR with fingerprinted headers
     - we won't have the right cookies/fingerprint
  3. First N requests succeed, then IP gets rate-limited mid-run

Things that DO NOT help:
  - User-agent rotation alone (DataDome inspects TLS fingerprints)
  - Adding sleep delays (helps with rate limit but not bot detection)
  - Using requests + BeautifulSoup (need a real browser engine)

Things that MIGHT help (none guaranteed):
  - playwright-stealth plugin: pip install playwright-stealth
  - Residential proxies (Bright Data, Oxylabs - $100s/month)
  - Manually authenticated session with browser cookies exported

==============================================================================
PRAGMATIC ALTERNATIVES
==============================================================================

If this fails (likely):

  A. Use Myntra's SHEIN brand store - they carry SHEIN products legitimately
     URL: https://www.myntra.com/shein
     Just add this URL as a category in your myntra_multi.py CATEGORIES dict.
     Your existing Myntra scraper handles it.

  B. Skip SHEIN entirely - their products overlap heavily with Newme/Savana
     stylistically, and you already have those.

  C. Document SHEIN bot protection as a methodology limitation, same as H&M.

==============================================================================

Output: data/shein_products.csv (if it works at all)
"""

from pathlib import Path
from playwright.sync_api import sync_playwright
from common import polite_sleep, normalize_product, save_csv, absolutize, random_ua


# SHEIN India URLs after the Reliance relaunch. These IDs may shift.
CATEGORIES = {
    'Women Dresses':   'https://www.shein.in/Women-Dresses-c-1727.html',
    'Women Tops':      'https://www.shein.in/Tops-c-1733.html',
    'Women Bottoms':   'https://www.shein.in/Bottoms-c-1734.html',
    'Women Jeans':     'https://www.shein.in/Jeans-c-1934.html',
    'Women Jackets':   'https://www.shein.in/Jackets-Coats-c-1738.html',
    'Women Co-ords':   'https://www.shein.in/Co-Ords-c-2030.html',
    'Footwear':        'https://www.shein.in/Shoes-c-1747.html',
    'Bags':            'https://www.shein.in/Bags-c-1764.html',
}

MAX_PRODUCTS_PER_CATEGORY = 25
SCROLL_PASSES = 6
PAGE_TIMEOUT = 30000


def dismiss_overlays(page):
    for selector in [
        "button:has-text('Accept')",
        "button:has-text('Continue')",
        "button[aria-label='Close']",
        ".she-popup__close",
        ".dialog-close",
        "[class*='close-btn']",
        "[class*='popup'] [class*='close']",
    ]:
        try:
            page.click(selector, timeout=1500)
            print(f"     dismissed {selector}")
            break
        except Exception:
            continue


def detect_bot_challenge(page):
    """Return a string if a DataDome/captcha page is detected."""
    try:
        url = page.url.lower()
        if 'captcha' in url or 'datadome' in url or 'challenge' in url:
            return f"redirected to {url}"
        content = page.content().lower()
        signals = [
            'datadome', 'cf-browser-verification', 'verifying you are human',
            'verifying your browser', 'attention required', 'cf-challenge',
        ]
        for s in signals:
            if s in content:
                return f"detected '{s}' in page content"
    except Exception:
        pass
    return None


def dump_debug(page, name):
    safe = name.replace(' ', '_').replace('/', '_').replace("'", '')
    out = Path(__file__).parent / 'data' / f'debug_shein_{safe}.html'
    out.parent.mkdir(exist_ok=True)
    try:
        out.write_text(page.content(), encoding='utf-8', errors='ignore')
        print(f"     saved HTML for inspection -> {out.name}")
    except Exception as e:
        print(f"     could not save debug HTML: {e}")


def scrape_category(page, name, url):
    rows = []
    print(f"\n=== SHEIN: {name} ===")
    print(f"  {url}")
    try:
        page.goto(url, timeout=PAGE_TIMEOUT, wait_until='domcontentloaded')
        page.wait_for_timeout(5000)

        # Check for bot challenge BEFORE doing anything else
        challenge = detect_bot_challenge(page)
        if challenge:
            print(f"     BLOCKED: {challenge}")
            print(f"     This is expected — see top of file for alternatives.")
            dump_debug(page, name)
            return rows

        dismiss_overlays(page)

        for _ in range(SCROLL_PASSES):
            page.evaluate("window.scrollBy(0, 1000)")
            page.wait_for_timeout(1500)

        # SHEIN product card selectors (change frequently)
        item_selectors = [
            "section.product-card",
            ".S-product-card",
            ".product-list__item",
            "[class*='product-card']",
            "[class*='ProductCard']",
            "[class*='goods-item']",
            "[data-product-id]",
        ]
        items = []
        used_selector = None
        for sel in item_selectors:
            items = page.query_selector_all(sel)
            if items and len(items) >= 3:
                used_selector = sel
                print(f"     matched {len(items)} items with `{sel}`")
                break

        if not items:
            print("     no items found - dumping HTML for inspection")
            dump_debug(page, name)
            return rows

        seen = set()
        for item in items[:MAX_PRODUCTS_PER_CATEGORY]:
            try:
                # Name from product title or image alt
                name_el = (item.query_selector(".S-product-card__name")
                           or item.query_selector(".goods-title-link")
                           or item.query_selector("[class*='product-name']")
                           or item.query_selector("[class*='goods-title']")
                           or item.query_selector("a[title]"))
                product_name = ''
                if name_el:
                    product_name = name_el.inner_text().strip() or (name_el.get_attribute('title') or '').strip()

                # Price
                price_el = (item.query_selector("[class*='discount-price']")
                            or item.query_selector("[class*='sale-price']")
                            or item.query_selector("[class*='price']")
                            or item.query_selector(".S-product-card__price"))
                price = price_el.inner_text().strip() if price_el else ''

                # Image
                img_el = item.query_selector("img")
                image = ''
                if img_el:
                    image = (img_el.get_attribute('src')
                             or img_el.get_attribute('data-src')
                             or img_el.get_attribute('data-original')
                             or '')
                    if image.startswith('//'):
                        image = 'https:' + image
                    if not product_name:
                        product_name = (img_el.get_attribute('alt') or '').strip()

                # Link
                link_el = item.query_selector("a")
                link = link_el.get_attribute('href') if link_el else ''
                link = absolutize(link, 'https://www.shein.in')

                if not product_name or link in seen:
                    continue
                seen.add(link)

                raw = {
                    'brand': 'SHEIN',
                    'name': product_name,
                    'price': price,
                    'image': image,
                    'product_url': link,
                    'category': name,
                }
                rows.append(normalize_product(raw, source='shein'))
            except Exception as e:
                print(f"     skip: {e}")
        print(f"     extracted {len(rows)} products")
    except Exception as e:
        print(f"     category error: {e}")
    polite_sleep(5, 9)  # extra polite for SHEIN
    return rows


def main():
    print("=" * 70)
    print("SHEIN scraper — expect this to fail due to DataDome anti-bot.")
    print("See top of this file for alternatives if it does.")
    print("=" * 70)

    all_rows = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        ctx = browser.new_context(
            viewport={'width': 1366, 'height': 800},
            user_agent=random_ua(),
            locale='en-IN',
        )
        page = ctx.new_page()

        for name, url in CATEGORIES.items():
            rows = scrape_category(page, name, url)
            all_rows.extend(rows)
            save_csv(all_rows, 'shein_products.csv', mode='w')

            # If we got blocked early, stop — no point hammering
            if not rows and len(all_rows) == 0:
                print("\n  No products extracted on first category — likely blocked.")
                print("  Stopping early. Use Myntra's SHEIN store instead:")
                print("    https://www.myntra.com/shein")
                break

        browser.close()
    print(f"\nDONE. {len(all_rows)} SHEIN products scraped.")


if __name__ == '__main__':
    main()
