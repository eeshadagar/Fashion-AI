"""
Little Box scraper (littleboxindia.com).

Little Box runs on Shopify, which exposes a public JSON API at
  /collections/<handle>/products.json?limit=250&page=N

No Playwright needed — just requests + JSON parsing.
This is the most reliable and fastest scraper in the suite.

Output: data/littlebox_products.csv
"""

import requests
import re
import time
import random
from datetime import datetime
from common import normalize_product, save_csv, random_ua, polite_sleep


BASE = 'https://littleboxindia.com'

# Shopify collection handles (the slug after /collections/)
# Discover more by browsing the site and noting the URL patterns.
COLLECTIONS = {
    'New Arrivals':       'new-arrivals',
    'Dresses':            'dresses',
    'Mini Dresses':       'mini-dresses',
    'Midi Dresses':       'midi-dresses',
    'Maxi Dresses':       'maxi-dresses',
    'Bodycon Dresses':    'bodycon-dresses',
    'Floral Dresses':     'floral-dresses',
    'Cocktail Dresses':   'cocktail-dresses',
    'Party Wear Dresses': 'party-wear-dresses',
    'Birthday Dresses':   'birthday-dresses',
    'Tops':               'tops',
    'Co-ord Sets':        'co-ord-sets',
    'Trousers':           'trousers',
    'Skirts':             'skirts',
    'Jeans':              'jeans',
    'Jackets':            'jackets',
    'Footwear':           'footwear',
    'Heels':              'heels',
    'Bags':               'bags',
    'Accessories':        'accessories',
}

LIMIT = 250          # Shopify max per page
MAX_PAGES = 8        # safety cap


def strip_html(html):
    """Crude HTML tag stripper for product descriptions."""
    if not html:
        return ''
    text = re.sub(r'<[^>]+>', ' ', html)
    text = re.sub(r'\s+', ' ', text).strip()
    return text[:1500]


def fetch_collection_page(handle, page=1):
    """Hit the Shopify products.json endpoint. Returns list of products."""
    url = f"{BASE}/collections/{handle}/products.json?limit={LIMIT}&page={page}"
    headers = {
        'User-Agent': random_ua(),
        'Accept': 'application/json',
        'Accept-Language': 'en-IN,en;q=0.9',
    }
    try:
        r = requests.get(url, headers=headers, timeout=20)
        if r.status_code != 200:
            print(f"     status {r.status_code} for {url}")
            return []
        data = r.json()
        return data.get('products', [])
    except Exception as e:
        print(f"     fetch error: {e}")
        return []


def parse_product(p, category_name):
    """Map a Shopify product object to our unified schema."""
    title = p.get('title', '').strip()
    handle = p.get('handle', '')
    vendor = p.get('vendor', '') or 'Littlebox'
    body = strip_html(p.get('body_html', ''))
    tags = p.get('tags', []) or []
    product_type = p.get('product_type', '')

    # Variants: first available variant's price wins
    variants = p.get('variants', []) or []
    price = ''
    compare_at = ''
    for v in variants:
        if v.get('available') and v.get('price'):
            price = v['price']
            compare_at = v.get('compare_at_price') or ''
            break
    # Fall back to first variant if none available
    if not price and variants:
        price = variants[0].get('price', '')
        compare_at = variants[0].get('compare_at_price') or ''

    # Image: primary image src
    images = p.get('images', []) or []
    image = images[0].get('src', '') if images else ''

    # Build the canonical product URL
    product_url = f"{BASE}/products/{handle}" if handle else ''

    raw = {
        'brand': vendor,
        'name': title,
        'price': f"\u20b9{price}" if price else '',
        'image': image,
        'product_url': product_url,
        'category': category_name,
        'description': body,
        'tags': '|'.join(tags) if isinstance(tags, list) else str(tags),
    }
    normalized = normalize_product(raw, source='littlebox')
    # Stash extra Shopify fields in the tags column
    extras = []
    if product_type:
        extras.append(f"type={product_type}")
    if compare_at:
        extras.append(f"compare_at={compare_at}")
    if extras:
        existing = normalized.get('tags', '')
        normalized['tags'] = (existing + '|' + '|'.join(extras)).strip('|')
    return normalized


def scrape_collection(name, handle):
    print(f"\n=== Little Box: {name} ({handle}) ===")
    rows = []
    for page in range(1, MAX_PAGES + 1):
        products = fetch_collection_page(handle, page)
        if not products:
            break
        print(f"  page {page}: got {len(products)} products")
        for p in products:
            rows.append(parse_product(p, name))
        if len(products) < LIMIT:
            break  # last page
        polite_sleep(2, 4)
    print(f"  -> {len(rows)} total for {name}")
    return rows


def main():
    all_rows = []
    seen = set()
    for name, handle in COLLECTIONS.items():
        rows = scrape_collection(name, handle)
        # Dedupe across collections by product_url
        for r in rows:
            if r['product_url'] and r['product_url'] not in seen:
                seen.add(r['product_url'])
                all_rows.append(r)
        save_csv(all_rows, 'littlebox_products.csv', mode='w')
        polite_sleep(2, 4)
    print(f"\nDONE. {len(all_rows)} unique Little Box products scraped.")


if __name__ == '__main__':
    main()
