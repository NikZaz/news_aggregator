"""Import titles and feed-provided summaries without fetching arbitrary article URLs."""

from datetime import timezone as tz
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

import requests
from bs4 import BeautifulSoup
from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException
from django.utils import timezone

from .models import News, Topic

SOURCES = {
    "ria": ("РИА Новости", "https://ria.ru/export/rss2/archive/index.xml", {"ria.ru"}),
    "lenta": ("Lenta.ru", "https://lenta.ru/rss/news", {"lenta.ru"}),
    "bbc": (
        "BBC News",
        "https://feeds.bbci.co.uk/russian/rss.xml",
        {"www.bbc.com", "www.bbc.co.uk"},
    ),
}
CATEGORIES = {label.lower(): key for key, label in Topic.choices}
CATEGORIES.update(
    {"мир": Topic.WORLD, "наука и техника": Topic.SCIENCE, "интернет и сми": Topic.TECHNOLOGY}
)
MAX_BYTES = 4 * 1024 * 1024


class FeedError(Exception):
    pass


def valid_url(value, hosts=None):
    try:
        parsed = urlsplit(value)
        if (
            len(value) <= 1024
            and parsed.scheme == "https"
            and parsed.hostname
            and not parsed.username
            and (not hosts or parsed.hostname in hosts)
        ):
            return value
    except ValueError:
        pass
    return ""


def article_date(value):
    if value:
        try:
            parsed = parsedate_to_datetime(value)
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=tz.utc)
        except (ValueError, TypeError, OverflowError):
            pass
    return timezone.now()


def parse_items(content, source, limit):
    label, _, allowed = SOURCES[source]
    root = ElementTree.fromstring(content)
    if root.find("channel") is None:
        raise FeedError(f"{source}: ожидалась лента RSS")
    items = []
    for row in root.findall("./channel/item"):
        title = (row.findtext("title") or "").strip()
        link = valid_url((row.findtext("link") or "").strip(), allowed)
        if not title or not link:
            continue
        summary = (row.findtext("description") or "").strip()
        if "<" in summary:
            summary = BeautifulSoup(summary, "html.parser").get_text(" ", strip=True)
        image = row.find("enclosure")
        if image is None:
            image = row.find("{http://search.yahoo.com/mrss/}thumbnail")
        cover = valid_url(image.get("url", "")) if image is not None else ""
        category = (row.findtext("category") or "").strip().lower()
        items.append(
            {
                "title": title[:255],
                "source": label,
                "url": link,
                "image_url": cover,
                "full_text": summary[:4000],
                "published_date": article_date(row.findtext("pubDate")),
                "topic": CATEGORIES.get(
                    category, Topic.WORLD if source == "bbc" else Topic.SOCIETY
                ),
            }
        )
        if len(items) >= limit:
            break
    return items


def import_source(source, limit=20):
    try:
        with requests.get(SOURCES[source][1], timeout=(4, 12), stream=True) as response:
            response.raise_for_status()
            content = bytearray()
            for chunk in response.iter_content(chunk_size=65536):
                content.extend(chunk)
                if len(content) > MAX_BYTES:
                    raise FeedError(f"{source}: превышен размер ленты")
        items = parse_items(bytes(content), source, limit)
    except (requests.RequestException, ElementTree.ParseError, DefusedXmlException) as exc:
        raise FeedError(f"{source}: не удалось прочитать ленту") from exc
    old = set(News.objects.filter(url__in=[i["url"] for i in items]).values_list("url", flat=True))
    created = 0
    for item in reversed(items):
        if item["url"] not in old:
            _, added = News.objects.get_or_create(import_key=item["url"], defaults=item)
            created += int(added)
    return created
