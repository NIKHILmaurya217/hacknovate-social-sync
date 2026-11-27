import json
import os
import urllib.parse
import feedparser
import instaloader
import requests

WEBHOOK_URL = os.environ["WEBHOOK_URL"]
STATE_FILE = "posted_urls.json"

INSTAGRAM_USERNAME = "hacknovate.abesit"
LINKEDIN_COMPANY_SLUG = "hacknovate"
X_USERNAME = "hacknovate"

# Working public Nitter RSS mirrors for X (fallback order)
NITTER_MIRRORS = [
    "https://nitter.privacydev.net",
    "https://nitter.poast.org",
    "https://nitter.cz",
]


def load_posted():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def save_posted(urls):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(urls[-200:], f, indent=2)


def send_to_discord(platform, link, caption=""):
    clean_caption = caption.strip()
    caption_line = f"> {clean_caption[:220]}\n\n" if clean_caption else ""

    payload = {
        "username": "H.E.R.B.I.E.",
        "avatar_url": "https://cdn.discordapp.com/emojis/1573387822755356753.png?size=128",
        "content": (
            f"<:greenfire:1573389284101202003> **NEW DROP ON {platform.upper()} — HACKNOVATE 8.0**\n\n"
            f"{caption_line}"
            f"🔗 **Watch & Engage:** {link}"
        ),
    }
    resp = requests.post(WEBHOOK_URL, json=payload, timeout=15)
    return resp.status_code in (200, 204)


def fetch_instagram_posts(username, limit=5):
    items = []
    try:
        L = instaloader.Instaloader(
            download_pictures=False,
            download_videos=False,
            download_video_thumbnails=False,
            save_metadata=False,
            quiet=True,
        )
        profile = instaloader.Profile.from_username(L.context, username)
        for post in profile.get_posts():
            items.append({
                "link": f"https://www.instagram.com/p/{post.shortcode}/",
                "title": post.caption or "",
            })
            if len(items) >= limit:
                break
    except Exception as e:
        print(f"[Instagram Error] {e}")
    return items


def fetch_linkedin_posts(company_slug, limit=5):
    query = urllib.parse.quote(f"site:linkedin.com/posts/{company_slug}")
    rss_url = f"https://news.google.com/rss/search?q={query}&hl=en-IN&gl=IN&ceid=IN:en"
    feed = feedparser.parse(rss_url)
    items = []
    for entry in feed.entries[:limit]:
        raw_link = entry.get("link", "").strip()
        title = entry.get("title", "").replace(" - LinkedIn", "").strip()
        if raw_link:
            items.append({"link": raw_link, "title": title})
    return items


def fetch_x_posts(username, limit=5):
    items = []
    # Try public Nitter RSS mirrors first (converts link back to x.com so Discord embeds video/post cleanly)
    for mirror in NITTER_MIRRORS:
        try:
            feed = feedparser.parse(f"{mirror}/{username}/rss")
            if feed.entries:
                for entry in feed.entries[:limit]:
                    raw_link = entry.get("link", "").strip()
                    # Convert nitter URL -> x.com URL for clean Discord preview
                    clean_link = raw_link.replace(mirror, "https://x.com").split("#")[0]
                    title = entry.get("title", "").strip()
                    if clean_link:
                        items.append({"link": clean_link, "title": title})
                if items:
                    return items
        except Exception as e:
            print(f"[X Mirror Error - {mirror}] {e}")

    # Fallback: Google index for x.com/hacknovate/status
    query = urllib.parse.quote(f"site:x.com/{username}/status")
    rss_url = f"https://news.google.com/rss/search?q={query}&hl=en-IN&gl=IN&ceid=IN:en"
    feed = feedparser.parse(rss_url)
    for entry in feed.entries[:limit]:
        raw_link = entry.get("link", "").strip()
        title = entry.get("title", "").strip()
        if raw_link:
            items.append({"link": raw_link, "title": title})
    return items


def main():
    posted = load_posted()
    posted_set = set(posted)
    updated = False

    sources = [
        ("Instagram", fetch_instagram_posts(INSTAGRAM_USERNAME, limit=5)),
        ("LinkedIn", fetch_linkedin_posts(LINKEDIN_COMPANY_SLUG, limit=5)),
        ("X (Twitter)", fetch_x_posts(X_USERNAME, limit=5)),
    ]

    for platform, items in sources:
        for item in reversed(items):
            link = item["link"]
            if link and link not in posted_set:
                if send_to_discord(platform, link, item["title"]):
                    posted.append(link)
                    posted_set.add(link)
                    updated = True

    if updated:
        save_posted(posted)


if __name__ == "__main__":
    main()
