"""
Ajio scraper (Reliance Retail).

Drop-in replacement for the H&M scraper, which is dead due to Akamai.
Ajio has a bigger Indian-market catalog and is more scrape-friendly.

Output: data/ajio_products.csv
"""

from playwright.sync_api import sync_playwright
from common import polite_sleep, normalize_product, save_csv, absolutize, random_ua


# Ajio category URLs use slugs or numeric IDs. Browse ajio.com and grab
# fresh URLs if these stop working.
CATEGORIES = {
    # Women - Western
    'Women Dresses':       'https://www.ajio.com/women-dresses/c/830216001',
    'Women Tops':          'https://www.ajio.com/women-tops-tunics/c/830216012',
    'Women T-Shirts':      'https://www.ajio.com/women-tshirts/c/830216011',
    'Women Jeans':         'https://www.ajio.com/women-jeans-jeggings/c/830216006',
    'Women Trousers':      'https://www.ajio.com/women-trousers-pants/c/830216009',
    'Women Skirts':        'https://www.ajio.com/women-skirts-shorts/c/830216008',
    'Women Jackets':       'https://www.ajio.com/women-jackets-coats/c/830216004',

    # Women - Indian
    'Women Kurtas':        'https://www.ajio.com/women-kurtas-kurtis/c/830216016',
    'Women Sarees':        'https://www.ajio.com/women-sarees/c/830216019',
    'Women Lehenga':       'https://www.ajio.com/women-lehenga-cholis/c/830216017',
    'Women Salwar':        'https://www.ajio.com/women-salwars-churidars/c/830216018',

    # Men
    'Men T-Shirts':        'https://www.ajio.com/men-tshirts/c/830216002',
    'Men Shirts':          'https://www.ajio.com/men-shirts/c/830216001',
    'Men Jeans':           'https://www.ajio.com/men-jeans/c/830216003',
    'Men Trousers':        'https://www.ajio.com/men-trousers-pants/c/830216007',
    'Men Kurtas':          'https://www.ajio.com/men-kurtas/c/830216013',

    # Footwear
    'Women Heels':         'https://www.ajio.com/women-heels/c/830216102',
    'Women Flats':         'https://www.ajio.com/women-flats/c/830216101',
    'Men Casual Shoes':    'https://www.ajio.com/men-casual-shoes/c/830216201',

    # Accessories
    'Women Handbags':      'https://www.ajio.com/women-handbags/c/830216301',
    'Women Jewellery':     'https://www.ajio.com/women-jewellery/c/830216401',
}

MAX_PRODUCTS_PER_CATEGORY = 30
SCROLL_PASSES = 8


def dismiss_overlays(page):
    """Close cookie banner / app-install prompt if present."""
    for selector in [
        "button:has-text('Accept')",
        "button:has-text('Continue on Web')",
        ".cookie-accept",
        "[class*='cookie'] button",
    ]:
        try:
            page.click(selector, timeout=1500)
            print(f"     dismissed {selector}")
            break
        except Exception:
            continue


def scrape_category(page, name, url):
    rows = []
    print(f"\n=== Ajio: {name} ===")
    print(f"  {url}")
    try:
        page.goto(url, timeout=40000)
        page.wait_for_timeout(5000)
        dismiss_overlays(page)

        # Ajio uses lazy load — scroll to populate the grid
        for i in range(SCROLL_PASSES):
            page.evaluate("window.scrollBy(0, 1000)")
            page.wait_for_timeout(1500)

        # Multi-selector fallback for Ajio product cards
        item_selectors = [
            "div.item.rilrtl-products-list__item",
            "div.rilrtl-products-list__item",
            ".item[role='button']",
            "[class*='preview']",
        ]
        items = []
        for sel in item_selectors:
            items = page.query_selector_all(sel)
            if items:
                print(f"     matched {len(items)} items with `{sel}`")
                break

        if not items:
            print("     no items found — Ajio may have changed structure")
            return rows

        for item in items[:MAX_PRODUCTS_PER_CATEGORY]:
            try:
                # Brand
                brand_el = (item.query_selector(".brand")
                            or item.query_selector(".brandCls")
                            or item.query_selector("[class*='brand']"))
                brand = brand_el.inner_text().strip() if brand_el else 'Ajio'

                # Name
                name_el = (item.query_selector(".nameCls")
                           or item.query_selector(".name")
                           or item.query_selector("[class*='name']"))
                product_name = name_el.inner_text().strip() if name_el else ''

                # Price (discounted preferred)
                price_el = (item.query_selector(".price strong")
                            or item.query_selector(".price")
                            or item.query_selector("[class*='price']"))
                price = price_el.inner_text().strip() if price_el else ''

                # Image
                img_el = item.query_selector("img")
                image = ''
                if img_el:
                    image = (img_el.get_attribute('src')
                             or img_el.get_attribute('data-src')
                             or '')

                # Link
                link_el = item.query_selector("a")
                link = link_el.get_attribute('href') if link_el else ''
                link = absolutize(link, 'https://www.ajio.com')

                if not product_name:
                    continue

                raw = {
                    'brand': brand,
                    'name': product_name,
                    'price': price,
                    'image': image,
                    'product_url': link,
                    'category': name,
                }
                rows.append(normalize_product(raw, source='ajio'))
            except Exception as e:
                print(f"     skip: {e}")
        print(f"     collected {len(rows)} products")
    except Exception as e:
        print(f"     category error: {e}")
    polite_sleep(4, 7)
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
            save_csv(all_rows, 'ajio_products.csv', mode='w')

        browser.close()
    print(f"\nDONE. {len(all_rows)} Ajio products scraped.")


if __name__ == '__main__':
    main()
