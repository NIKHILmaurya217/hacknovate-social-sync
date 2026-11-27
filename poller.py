import json
import os
import re
import urllib.parse
import feedparser
import requests

WEBHOOK_URL = os.environ["WEBHOOK_URL"]
STATE_FILE = "posted_urls.json"

INSTAGRAM_USERNAME = "hacknovate.abesit"
X_USERNAME = "hacknovate"
LINKEDIN_SLUG = "hacknovate"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
}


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
    print(f"[Discord {platform}] status={resp.status_code}")
    return resp.status_code in (200, 204)


def fetch_instagram_posts(username, limit=5):
    items = []
    # Uses edge reader proxy to bypass Azure 429 block on instagram.com
    mirrors = [
        f"https://r.jina.ai/https://www.instagram.com/{username}/",
        f"https://r.jina.ai/https://imginn.com/{username}/",
    ]
    for url in mirrors:
        try:
            resp = requests.get(url, headers=HEADERS, timeout=20)
            print(f"[Instagram Mirror] {url.split('/')[2]} status={resp.status_code}")
            if resp.status_code == 200:
                codes = list(dict.fromkeys(re.findall(r'/(?:p|reel)/([A-Za-z0-9_-]{8,15})/', resp.text)))
                for code in codes[:limit]:
                    items.append({
                        "link": f"https://www.instagram.com/p/{code}/",
                        "title": "",
                    })
                if items:
                    break
        except Exception as e:
            print(f"[Instagram Error] {e}")

    print(f"[Instagram] fetched={len(items)}")
    return items


def fetch_x_posts(username, limit=5):
    items = []
    # Try public Nitter RSS instances first, then edge mirror fallback
    rss_mirrors = [
        f"https://xcancel.com/{username}/rss",
        f"https://nitter.poast.org/{username}/rss",
    ]
    for rss_url in rss_mirrors:
        try:
            resp = requests.get(rss_url, headers=HEADERS, timeout=15)
            print(f"[X RSS] {rss_url.split('/')[2]} status={resp.status_code}")
            if resp.status_code == 200 and "<item>" in resp.text:
                feed = feedparser.parse(resp.text)
                for entry in feed.entries[:limit]:
                    raw_link = entry.get("link", "")
                    match = re.search(r'/status/(\d+)', raw_link)
                    if match:
                        items.append({
                            "link": f"https://x.com/{username}/status/{match.group(1)}",
                            "title": entry.get("title", ""),
                        })
                if items:
                    break
        except Exception as e:
            print(f"[X RSS Error] {e}")

    if not items:
        try:
            resp = requests.get(f"https://r.jina.ai/https://x.com/{username}", headers=HEADERS, timeout=20)
            print(f"[X Mirror] status={resp.status_code}")
            if resp.status_code == 200:
                ids = list(dict.fromkeys(re.findall(rf'/{username}/status/(\d+)', resp.text, re.IGNORECASE)))
                for tid in ids[:limit]:
                    items.append({
                        "link": f"https://x.com/{username}/status/{tid}",
                        "title": "",
                    })
        except Exception as e:
            print(f"[X Mirror Error] {e}")

    print(f"[X] fetched={len(items)}")
    return items


def fetch_linkedin_posts(slug, limit=5):
    items = []
    # Query DuckDuckGo HTML index to avoid LinkedIn 999 datacenter block
    try:
        query = urllib.parse.quote(f"site:linkedin.com/posts/{slug}")
        ddg_url = f"https://html.duckduckgo.com/html/?q={query}"
        resp = requests.get(ddg_url, headers=HEADERS, timeout=15)
        print(f"[LinkedIn DDG] status={resp.status_code}")
        if resp.status_code == 200:
            raw_links = re.findall(r'uddg=([^&"]+)', resp.text)
            seen = set()
            for encoded_link in raw_links:
                decoded = urllib.parse.unquote(encoded_link).split("?")[0]
                if f"linkedin.com/posts/{slug}" in decoded.lower() and decoded not in seen:
                    seen.add(decoded)
                    items.append({
                        "link": decoded,
                        "title": "New update on Hacknovate LinkedIn",
                    })
                    if len(items) >= limit:
                        break
    except Exception as e:
        print(f"[LinkedIn Error] {e}")

    print(f"[LinkedIn] fetched={len(items)}")
    return items


def main():
    posted = load_posted()
    posted_set = set(posted)
    updated = False

    sources = [
        ("Instagram", fetch_instagram_posts(INSTAGRAM_USERNAME, limit=5)),
        ("LinkedIn", fetch_linkedin_posts(LINKEDIN_SLUG, limit=5)),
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
