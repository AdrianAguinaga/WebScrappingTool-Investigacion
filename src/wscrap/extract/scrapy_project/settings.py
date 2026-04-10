"""Scrapy settings — built dynamically from wscrap.config.get_settings()."""
from wscrap.config import get_settings

_s = get_settings()

BOT_NAME = "wscrap"
SPIDER_MODULES = ["wscrap.extract.scrapy_project.spiders"]
NEWSPIDER_MODULE = "wscrap.extract.scrapy_project.spiders"

USER_AGENT = _s.user_agent
ROBOTSTXT_OBEY = _s.robotstxt_obey

CONCURRENT_REQUESTS = _s.concurrent_requests
CONCURRENT_REQUESTS_PER_DOMAIN = _s.concurrent_per_domain
DOWNLOAD_DELAY = _s.download_delay
DOWNLOAD_TIMEOUT = _s.request_timeout

AUTOTHROTTLE_ENABLED = True
AUTOTHROTTLE_START_DELAY = 1.0
AUTOTHROTTLE_MAX_DELAY = 10.0
AUTOTHROTTLE_TARGET_CONCURRENCY = 2.0

RETRY_ENABLED = True
RETRY_TIMES = 2

HTTPERROR_ALLOWED_CODES = []
REDIRECT_ENABLED = True

ITEM_PIPELINES = {
    "wscrap.extract.scrapy_project.pipelines.ExtractionPipeline": 100,
}

LOG_LEVEL = "INFO"
TELNETCONSOLE_ENABLED = False
REQUEST_FINGERPRINTER_IMPLEMENTATION = "2.7"
TWISTED_REACTOR = "twisted.internet.asyncioreactor.AsyncioSelectorReactor"
FEED_EXPORT_ENCODING = "utf-8"
