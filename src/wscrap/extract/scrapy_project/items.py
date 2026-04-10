"""Scrapy Items (kept thin — we pass dicts most of the way)."""
import scrapy


class PageItem(scrapy.Item):
    url = scrapy.Field()
    source = scrapy.Field()
    topic = scrapy.Field()
    html = scrapy.Field()
    status_code = scrapy.Field()
