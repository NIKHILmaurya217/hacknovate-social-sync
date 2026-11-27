import json
import os
import urllib.parse
import feedparser
import instaloader
import requests

WEBHOOK_URL = os.environ["WEBHOOK_URL"]
IG_SESSION_ID = os.environ.get("IG_SESSION_ID", "").strip()
STATE_FILE = "posted_urls.json"

INSTAGRAM_USERNAME = "hacknovate.abesit"


def load_posted():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def save_posted(urls):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(urls[-200:], f, indent=2)


def resolve_url(url):
    """Converts news.google.com redirect links into actual LinkedIn/X URLs."""
    if "news.google.com" not in url:
        return url
    try:
        resp = requests.get(url, allow_redirects=True, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
        return resp.url.split("?")[0]
    except Exception:
        return url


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
    print(f"[Discord {platform}] status={resp.status_code}")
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
        if IG_SESSION_ID:
            L.context._session.cookies.set("sessionid", IG_SESSION_ID, domain=".instagram.com")
            logged_user = L.test_login()
            if logged_user:
                L.context.username = logged_user
                print(f"[Instagram] Authenticated as {logged_user}")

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
    print(f"[Instagram] fetched={len(items)}")
    return items


def fetch_google_rss(platform_label, search_query, limit=5):
    encoded = urllib.parse.quote(search_query)
    rss_url = f"https://news.google.com/rss/search?q={encoded}&hl=en-IN&gl=IN&ceid=IN:en"
    feed = feedparser.parse(rss_url)
    items = []
    for entry in feed.entries[:limit]:
        raw_link = entry.get("link", "").strip()
        title = entry.get("title", "").replace(" - LinkedIn", "").replace(" - LinkedIn India", "").strip()
        if raw_link:
            clean_link = resolve_url(raw_link)
            items.append({"link": clean_link, "title": title})
    print(f"[{platform_label}] fetched={len(items)}")
    return items


def main():
    posted = load_posted()
    posted_set = set(posted)
    updated = False

    sources = [
        ("Instagram", fetch_instagram_posts(INSTAGRAM_USERNAME, limit=5)),
        ("LinkedIn", fetch_google_rss("LinkedIn", 'site:linkedin.com/posts/hacknovate', limit=5)),
        ("X (Twitter)", fetch_google_rss("X", 'site:x.com/hacknovate/status', limit=5)),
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
