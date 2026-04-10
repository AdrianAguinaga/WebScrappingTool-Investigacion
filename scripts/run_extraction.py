"""Dev wrapper: python scripts/run_extraction.py ai_accounting 500"""
import sys
from wscrap.cli import extract

if __name__ == "__main__":
    topic = sys.argv[1] if len(sys.argv) > 1 else "ai_accounting"
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 500
    extract(topic=topic, limit=limit, verbose=True)
