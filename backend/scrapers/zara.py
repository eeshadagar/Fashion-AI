"""
Zara India scraper.

Zara's site is heavily JS-driven and they change class names regularly.
This script uses multiple fallback selectors. Expect to fix them once or twice a year.

Output: data/zara_products.csv
"""

from playwright.sync_api import sync_playwright
from common import polite_sleep, normalize_product, save_csv, absolutize, random_ua


# Zara organizes by deep links with IDs that occasionally change.
# If a URL 404s, browse zara.com/in/en/ and grab the new one.
CATEGORIES = {
    'Woman Dresses':   'https://www.zara.com/in/en/woman-dresses-l1066.html',
    'Woman Tops':      'https://www.zara.com/in/en/woman-tops-l1322.html',
    'Woman Shirts':    'https://www.zara.com/in/en/woman-shirts-l1217.html',
    'Woman T-Shirts':  'https://www.zara.com/in/en/woman-tshirts-l1180.html',
    'Woman Trousers':  'https://www.zara.com/in/en/woman-trousers-l1335.html',
    'Woman Jeans':     'https://www.zara.com/in/en/woman-jeans-l1119.html',
    'Woman Skirts':    'https://www.zara.com/in/en/woman-skirts-l1299.html',
    'Woman Blazers':   'https://www.zara.com/in/en/woman-blazers-l1055.html',
    'Woman Shoes':     'https://www.zara.com/in/en/woman-shoes-l1251.html',
    'Woman Bags':      'https://www.zara.com/in/en/woman-bags-l1024.html',
    'Man Shirts':      'https://www.zara.com/in/en/man-shirts-l737.html',
    'Man T-Shirts':    'https://www.zara.com/in/en/man-tshirts-l855.html',
    'Man Jeans':       'https://www.zara.com/in/en/man-jeans-l659.html',
    'Man Trousers':    'https://www.zara.com/in/en/man-trousers-l838.html',
    'Man Blazers':     'https://www.zara.com/in/en/man-blazers-l608.html',
}

MAX_PRODUCTS_PER_CATEGORY = 40
SCROLL_PASSES = 8  # how many times to scroll to trigger lazy load


def dismiss_overlays(page):
    """Click cookie / location popups if they appear."""
    for selector in [
        "button[data-qa-id='onetrust-accept-btn-handler']",
        "#onetrust-accept-btn-handler",
        "button:has-text('Accept')",
        "button:has-text('OK')",
    ]:
        try:
            page.click(selector, timeout=1500)
            print(f"     dismissed {selector}")
            break
        except Exception:
            continue


def scrape_category(page, name, url):
    rows = []
    print(f"\n=== Zara: {name} ===")
    print(f"  {url}")
    try:
        page.goto(url, timeout=40000)
        page.wait_for_timeout(5000)
        dismiss_overlays(page)

        # Lazy scroll
        for i in range(SCROLL_PASSES):
            page.evaluate("window.scrollBy(0, 800)")
            page.wait_for_timeout(1200)

        # Multi-selector fallback — Zara changes these
        item_selectors = [
            "li.product-grid-product",
            "article.product-grid-product",
            "li[class*='product-grid-product']",
            "[data-tag-test='product-grid-product']",
            "li.product",
        ]
        items = []
        for sel in item_selectors:
            items = page.query_selector_all(sel)
            if items:
                print(f"     matched {len(items)} items with `{sel}`")
                break

        if not items:
            print("     no items — selectors may have changed. Inspect the page.")
            return rows

        for item in items[:MAX_PRODUCTS_PER_CATEGORY]:
            try:
                # Name
                name_el = (item.query_selector("h2")
                           or item.query_selector(".product-grid-product-info__name")
                           or item.query_selector("[data-tag-test='product-name']")
                           or item.query_selector("a.product-link"))
                product_name = name_el.inner_text().strip() if name_el else ''

                # Price
                price_el = (item.query_selector(".price-current__amount")
                            or item.query_selector(".money-amount__main")
                            or item.query_selector("[data-tag-test='price']")
                            or item.query_selector(".price"))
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
                link = absolutize(link, 'https://www.zara.com')

                if not product_name:
                    continue

                raw = {
                    'brand': 'Zara',
                    'name': product_name,
                    'price': price,
                    'image': image,
                    'product_url': link,
                    'category': name,
                }
                rows.append(normalize_product(raw, source='zara'))
            except Exception as e:
                print(f"     skip: {e}")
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
            save_csv(all_rows, 'zara_products.csv', mode='w')

        browser.close()
    print(f"\nDONE. {len(all_rows)} Zara products scraped.")


if __name__ == '__main__':
    main()
