"""
Пакет парсеров новостей.
"""
from app.parsers.rss_parser import parse_rss_feed
from app.parsers.html_parser import parse_html_site

__all__ = ["parse_rss_feed", "parse_html_site"]