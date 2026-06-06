"""
Instagram hashtag scraper.

==============================================================================
HONEST WARNINGS — READ BEFORE RUNNING
==============================================================================

1. Instagram's ToS prohibits scraping. This script is for low-volume academic
   research only. Cite the data in your dissertation; don't redistribute it.

2. Instagram rate-limits aggressively. You'll typically get 20-100 posts per
   hashtag before throttling kicks in. After throttling, sleep 5-15 minutes
   and try a different hashtag, or run from a different IP.

3. `instaloader` works WITHOUT login for public hashtags but you'll get more
   data and fewer blocks if you log in once with `instaloader -l yourusername`
   in the terminal first. Use a throwaway account, not your personal one.

4. Sometimes Instagram serves empty pages or "challenge required" pages even
   without scraping — they update their internal API monthly. If this script
   stops working entirely, check instaloader's GitHub issues.

==============================================================================
PRODUCTION ALTERNATIVES
==============================================================================
- Instagram Graph API (official): https://developers.facebook.com/docs/instagram-api/
  Requires a Facebook Business account and app approval (1-2 weeks).
- RapidAPI Instagram services (~$10-50/month, more reliable).
- Bright Data / Apify Instagram scrapers (enterprise, $$$).

==============================================================================

Output: data/instagram_posts.csv
"""

import csv
import time
import random
from pathlib import Path
from datetime import datetime

try:
    import instaloader
except ImportError:
    raise SystemExit(
        "Install instaloader first: pip install instaloader"
    )


HASHTAGS = [
    # Aesthetics
    'oldmoneyaesthetic',
    'streetwearfashion',
    'coquetteaesthetic',
    'cleangirlaesthetic',
    'koreanfashion',
    'y2kfashion',
    'indowestern',
    'minimaliststyle',
    'bohofashion',
    # Indian occasions
    'indianweddingoutfit',
    'haldioutfit',
    'sangeetoutfit',
    'collegeoutfit',
    'desifashion',
    # Generic
    'ootdindia',
    'outfitinspo',
    'fashioninspo',
]

MAX_POSTS_PER_TAG = 25       # be conservative — IG throttles fast
SLEEP_BETWEEN_POSTS = (3, 7)
SLEEP_AFTER_ERROR = (60, 120)
SLEEP_BETWEEN_TAGS = (15, 30)


def main():
    L = instaloader.Instaloader(
        download_pictures=False,
        download_videos=False,
        download_video_thumbnails=False,
        download_geotags=False,
        download_comments=False,
        save_metadata=False,
        compress_json=False,
        sleep=True,                # let instaloader add its own delays too
        quiet=False,
    )

    # OPTIONAL: load saved login session for better rate limits
    # Uncomment after running `instaloader -l YOUR_USERNAME` in terminal
    # try:
    #     L.load_session_from_file('YOUR_USERNAME')
    #     print("Loaded session.")
    # except FileNotFoundError:
    #     print("No saved session — running anonymously (lower limits).")

    output_path = Path(__file__).parent / 'data' / 'instagram_posts.csv'
    output_path.parent.mkdir(exist_ok=True)

    fieldnames = [
        'source', 'scraped_at', 'hashtag', 'shortcode', 'post_url',
        'caption', 'likes', 'comments', 'image_url', 'posted_at',
        'is_video', 'hashtags_in_caption',
    ]

    with open(output_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        for tag in HASHTAGS:
            print(f"\n{'=' * 60}\n#{tag}\n{'=' * 60}")
            try:
                hashtag = instaloader.Hashtag.from_name(L.context, tag)
                count = 0
                for post in hashtag.get_posts():
                    if count >= MAX_POSTS_PER_TAG:
                        break
                    try:
                        caption = post.caption or ''
                        # Pull hashtags out of caption for trend analysis
                        tags_in_caption = [
                            w.lstrip('#')
                            for w in caption.split()
                            if w.startswith('#')
                        ]

                        row = {
                            'source': 'instagram',
                            'scraped_at': datetime.now().isoformat(timespec='seconds'),
                            'hashtag': tag,
                            'shortcode': post.shortcode,
                            'post_url': f"https://www.instagram.com/p/{post.shortcode}/",
                            'caption': caption[:1000],
                            'likes': post.likes,
                            'comments': post.comments,
                            'image_url': post.url,
                            'posted_at': post.date_utc.isoformat() if post.date_utc else '',
                            'is_video': post.is_video,
                            'hashtags_in_caption': '|'.join(tags_in_caption[:20]),
                        }
                        writer.writerow(row)
                        f.flush()  # persist immediately
                        count += 1
                        print(f"  [{count}/{MAX_POSTS_PER_TAG}] {post.shortcode} "
                              f"({post.likes} likes)")
                        time.sleep(random.uniform(*SLEEP_BETWEEN_POSTS))
                    except instaloader.exceptions.ConnectionException as e:
                        print(f"  Connection error: {e}")
                        print(f"  Sleeping for rate limit...")
                        time.sleep(random.uniform(*SLEEP_AFTER_ERROR))
                    except Exception as e:
                        print(f"  Skip post: {e}")

                print(f"  Collected {count} posts for #{tag}")
            except instaloader.exceptions.LoginRequiredException:
                print(f"  Login required for #{tag} — skipping. "
                      "Run `instaloader -l USERNAME` to log in.")
            except Exception as e:
                print(f"  Hashtag error: {e}")
                time.sleep(random.uniform(*SLEEP_AFTER_ERROR))

            # Polite gap between hashtags
            time.sleep(random.uniform(*SLEEP_BETWEEN_TAGS))

    print(f"\nDONE. Output: {output_path}")


if __name__ == '__main__':
    main()
