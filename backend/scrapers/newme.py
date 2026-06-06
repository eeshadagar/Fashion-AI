"""
Newme scraper (newme.asia).

Newme renders products as plain <a href='/product/<slug>'> tags with all
metadata packed into the inner text — no .product wrapper class.

Strategy: find all anchor tags with href matching /product/, then regex
out the name, rating, MRP, and best price from the inner text.

Sample inner text:
  "Maroon One Shoulder Ruched Maxi Dress★4.7Maroon One Shoulder Ruched Maxi Dress₹699MRP : ₹949Best Price:₹630*"

Output: data/newme_products.csv
"""

import re
from playwright.sync_api import sync_playwright
from common import polite_sleep, normalize_product, save_csv, absolutize, random_ua


CATEGORIES = {
    'Women Dresses':       'https://newme.asia/womens-collection/dresses',
    'Women Maxi':          'https://newme.asia/womens-collection/maxi',
    'Women Midi':          'https://newme.asia/womens-collection/midi',
    'Women Tops':          'https://newme.asia/womens-collection/tops',
    'Women T-Shirts':      'https://newme.asia/womens-collection/tshirts',
    'Women Blouses':       'https://newme.asia/womens-collection/blouses',
    'Women Bottoms':       'https://newme.asia/womens-collection/bottoms',
    'Women Co-ords':       'https://newme.asia/womens-collection/co-ords',
    'Women Jumpsuits':     'https://newme.asia/womens-collection/jumpsuits',
    'Women Jackets':       'https://newme.asia/womens-collection/jackets-and-coats',
    'Women Sweaters':      'https://newme.asia/womens-collection/sweaters-and-sweatshirts',
    'Women Winter Wear':   'https://newme.asia/womens-collection/winterwear',
    'Women Jewellery':     'https://newme.asia/womens-collection/jewellery',
    'Women Accessories':   'https://newme.asia/womens-collection/accessories',
    'Women Bags':          'https://newme.asia/womens-collection/bags',
    'Women Lingerie':      'https://newme.asia/womens-collection/lingerie',
    'Denim':               'https://newme.asia/collection/denim-products',
}

PAGES_PER_CATEGORY = 2
SCROLL_PASSES = 4

# Regex patterns to extract from the packed text content
RX_RATING = re.compile(r'\u2605\s*(\d+\.?\d*)')           # ★4.7
RX_MRP = re.compile(r'MRP\s*:?\s*\u20b9\s*(\d[\d,]*)', re.IGNORECASE)   # MRP: ₹949
RX_BEST = re.compile(r'Best\s*Price\s*:?\s*\u20b9\s*(\d[\d,]*)', re.IGNORECASE)  # Best Price: ₹630
RX_ANY_PRICE = re.compile(r'\u20b9\s*(\d[\d,]*)')          # any ₹NNN


def extract_from_text(text):
    """Pull name, rating, mrp, best_price from packed Newme card text."""
    rating_match = RX_RATING.search(text)
    rating = rating_match.group(1) if rating_match else ''

    mrp_match = RX_MRP.search(text)
    mrp = mrp_match.group(1).replace(',', '') if mrp_match else ''

    best_match = RX_BEST.search(text)
    best_price = best_match.group(1).replace(',', '') if best_match else ''

    # Name: everything before the first ★ (rating star)
    if rating_match:
        name = text[:rating_match.start()].strip()
    else:
        # Fallback: take everything before the first ₹
        price_match = RX_ANY_PRICE.search(text)
        name = text[:price_match.start()].strip() if price_match else text.strip()

    # Strip trailing discount badge like "-34% OFF"
    name = re.sub(r'-\d+%\s*OFF\s*$', '', name).strip()

    return name, rating, mrp, best_price


def dismiss_overlays(page):
    for selector in [
        "button:has-text('Accept')",
        "button:has-text('Allow')",
        "button:has-text('Close')",
        "[class*='popup'] [class*='close']",
        "[class*='modal'] button",
    ]:
        try:
            page.click(selector, timeout=1500)
            print(f"     dismissed {selector}")
            break
        except Exception:
            continue


def get_card_text(a):
    """Try the anchor, then ancestors. Return (source_label, text) with the
    longest non-empty text found. Newme often puts price/name in siblings of
    the anchor, so we have to climb the tree."""
    candidates = []
    try:
        t = (a.inner_text() or '').strip()
        candidates.append(('anchor', t))
    except Exception:
        pass
    try:
        t = a.evaluate(
            "el => el.parentElement ? (el.parentElement.innerText || '') : ''"
        ).strip()
        candidates.append(('parent', t))
    except Exception:
        pass
    try:
        t = a.evaluate(
            "el => { let p = el.parentElement && el.parentElement.parentElement; "
            "return p ? (p.innerText || '') : ''; }"
        ).strip()
        candidates.append(('grandparent', t))
    except Exception:
        pass
    # Sort by length descending, take longest
    candidates.sort(key=lambda c: len(c[1]), reverse=True)
    return candidates[0] if candidates else ('none', '')


def scrape_page(page, name, url, is_first_page=False):
    rows = []
    try:
        page.goto(url, timeout=40000, wait_until='domcontentloaded')
        page.wait_for_timeout(3000)
        dismiss_overlays(page)

        for _ in range(SCROLL_PASSES):
            page.evaluate("window.scrollBy(0, 1200)")
            page.wait_for_timeout(1200)

        anchors = page.query_selector_all("a[href*='/product/']")
        print(f"     found {len(anchors)} product anchors")

        seen = set()
        debug_printed = 0
        for a in anchors:
            try:
                href = a.get_attribute('href') or ''
                link = absolutize(href, 'https://newme.asia')
                if not link or link in seen:
                    continue

                source_label, text = get_card_text(a)

                # Debug: on the first page, log what the first 2 anchors look like
                if is_first_page and debug_printed < 2:
                    print(f"     DEBUG anchor #{debug_printed+1}: text from <{source_label}> "
                          f"({len(text)} chars): {text[:180]!r}")
                    debug_printed += 1

                if not text or len(text) < 5:
                    continue

                product_name, rating, mrp, best_price = extract_from_text(text)
                if not product_name:
                    continue

                price_str = best_price or mrp
                if not price_str:
                    m = RX_ANY_PRICE.search(text)
                    price_str = m.group(1).replace(',', '') if m else ''

                img_el = a.query_selector("img")
                image = ''
                if img_el:
                    image = (img_el.get_attribute('src')
                             or img_el.get_attribute('data-src')
                             or img_el.get_attribute('data-lazy-src')
                             or '')
                    if image and image.startswith('//'):
                        image = 'https:' + image

                seen.add(link)

                raw = {
                    'brand': 'Newme',
                    'name': product_name,
                    'price': f"\u20b9{price_str}" if price_str else '',
                    'image': image,
                    'product_url': link,
                    'category': name,
                    'rating': rating,
                }
                rows.append(normalize_product(raw, source='newme'))
            except Exception as e:
                print(f"     skip anchor: {e}")

        print(f"     extracted {len(rows)} unique products")
    except Exception as e:
        print(f"     page error: {e}")
    return rows


def scrape_category(page, name, base_url):
    all_rows = []
    print(f"\n=== Newme: {name} ===")
    seen_urls = set()
    for page_num in range(1, PAGES_PER_CATEGORY + 1):
        url = base_url if page_num == 1 else f"{base_url}?p={page_num}"
        print(f"  page {page_num} -> {url}")
        rows = scrape_page(page, name, url, is_first_page=(page_num == 1))
        new = [r for r in rows if r['product_url'] not in seen_urls]
        for r in new:
            seen_urls.add(r['product_url'])
        all_rows.extend(new)
        if len(new) < 5:
            break
        polite_sleep(3, 6)
    print(f"  total {len(all_rows)} for {name}")
    return all_rows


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
            save_csv(all_rows, 'newme_products.csv', mode='w')
            polite_sleep(3, 6)

        browser.close()
    print(f"\nDONE. {len(all_rows)} Newme products scraped.")


if __name__ == '__main__':
    main()
