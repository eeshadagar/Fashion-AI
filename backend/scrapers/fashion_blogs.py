"""
Fashion blog scraper - URL-pattern strategy.

Instead of guessing CSS classes (which sites change every redesign), we:
  1. Fetch the listing page
  2. Walk ALL <a> tags
  3. Filter to URLs matching that site's article URL pattern (these rarely change)
  4. Pull title from link text, or the nearest heading if link text is empty
  5. Dedupe by URL

If a site returns 0 articles, dump its HTML to data/debug_<source>.html so we
can inspect the actual structure and add targeted selectors as a fallback.
"""

import re
import requests
from bs4 import BeautifulSoup
from datetime import datetime
from pathlib import Path
from common import polite_sleep, save_csv, absolutize, random_ua


HEADERS_TEMPLATE = {
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'en-IN,en-US;q=0.9,en;q=0.8',
    'Accept-Encoding': 'gzip, deflate, br',
    'DNT': '1',
    'Connection': 'keep-alive',
    'Upgrade-Insecure-Requests': '1',
}


def make_headers():
    h = HEADERS_TEMPLATE.copy()
    h['User-Agent'] = random_ua()
    return h


# URL patterns are the stable signal. CSS classes are not.
#
# 'url_path_regex' is matched against the PATH portion of an href
# 'reject_path_regex' catches false positives like /category/ /tag/ /author/ pages
SOURCES = [
    {
        'name': 'Vogue India',
        'list_urls': [
            'https://www.vogue.in/fashion',
            'https://www.vogue.in/',
        ],
        'base': 'https://www.vogue.in',
        'url_path_regex': re.compile(r'^/(fashion|beauty|story|content)/[^/]*[a-z]{3,}[^/]*/?$'),
        'reject_path_regex': re.compile(r'/(tag|author|category|page)/'),
    },
    {
        'name': 'Elle India',
        'list_urls': [
            'https://elle.in/category/fashion/',
            'https://elle.in/category/fashion/trends/',
            'https://elle.in/',
        ],
        'base': 'https://elle.in',
        'url_path_regex': re.compile(r'^/[a-z][a-z0-9-]{20,}/?$'),
        'reject_path_regex': re.compile(r'/(category|tag|author|page|wp-)/'),
    },
    {
        'name': 'Pinkvilla Fashion',
        'list_urls': [
            'https://www.pinkvilla.com/fashion',
            'https://www.pinkvilla.com/',
        ],
        'base': 'https://www.pinkvilla.com',
        'url_path_regex': re.compile(r'^/(fashion|trends|lifestyle|entertainment/fashion)/[a-z][a-z0-9-]{15,}'),
        'reject_path_regex': re.compile(r'/(tag|user|page)/'),
    },
    {
        'name': 'Cosmopolitan India',
        'list_urls': [
            'https://www.cosmopolitan.in/fashion',
            'https://www.cosmopolitan.in/',
        ],
        'base': 'https://www.cosmopolitan.in',
        'url_path_regex': re.compile(r'^/(fashion|style)/[a-z][a-z0-9-]{15,}'),
        'reject_path_regex': re.compile(r'/(tag|author|category|page)/'),
    },
    {
        'name': "Harper's Bazaar India",
        'list_urls': [
            'https://www.harpersbazaar.in/fashion',
            'https://www.harpersbazaar.in/',
        ],
        'base': 'https://www.harpersbazaar.in',
        'url_path_regex': re.compile(r'^/(fashion|style|culture/fashion)/[a-z][a-z0-9-]{15,}'),
        'reject_path_regex': re.compile(r'/(tag|author|category|page)/'),
    },
]

MAX_ARTICLES_PER_SOURCE = 20

BODY_SELECTORS_GENERIC = [
    'article',
    '[itemprop="articleBody"]',
    '[class*="article-body"]',
    '[class*="article-content"]',
    '[class*="post-content"]',
    '[class*="entry-content"]',
    '[class*="story-body"]',
    '[class*="content-body"]',
    '.field--name-body',
    'main',
]


def fetch(url):
    """GET with random UA + timeout. Returns (status, soup, html)."""
    try:
        r = requests.get(url, headers=make_headers(), timeout=25)
        if r.status_code != 200:
            return r.status_code, None, ''
        return 200, BeautifulSoup(r.text, 'html.parser'), r.text
    except Exception as e:
        print(f"     fetch error: {e}")
        return None, None, ''


def get_link_title(a_tag):
    """Pull the best title for this link."""
    text = a_tag.get_text(strip=True)
    if text and len(text) >= 10:
        return text

    for attr in ('title', 'aria-label'):
        v = a_tag.get(attr, '').strip()
        if v and len(v) >= 10:
            return v

    img = a_tag.find('img')
    if img:
        alt = img.get('alt', '').strip()
        if alt and len(alt) >= 10:
            return alt

    parent = a_tag.parent
    for _ in range(4):
        if not parent:
            break
        h = parent.find(['h1', 'h2', 'h3', 'h4'])
        if h:
            ht = h.get_text(strip=True)
            if ht and len(ht) >= 10:
                return ht
        parent = parent.parent
    return ''


def extract_links_from_page(soup, source):
    """Return list of {'title', 'url'} dicts for article-looking links."""
    seen = {}
    all_anchors = soup.find_all('a', href=True)

    for a in all_anchors:
        href = a['href'].strip()
        if not href or href.startswith('#') or href.startswith('mailto:'):
            continue

        full_url = absolutize(href, source['base'])
        if source['base'] not in full_url:
            continue
        path = full_url[len(source['base']):]
        clean_path = path.split('?')[0].split('#')[0]

        if source['reject_path_regex'].search(clean_path):
            continue
        if not source['url_path_regex'].search(clean_path):
            continue

        if full_url in seen:
            continue

        title = get_link_title(a)
        if not title:
            continue

        seen[full_url] = title

    return [{'title': t, 'url': u} for u, t in seen.items()]


def fetch_article_body(url):
    """Pull first ~6 paragraphs from the article page."""
    status, soup, _ = fetch(url)
    if not soup:
        return ''
    for sel in BODY_SELECTORS_GENERIC:
        body = soup.select_one(sel)
        if body:
            paras = body.find_all('p')[:6]
            text = ' '.join(p.get_text(strip=True) for p in paras)
            if len(text) > 80:
                return text[:2000]
    paras = soup.find_all('p')[:10]
    return ' '.join(p.get_text(strip=True) for p in paras)[:2000]


def dump_debug(name, html):
    """Save raw HTML so we can debug failing sites."""
    safe_name = name.replace(' ', '_').replace("'", '').replace('/', '_')
    debug_path = Path(__file__).parent / 'data' / f'debug_{safe_name}.html'
    debug_path.parent.mkdir(exist_ok=True)
    debug_path.write_text(html, encoding='utf-8', errors='ignore')
    print(f"     saved HTML for inspection -> {debug_path.name}")


def scrape_source(source):
    print(f"\n=== {source['name']} ===")
    all_links = {}
    saved_debug = False

    for list_url in source['list_urls']:
        if len(all_links) >= MAX_ARTICLES_PER_SOURCE:
            break
        print(f"  list: {list_url}")
        status, soup, html = fetch(list_url)
        if not soup:
            print(f"     status {status} - skipping")
            continue
        links = extract_links_from_page(soup, source)
        print(f"     {len(links)} article-like links found")
        for link in links:
            if len(all_links) >= MAX_ARTICLES_PER_SOURCE:
                break
            all_links[link['url']] = link['title']

        if not links and html and not all_links and not saved_debug:
            dump_debug(source['name'], html)
            saved_debug = True

        polite_sleep(2, 4)

    article_list = [{'title': t, 'url': u} for u, t in all_links.items()]
    print(f"  collected {len(article_list)} unique articles, fetching bodies...")

    rows = []
    for art in article_list:
        polite_sleep(2, 4)
        body = fetch_article_body(art['url'])
        rows.append({
            'source': source['name'],
            'scraped_at': datetime.now().isoformat(timespec='seconds'),
            'title': art['title'],
            'url': art['url'],
            'snippet': body,
        })
        print(f"     [{len(rows)}] {art['title'][:70]}")
    return rows


def main():
    all_rows = []
    for source in SOURCES:
        rows = scrape_source(source)
        all_rows.extend(rows)
        save_csv(all_rows, 'fashion_blog_articles.csv', mode='w')
        polite_sleep(4, 7)
    print(f"\nDONE. {len(all_rows)} articles across {len(SOURCES)} publications.")


if __name__ == '__main__':
    main()