"""Phase 2: save each day's news to data/YYYY-MM-DD.json. Run once a day."""
import json
import urllib.request
import xml.etree.ElementTree as ET
from datetime import timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

IST = timezone(timedelta(hours=5, minutes=30))
BASE = "https://www.thehindu.com/{}/feeder/default.rss"
FEEDS = {
    "sports": [BASE.format("sport")],
    "entertainment": [BASE.format("entertainment")],
    "current_affairs": [BASE.format("news/national"), BASE.format("business"),
                        BASE.format("sci-tech/technology")],
}
PER_FEED = 20       # articles taken from each feed per day
MIN_CHARS = 600     # shorter text usually means a paywall or a video page

def download(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()

def parse_feed(xml):
    """Return the title, link and Indian date of every item in an RSS feed."""
    items = []
    for item in ET.fromstring(xml).iter("item"):
        title = (item.findtext("title") or "").strip()
        url = (item.findtext("link") or "").strip()
        published = item.findtext("pubDate")
        if title and url and published:
            day = parsedate_to_datetime(published.strip()).astimezone(IST).date()
            items.append({"title": title, "url": url, "published_date": day.isoformat()})
    return items

def article_text(url):
    import trafilatura  # pulls the article out of the page, without menus and ads
    return trafilatura.extract(download(url).decode("utf-8", "replace")) or ""

def load(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []

def main(folder="data"):
    Path(folder).mkdir(exist_ok=True)
    days, seen = {}, set()
    for topic, feeds in FEEDS.items():
        for feed in feeds:
            try:
                items = parse_feed(download(feed))
            except Exception as error:
                print(f"FEED FAILED {feed}: {error}")
                continue
            print(f"{len(items):3} items in {feed}")
            taken = {}
            for item in items:
                day = item["published_date"]
                if day not in days:
                    days[day] = load(Path(folder, f"{day}.json"))
                    seen.update(a["url"] for a in days[day])
                if item["url"] in seen or taken.get(day, 0) >= PER_FEED:
                    continue
                try:
                    text = article_text(item["url"])
                except Exception as error:
                    print(f"  skipped {item['url']}: {error}")
                    continue
                if len(text) >= MIN_CHARS:
                    days[day].append({**item, "topic": topic, "text": text})
                    seen.add(item["url"])
                    taken[day] = taken.get(day, 0) + 1

    print()
    for day, articles in sorted(days.items()):
        if not articles:
            continue
        Path(folder, f"{day}.json").write_text(
            json.dumps(articles, ensure_ascii=False, indent=1), encoding="utf-8")
        count = {t: sum(a["topic"] == t for a in articles) for t in FEEDS}
        print(day, count)

if __name__ == "__main__":
    main()