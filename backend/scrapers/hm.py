"""
H&M India scraper.

H&M is more scraper-friendly than Zara — cleaner DOM, more stable classes.
Their site uses lazy loading via "Load more" buttons; we scroll to trigger fetches.

Output: data/hm_products.csv
"""

from playwright.sync_api import sync_playwright
from common import polite_sleep, normalize_product, save_csv, absolutize, random_ua


CATEGORIES = {
    'Ladies Dresses':   'https://www2.hm.com/en_in/ladies/shop-by-product/dresses.html',
    'Ladies Tops':      'https://www2.hm.com/en_in/ladies/shop-by-product/tops.html',
    'Ladies T-shirts':  'https://www2.hm.com/en_in/ladies/shop-by-product/tops/t-shirts.html',
    'Ladies Jeans':     'https://www2.hm.com/en_in/ladies/shop-by-product/jeans.html',
    'Ladies Trousers':  'https://www2.hm.com/en_in/ladies/shop-by-product/trousers.html',
    'Ladies Skirts':    'https://www2.hm.com/en_in/ladies/shop-by-product/skirts.html',
    'Ladies Jackets':   'https://www2.hm.com/en_in/ladies/shop-by-product/jacketscoats.html',
    'Ladies Knitwear':  'https://www2.hm.com/en_in/ladies/shop-by-product/cardigansjumpers.html',
    'Men T-shirts':     'https://www2.hm.com/en_in/men/products/t-shirts-tanks.html',
    'Men Shirts':       'https://www2.hm.com/en_in/men/products/shirts.html',
    'Men Jeans':        'https://www2.hm.com/en_in/men/products/jeans.html',
    'Men Trousers':     'https://www2.hm.com/en_in/men/products/trousers.html',
    'Men Jackets':      'https://www2.hm.com/en_in/men/products/jackets-coats.html',
    'Men Hoodies':      'https://www2.hm.com/en_in/men/products/hoodies-sweatshirts.html',
}

MAX_PRODUCTS_PER_CATEGORY = 40
SCROLL_PASSES = 6


def dismiss_overlays(page):
    for selector in [
        "button[data-test-id='accept-all-button']",
        "button#onetrust-accept-btn-handler",
        "button:has-text('Accept')",
        "button:has-text('I accept')",
    ]:
        try:
            page.click(selector, timeout=1500)
            print(f"     dismissed {selector}")
            break
        except Exception:
            continue


def scrape_category(page, name, url):
    rows = []
    print(f"\n=== H&M: {name} ===")
    print(f"  {url}")
    try:
        page.goto(url, timeout=40000)
        page.wait_for_timeout(4000)
        dismiss_overlays(page)

        for _ in range(SCROLL_PASSES):
            page.evaluate("window.scrollBy(0, 1000)")
            page.wait_for_timeout(1500)

        # Multi-selector fallback
        item_selectors = [
            "li.product-item",
            "article.product-item",
            "li[data-articlecode]",
            "li.hm-product-item",
            "[data-articlecode]",
        ]
        items = []
        for sel in item_selectors:
            items = page.query_selector_all(sel)
            if items:
                print(f"     matched {len(items)} items with `{sel}`")
                break

        if not items:
            print("     no items found — selectors may have changed")
            return rows

        for item in items[:MAX_PRODUCTS_PER_CATEGORY]:
            try:
                name_el = (item.query_selector(".item-heading a")
                           or item.query_selector(".product-item-headline a")
                           or item.query_selector("h3 a")
                           or item.query_selector("a.link"))
                product_name = name_el.inner_text().strip() if name_el else ''

                price_el = (item.query_selector(".item-price")
                            or item.query_selector(".price-value")
                            or item.query_selector(".price")
                            or item.query_selector("span[class*='price']"))
                price = price_el.inner_text().strip() if price_el else ''

                img_el = item.query_selector("img")
                image = ''
                if img_el:
                    image = (img_el.get_attribute('src')
                             or img_el.get_attribute('data-src')
                             or img_el.get_attribute('data-altimage')
                             or '')
                    if image.startswith('//'):
                        image = 'https:' + image

                link_el = item.query_selector("a")
                link = link_el.get_attribute('href') if link_el else ''
                link = absolutize(link, 'https://www2.hm.com')

                if not product_name:
                    continue

                raw = {
                    'brand': 'H&M',
                    'name': product_name,
                    'price': price,
                    'image': image,
                    'product_url': link,
                    'category': name,
                }
                rows.append(normalize_product(raw, source='hm'))
            except Exception as e:
                print(f"     skip: {e}")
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
            save_csv(all_rows, 'hm_products.csv', mode='w')

        browser.close()
    print(f"\nDONE. {len(all_rows)} H&M products scraped.")


if __name__ == '__main__':
    main()
