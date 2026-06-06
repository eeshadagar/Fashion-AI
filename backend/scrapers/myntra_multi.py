"""
Myntra multi-category scraper.

Extends your original myntra_scraper.py to cover all major categories
needed for the stylist app (tops, bottoms, shoes, accessories, ethnic, men's, etc.)

Output: data/myntra_all_products.csv
"""

from playwright.sync_api import sync_playwright
from common import polite_sleep, normalize_product, save_csv, absolutize, random_ua


# slug -> friendly category name
# Add or remove categories as you need them
CATEGORIES = {
    # Women - Western
    'women-dresses':         'Women Dresses',
    'women-tops':            'Women Tops',
    'women-tshirts':         'Women T-Shirts',
    'women-jeans':           'Women Jeans',
    'women-trousers':        'Women Trousers',
    'women-skirts':          'Women Skirts',
    'women-shorts':          'Women Shorts',
    'women-jackets-coats':   'Women Jackets',
    'women-shrugs':          'Women Shrugs',

    # Women - Indian/Ethnic
    'women-kurtas-kurtis-suits': 'Women Kurtas',
    'women-sarees':              'Women Sarees',
    'women-lehenga-choli':       'Women Lehenga',

    # Men
    'men-tshirts':           'Men T-Shirts',
    'men-shirts':            'Men Shirts',
    'men-jeans':             'Men Jeans',
    'men-trousers':          'Men Trousers',
    'men-jackets':           'Men Jackets',
    'men-kurta-sets':        'Men Kurta Sets',

    # Footwear
    'women-flats':           'Women Flats',
    'women-heels':           'Women Heels',
    'women-casual-shoes':    'Women Casual Shoes',
    'men-casual-shoes':      'Men Casual Shoes',
    'men-formal-shoes':      'Men Formal Shoes',
    'men-sports-shoes':      'Men Sports Shoes',

    # Accessories
    'women-jewellery':       'Women Jewellery',
    'women-handbags':        'Women Handbags',
    'sunglasses':            'Sunglasses',
    'watches':               'Watches',
    'belts':                 'Belts',
}

PAGES_PER_CATEGORY = 2          # pagination depth
PRODUCTS_PER_PAGE = 20          # cards per page (Myntra shows ~50)
FETCH_DETAILS = False           # set True to also open each product page (slow)


def scrape_listing(page, category_slug, category_name):
    """Return cards from listing pages without opening product detail."""
    rows = []
    for page_num in range(1, PAGES_PER_CATEGORY + 1):
        url = f"https://www.myntra.com/{category_slug}?p={page_num}"
        print(f"  [{category_name}] page {page_num} -> {url}")
        try:
            page.goto(url, timeout=30000)
            page.wait_for_timeout(4000)
            # Lazy load: scroll halfway down
            page.evaluate("window.scrollTo(0, document.body.scrollHeight / 2)")
            page.wait_for_timeout(2000)

            items = page.query_selector_all("li.product-base")
            print(f"     {len(items)} cards found")

            for item in items[:PRODUCTS_PER_PAGE]:
                try:
                    brand_el = item.query_selector("h3.product-brand")
                    name_el = item.query_selector("h4.product-product")
                    price_el = (item.query_selector("span.product-discountedPrice")
                                or item.query_selector("div.product-price span"))
                    img_el = item.query_selector("img")
                    link_el = item.query_selector("a")

                    if not (brand_el and name_el):
                        continue

                    raw = {
                        'brand': brand_el.inner_text(),
                        'name': name_el.inner_text(),
                        'price': price_el.inner_text() if price_el else '',
                        'image': img_el.get_attribute('src') if img_el else '',
                        'product_url': absolutize(
                            link_el.get_attribute('href') if link_el else '',
                            'https://www.myntra.com'
                        ),
                        'category': category_name,
                    }
                    rows.append(normalize_product(raw, source='myntra'))
                except Exception as e:
                    print(f"     skip card: {e}")
        except Exception as e:
            print(f"     page error: {e}")
        polite_sleep(3, 6)
    return rows


def fetch_product_details(page, product):
    """Open product URL and pull rating/reviews/description. Mutates in place."""
    try:
        page.goto(product['product_url'], timeout=30000)
        page.wait_for_timeout(2500)

        try:
            product['rating'] = page.query_selector("div.index-overallRating").inner_text()
        except Exception:
            product['rating'] = ''

        try:
            product['reviews'] = page.query_selector(
                "div.product-item-ratingsContainer span"
            ).inner_text()
        except Exception:
            product['reviews'] = ''

        try:
            product['description'] = page.query_selector(
                "p.pdp-product-description-content"
            ).inner_text()
        except Exception:
            product['description'] = ''
    except Exception as e:
        print(f"     detail error: {e}")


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

        for slug, name in CATEGORIES.items():
            print(f"\n=== {name} ({slug}) ===")
            rows = scrape_listing(page, slug, name)

            if FETCH_DETAILS:
                for r in rows:
                    print(f"  fetching: {r['name'][:50]}")
                    fetch_product_details(page, r)
                    polite_sleep(2, 4)

            all_rows.extend(rows)
            # Save after each category so we don't lose data on crash
            save_csv(all_rows, 'myntra_all_products.csv', mode='w')

        browser.close()
    print(f"\nDONE. Total: {len(all_rows)} products across {len(CATEGORIES)} categories.")


if __name__ == '__main__':
    main()
