"""Dev wrapper: python scripts/run_discovery.py ai_accounting seeds,feeds"""
import sys
from wscrap.cli import discover

if __name__ == "__main__":
    topic = sys.argv[1] if len(sys.argv) > 1 else "ai_accounting"
    sources = sys.argv[2] if len(sys.argv) > 2 else "seeds,feeds,sitemaps,search,social"
    discover(topic=topic, sources=sources, verbose=True)
