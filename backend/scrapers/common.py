"""
Shared utilities for all scrapers.
Unified product schema so everything feeds into one database.
"""

import random
import time
import re
import pandas as pd
from pathlib import Path
from datetime import datetime


USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
]


def random_ua():
    return random.choice(USER_AGENTS)


def polite_sleep(min_sec=2, max_sec=5):
    """Random delay so we're not hammering servers."""
    time.sleep(random.uniform(min_sec, max_sec))


def parse_price(price_str):
    """
    'Rs. 1,418' / '₹1418' / 'INR 1,418.00' / 'MRP: ₹1,899.50' -> integer rupees
    Returns None if unparseable.
    """
    if not price_str:
        return None
    s = str(price_str)
    # Strip currency labels first — the period in 'Rs.' confuses decimal parsing
    for sym in ['Rs.', 'Rs', 'INR', 'MRP:', 'MRP', '₹', '$', 'USD', '€', '£']:
        s = s.replace(sym, '')
    # Strip commas (Indian thousand separators) and whitespace
    s = s.replace(',', '').strip()
    # Keep only digits and a single decimal point
    cleaned = re.sub(r'[^\d.]', '', s)
    if not cleaned:
        return None
    if cleaned.count('.') > 1:
        parts = cleaned.split('.')
        cleaned = ''.join(parts[:-1]) + '.' + parts[-1]
    try:
        return int(float(cleaned))
    except ValueError:
        return None


def normalize_product(raw, source):
    """Map a scraped row to the unified schema. Pass missing fields as ''."""
    return {
        'source': source,
        'scraped_at': datetime.now().isoformat(timespec='seconds'),
        'brand': (raw.get('brand') or '').strip(),
        'name': (raw.get('name') or '').strip(),
        'category': (raw.get('category') or '').strip(),
        'price_raw': raw.get('price', ''),
        'price_inr': parse_price(raw.get('price')),
        'image_url': raw.get('image', ''),
        'product_url': raw.get('product_url', ''),
        'rating': raw.get('rating', ''),
        'reviews': raw.get('reviews', ''),
        'description': (raw.get('description') or '').strip(),
        'colors': raw.get('colors', ''),
        'tags': raw.get('tags', ''),
    }


def save_csv(rows, filename, mode='w'):
    """Save list of dicts to data/<filename>. mode='a' appends without header."""
    if not rows:
        print(f"  (nothing to save to {filename})")
        return
    df = pd.DataFrame(rows)
    output = Path(__file__).parent / 'data' / filename
    output.parent.mkdir(exist_ok=True)
    header = (mode == 'w') or not output.exists()
    df.to_csv(output, mode=mode, header=header, index=False, encoding='utf-8')
    print(f"  Saved {len(rows)} rows -> {output}")


def absolutize(link, base):
    """Turn a relative link into an absolute URL. Idempotent."""
    if not link:
        return ''
    if link.startswith('http'):
        return link
    if link.startswith('//'):
        return 'https:' + link
    return base.rstrip('/') + '/' + link.lstrip('/')
