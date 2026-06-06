"""
Lulu & Sky scraper (luluandsky.com).

Magento-based with JS-rendered product grids. URL pattern is
  /women/<category>.html
  /<category>.html

Multi-selector fallbacks and HTML dumping on failure so we can fix
selectors from real markup if needed.

Output: data/luluandsky_products.csv
"""

from pathlib import Path
from playwright.sync_api import sync_playwright
from common import polite_sleep, normalize_product, save_csv, absolutize, random_ua


CATEGORIES = {
    'Women Dresses':      'https://www.luluandsky.com/women/dresses.html',
    'Women Tops':         'https://www.luluandsky.com/women/tops.html',
    'Women T-Shirts':     'https://www.luluandsky.com/women/tshirts.html',
    'Women Bottoms':      'https://www.luluandsky.com/women/bottoms.html',
    'Women Jeans':        'https://www.luluandsky.com/women/jeans.html',
    'Women Trousers':     'https://www.luluandsky.com/women/trousers.html',
    'Women Skirts':       'https://www.luluandsky.com/women/skirts.html',
    'Women Co-Ords':      'https://www.luluandsky.com/women/co-ords.html',
    'Women Jumpsuits':    'https://www.luluandsky.com/women/jumpsuits.html',
    'Women Jackets':      'https://www.luluandsky.com/women/jackets.html',
    'Women Sweaters':     'https://www.luluandsky.com/women/sweaters.html',
    'Women Swimwear':     'https://www.luluandsky.com/women/swimwear.html',
    'Women Loungewear':   'https://www.luluandsky.com/women/loungewear.html',
    'Footwear':           'https://www.luluandsky.com/women/footwear.html',
    'Bags':               'https://www.luluandsky.com/bags.html',
    'Jewellery':          'https://www.luluandsky.com/women/jewellery.html',
    'Accessories':        'https://www.luluandsky.com/women/accessories.html',
}

MAX_PRODUCTS_PER_CATEGORY = 30
SCROLL_PASSES = 8
PAGE_TIMEOUT = 30000


def dismiss_overlays(page):
    for selector in [
        "button:has-text('Accept')",
        "button:has-text('Allow')",
        "button:has-text('Close')",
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
    safe = name.replace(' ', '_').replace('/', '_').replace("'", '')
    out = Path(__file__).parent / 'data' / f'debug_luluandsky_{safe}.html'
    out.parent.mkdir(exist_ok=True)
    try:
        html = page.content()
        out.write_text(html, encoding='utf-8', errors='ignore')
        print(f"     saved HTML for inspection -> {out.name}")
    except Exception as e:
        print(f"     could not save debug HTML: {e}")


def scrape_category(page, name, url):
    rows = []
    print(f"\n=== Lulu & Sky: {name} ===")
    print(f"  {url}")
    try:
        page.goto(url, timeout=PAGE_TIMEOUT, wait_until='domcontentloaded')
        page.wait_for_timeout(5000)
        dismiss_overlays(page)

        # Lazy load
        for _ in range(SCROLL_PASSES):
            page.evaluate("window.scrollBy(0, 1000)")
            page.wait_for_timeout(1500)

        # Magento default product list classes + fallbacks
        item_selectors = [
            "li.product-item",
            "li.item.product.product-item",
            "div.product-item-info",
            "[class*='product-card']",
            "[class*='product-item']",
            "[class*='ProductCard']",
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

        # Last-resort fallback: any anchor pointing to a product page
        if not items:
            print("     no card selectors matched; trying product link fallback")
            anchors = page.query_selector_all(
                "a[href*='.html'][href*='luluandsky.com'], a.product-item-link"
            )
            if anchors and len(anchors) >= 3:
                items = anchors
                used_selector = 'a[href*=.html] (fallback)'
                print(f"     matched {len(items)} product anchors")

        if not items:
            print("     no items found - dumping HTML")
            dump_debug(page, name)
            return rows

        seen = set()
        for item in items[:MAX_PRODUCTS_PER_CATEGORY]:
            try:
                # Name
                name_el = (item.query_selector(".product-item-name a")
                           or item.query_selector(".product-item-link")
                           or item.query_selector("a.product-name")
                           or item.query_selector("[class*='product-name']")
                           or item.query_selector("[class*='product-title']")
                           or item.query_selector("h2, h3, h4")
                           or item.query_selector("a[title]"))
                product_name = ''
                if name_el:
                    product_name = name_el.inner_text().strip()
                    if not product_name:
                        product_name = (name_el.get_attribute('title') or '').strip()

                # Price (Magento puts final price in .price)
                price_el = (item.query_selector(".special-price .price")
                            or item.query_selector(".price-wrapper .price")
                            or item.query_selector("[data-price-amount]")
                            or item.query_selector(".price")
                            or item.query_selector("[class*='price']"))
                price = price_el.inner_text().strip() if price_el else ''
                if '\n' in price:
                    lines = [l.strip() for l in price.split('\n') if l.strip() and ('\u20b9' in l or 'Rs' in l.lower())]
                    if lines:
                        price = lines[0]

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

                # Link
                link_el = (item.query_selector("a.product-item-link")
                           or item.query_selector("a"))
                link = ''
                if link_el:
                    link = link_el.get_attribute('href') or ''
                # In fallback mode, item itself is the link
                if not link and used_selector and 'fallback' in used_selector:
                    link = item.get_attribute('href') or ''
                link = absolutize(link, 'https://www.luluandsky.com')

                if not product_name or len(product_name) < 3:
                    # Try image alt as last resort
                    if img_el:
                        product_name = (img_el.get_attribute('alt') or '').strip()
                if not product_name or link in seen:
                    continue
                seen.add(link)

                raw = {
                    'brand': 'Lulu & Sky',
                    'name': product_name,
                    'price': price,
                    'image': image,
                    'product_url': link,
                    'category': name,
                }
                rows.append(normalize_product(raw, source='luluandsky'))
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

        for name, url in CATEGORIES.items():
            rows = scrape_category(page, name, url)
            all_rows.extend(rows)
            save_csv(all_rows, 'luluandsky_products.csv', mode='w')

        browser.close()
    print(f"\nDONE. {len(all_rows)} Lulu & Sky products scraped.")


if __name__ == '__main__':
    main()
