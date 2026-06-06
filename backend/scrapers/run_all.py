"""
Run all scrapers in sequence.

Usage:
    python run_all.py              # runs everything except instagram
    python run_all.py --include-ig # also runs instagram
    python run_all.py myntra zara  # runs only specified scrapers

Recommendation: run during off-peak hours (late night IST). Sites are less
likely to throttle, and you won't impact real shoppers.
"""

import subprocess
import sys
from pathlib import Path


SCRAPERS = {
    'myntra':     'myntra_multi.py',
    'zara':       'zara.py',
    'hm':         'hm.py',
    'pinterest':  'pinterest.py',
    'blogs':      'fashion_blogs.py',
    'instagram':  'instagram.py',
}

# Run instagram only when explicitly requested — it's slow + flaky
DEFAULT_ORDER = ['blogs', 'pinterest', 'myntra', 'zara', 'hm']


def run(script_name):
    print(f"\n{'#' * 70}")
    print(f"# RUNNING {script_name}")
    print(f"{'#' * 70}\n")
    path = Path(__file__).parent / script_name
    result = subprocess.run([sys.executable, str(path)])
    if result.returncode != 0:
        print(f"!! {script_name} exited with code {result.returncode}")
    return result.returncode


def main():
    args = sys.argv[1:]

    if not args:
        targets = DEFAULT_ORDER
    elif '--include-ig' in args:
        targets = DEFAULT_ORDER + ['instagram']
    else:
        # Specific scrapers requested
        targets = [a for a in args if a in SCRAPERS]
        if not targets:
            print(f"Unknown scrapers. Available: {list(SCRAPERS.keys())}")
            return

    print(f"Running {len(targets)} scrapers: {targets}")
    for name in targets:
        run(SCRAPERS[name])

    print("\n\nAll scrapers complete. Data is in scrapers/data/")


if __name__ == '__main__':
    main()
