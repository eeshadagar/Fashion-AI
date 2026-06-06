# Fashion Stylist — Scraper Suite

Data-gathering pipeline for the AI Fashion Stylist dissertation project.
Pulls product data from Indian retailers + trend signals from social/editorial sources.

## What gets scraped

| Source | Type | What we get | Output file |
|---|---|---|---|
| **Myntra** | Retailer | Brand, name, price, image, URL, category. Optional: rating, reviews, description (set `FETCH_DETAILS=True`) | `myntra_all_products.csv` |
| **Zara India** | Retailer | Name, price, image, URL, category | `zara_products.csv` |
| **H&M India** | Retailer | Name, price, image, URL, category | `hm_products.csv` |
| **Pinterest** | Trend signal | Pin image, alt-text description, source URL, by search intent | `pinterest_pins.csv` |
| **Fashion blogs** | Trend signal | Vogue/Elle/Pinkvilla/Cosmo/Bazaar India — article title + body snippet | `fashion_blog_articles.csv` |
| **Instagram** | Trend signal | Hashtag posts — caption, likes, comments, image, posted_at | `instagram_posts.csv` |

## Setup

```bash
# 1. Install Python deps
pip install -r requirements.txt

# 2. Install Playwright browsers (one-time, ~300MB)
playwright install chromium

# 3. (Optional) Log in to Instagram for better rate limits
instaloader -l YOUR_THROWAWAY_USERNAME
# Then uncomment the load_session_from_file lines in instagram.py
```

## Running

```bash
# Run everything except Instagram (fastest path to a dataset)
python run_all.py

# Run a specific scraper
python myntra_multi.py
python zara.py
python pinterest.py

# Include Instagram (slow, rate-limited)
python run_all.py --include-ig

# Run only certain ones
python run_all.py blogs pinterest
```

Expected runtime on a single laptop with reasonable bandwidth:
- Blogs: 5–10 minutes
- Pinterest: 30–45 minutes (depends on query count)
- Myntra (all categories): 60–90 minutes
- Zara: 45–60 minutes
- H&M: 30–45 minutes
- Instagram: 1.5–3 hours and frequently throttled

## Unified product schema

All retailer scrapers (Myntra, Zara, H&M) emit the same columns:

```
source           Origin: 'myntra' | 'zara' | 'hm'
scraped_at       ISO timestamp
brand            Brand name (Zara/H&M = brand name; Myntra = actual brand)
name             Product name
category         Friendly category label
price_raw        Original string ('Rs. 1,418')
price_inr        Parsed integer (1418), or null
image_url        Direct image URL
product_url      Absolute product page URL
rating           Stars (Myntra detailed only)
reviews          Review count (Myntra detailed only)
description      Long description (Myntra detailed only)
colors           Comma-separated (populated by post-processing)
tags             Comma-separated (populated by post-processing)
```

Trend signal scrapers (Pinterest, blogs, Instagram) have their own schemas —
see headers of their CSVs.

## Folder layout

```
scrapers/
├── common.py            # Shared utilities: schema, price parsing, polite delays
├── myntra_multi.py      # Extended Myntra (many categories)
├── zara.py              # Zara India
├── hm.py                # H&M India
├── pinterest.py         # Pinterest search queries
├── fashion_blogs.py     # Vogue / Elle / Pinkvilla / Cosmo / Bazaar India
├── instagram.py         # IG hashtags (with rate-limit caveats)
├── run_all.py           # Orchestrator
├── requirements.txt
├── README.md            # this file
└── data/                # All CSVs land here
    ├── myntra_all_products.csv
    ├── zara_products.csv
    ├── hm_products.csv
    ├── pinterest_pins.csv
    ├── fashion_blog_articles.csv
    └── instagram_posts.csv
```

## What breaks and how to fix it

These scrapers depend on CSS selectors that retailers change without notice.

**Symptom: "no items found — selectors may have changed"**

1. Open the target URL in a real browser
2. Right-click a product card → Inspect
3. Find the outermost `<li>` or `<article>` element containing the card
4. Note its class name or `data-*` attribute
5. Add it to the `item_selectors` list at the top of the corresponding scraper's `scrape_category()` function

**Symptom: cards found but all fields empty**

Same process for inner selectors (name, price, image). Update the multi-selector fallback chains in `scrape_category()`.

**Symptom: Pinterest stops loading more pins**

Pinterest sometimes serves a "join Pinterest" wall after N anonymous visits. Either:
- Log in to Pinterest in a separate browser, export cookies, load them in Playwright context
- Use a VPN to rotate IP
- Reduce queries per session

**Symptom: Instagram blocked / "challenge_required"**

This is the normal failure mode. Wait 30–60 minutes, switch to a different network, or use a logged-in throwaway session.

## Ethics & legality (for your dissertation methodology chapter)

- **Robots.txt**: All scrapers respect reasonable rate limits (2–8s between requests). They do not bypass authentication or CAPTCHAs.
- **Volume**: Each run targets ~500–2000 items per source — orders of magnitude below what a search engine crawler does.
- **ToS**: Myntra, Zara, H&M, and Pinterest do not explicitly prohibit personal/research scraping in their public ToS but request "no automated access." Instagram's ToS does prohibit scraping; use it sparingly and cite the limitation in your thesis.
- **Data redistribution**: Scraped data is for training/evaluating the stylist model. Do not republish the CSVs publicly. Do not include scraped product images directly in the dissertation — link to source URLs or use AI-generated illustrative images.
- **Citation**: In your methodology, document scrape dates, query terms, and approximate volumes. Reviewers care more about reproducibility than getting fresh data.

## Next steps (after scraping)

Once you have the CSVs, the pipeline is roughly:

1. **Clean & dedupe** — `pd.read_csv` everything, drop duplicates on `product_url`, normalize brand names.
2. **NLP trend extraction** (your Module 2) — Run captions/descriptions through spaCy or sentence-transformers. Extract noun phrases, group by frequency, weight by recency.
3. **Image embeddings** (your Module 3) — Pass `image_url` lists through FashionCLIP. Store as vectors in MongoDB or a vector store (Qdrant, Pinecone).
4. **Trend ranking** (your Module 5) — Aggregate captions/descriptions by aesthetic+occasion, weight by post recency and engagement (likes / comments on IG, repins on Pinterest).
5. **Wire to backend** — Expose `/trends?city=&aesthetic=&occasion=` returning ranked terms; `/products?max_price=&category=&color=` returning matched products.
