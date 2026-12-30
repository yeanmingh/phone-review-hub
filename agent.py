import json
import re
from datetime import datetime, timezone
from pathlib import Path
import feedparser

# 1. Starter 10 smartphone models (add aliases to catch short names)
TRACKED_MODELS = {
    "iPhone 18 Pro Max": ["iphone 18 pro max"],
    "iPhone 18 Pro": ["iphone 18 pro"],
    "Samsung Galaxy S26 Ultra": ["galaxy s26 ultra", "s26 ultra"],
    "Oppo Find X10 Pro Max": ["find x10 pro max", "oppo find x10 pro max"],
    "Oppo Find X9 Ultra": ["find x9 ultra", "oppo find x9 ultra"],
    "Vivo X500 Pro Max": ["x500 pro max", "vivo x500 pro max"],
    "Vivo X300 Ultra": ["x300 ultra", "vivo x300 ultra"],
    "Xiaomi 17 Ultra": ["xiaomi 17 ultra"],
    "Xiaomi 17T": ["xiaomi 17t"],
    "Honor Magic V6": ["honor magic v6", "magic v6"],
}

# 2. Free RSS sources (no API keys required)
RSS_FEEDS = [
    # Written tech review sites
    # Written tech review sites
    {"name": "GSMArena", "type": "article", "url": "https://www.gsmarena.com/rss-news-reviews.php3"},
    {"name": "Android Authority", "type": "article", "url": "https://www.androidauthority.com/feed/"},
    {"name": "TechRadar", "type": "article", "url": "https://www.techradar.com/rss"},
    {"name": "9to5Google", "type": "article", "url": "https://9to5google.com/feed/"},
    {"name": "9to5Mac", "type": "article", "url": "https://9to5mac.com/feed/"},

    # YouTube tech review channels
    {"name": "MKBHD", "type": "youtube", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCBJycsmduvYEL83R_U4JriQ"},
    {"name": "GSMArena Official", "type": "youtube", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCbLq9tsbo8peV22VxbDAfXA"},
    {"name": "Mrwhosetheboss", "type": "youtube", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCMiJRAwDNSNzuYeN2uWa0pA"},
    {"name": "Dave2D", "type": "youtube", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCVYamHliCI9rw1tHR1xbkfw"},
    {"name": "Linus Tech Tips", "type": "youtube", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCXuqSBlHAE6Xw-yeJA0Tunw"},
    {"name": "The Verge", "type": "youtube", "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCddiUEpeqJcYeBxX1IVBKvQ"},
]

# 3. Noise filters (drop giveaways, leaks, accessories, etc.)
NEGATIVE_KEYWORDS = [
    "giveaway", "case", "screen protector", "wallpaper", "concept",
    "rumor", "rumour", "leak", "deal", "discount", "repair", "teardown",
    "unboxing only", "shorts",
]

# 4. Aspect tagging keywords
ASPECT_KEYWORDS = {
    "camera": ["camera", "photo", "video test", "zoom", "portrait", "low light", "lens"],
    "battery": ["battery", "charging", "endurance", "mah", "screen on time"],
    "gaming": ["gaming", "game test", "fps", "thermal", "throttling", "genshin"],
    "performance": ["performance", "benchmark", "chipset", "snapdragon", "speed test", "ram"],
    "daily": ["daily", "long term", "after a month", "one week", "living with", "verdict"],
}

DATA_FILE = Path("data/reviews.json")


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").lower()).strip()


def match_model(text: str) -> str | None:
    """Match longest alias first so 'iPhone 18 Pro Max' beats 'iPhone 18 Pro'."""
    candidates = []
    for canonical, aliases in TRACKED_MODELS.items():
        for alias in aliases:
            if alias in text:
                candidates.append((len(alias), canonical))
    if not candidates:
        return None
    candidates.sort(reverse=True)
    return candidates[0][1]


def classify_type(text: str) -> str:
    if any(k in text for k in ["full review", "review:", "review -", "in-depth review", "worth it"]):
        return "full_review"
    if "review" in text:
        return "review"
    if "camera test" in text or "camera comparison" in text:
        return "camera_test"
    if "unboxing" in text:
        return "unboxing"
    if "vs" in text or "comparison" in text:
        return "comparison"
    return "reject"


def detect_aspects(text: str) -> list[str]:
    tags = [aspect for aspect, kws in ASPECT_KEYWORDS.items() if any(k in text for k in kws)]
    return tags or ["general"]


def load_existing() -> list[dict]:
    if DATA_FILE.exists():
        return json.loads(DATA_FILE.read_text(encoding="utf-8"))
    return []


def run():
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    existing = load_existing()
    seen_urls = {item["url"] for item in existing}
    new_items = []

    for source in RSS_FEEDS:
        feed = feedparser.parse(source["url"])
        for entry in feed.entries:
            url = entry.get("link", "").strip()
            title = entry.get("title", "").strip()
            summary = entry.get("summary", "") or entry.get("description", "")
            if not url or url in seen_urls:
                continue

            combined = normalize(f"{title} {summary}")
            model = match_model(combined)
            if not model:
                continue

            if any(bad in combined for bad in NEGATIVE_KEYWORDS):
                continue

            review_type = classify_type(combined)
            if review_type == "reject":
                continue

            published = entry.get("published", "") or datetime.now(timezone.utc).isoformat()
            thumbnail = ""
            if "media_thumbnail" in entry and entry.media_thumbnail:
                thumbnail = entry.media_thumbnail[0].get("url", "")

            record = {
                "model": model,
                "title": title,
                "url": url,
                "source_name": source["name"],
                "source_type": source["type"],
                "review_type": review_type,
                "aspects": detect_aspects(combined),
                "thumbnail": thumbnail,
                "published_at": published,
                "discovered_at": datetime.now(timezone.utc).isoformat(),
            }
            new_items.append(record)
            seen_urls.add(url)

    all_items = new_items + existing
    DATA_FILE.write_text(json.dumps(all_items, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Added {len(new_items)} new reviews. Total stored: {len(all_items)}.")


if __name__ == "__main__":
    run()
