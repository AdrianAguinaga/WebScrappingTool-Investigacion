"""Dev wrapper: python scripts/run_all.py ai_accounting"""
import sys
from wscrap.cli import run_all

if __name__ == "__main__":
    topic = sys.argv[1] if len(sys.argv) > 1 else "ai_accounting"
    run_all(topic=topic, sources="seeds,feeds,sitemaps,search,social", limit=1000, verbose=True)
