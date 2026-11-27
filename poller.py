import json
import os
import feedparser
import requests

WEBHOOK_URL = os.environ["WEBHOOK_URL"]
STATE_FILE = "posted_urls.json"

# Add as many public RSS feeds as you want here (zero limit)
FEEDS = {
    "Instagram": "YOUR_INSTAGRAM_RSS_URL",
    "X (Twitter)": "YOUR_TWITTER_RSS_URL",
    "LinkedIn": "YOUR_LINKEDIN_RSS_URL",
}

def load_posted():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def save_posted(urls):
    # Keep last 200 URLs so the file stays tiny
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(urls[-200:], f, indent=2)

def main():
    posted = load_posted()
    posted_set = set(posted)
    updated = False

    for platform, feed_url in FEEDS.items():
        if not feed_url or feed_url.startswith("YOUR_"):
            continue

        feed = feedparser.parse(feed_url)
        # Process oldest-to-newest from the latest 5 items
        for entry in reversed(feed.entries[:5]):
            link = entry.get("link", "").strip()
            if not link or link in posted_set:
                continue

            title = entry.get("title", "").strip()
            caption_line = f"> {title[:220]}\n\n" if title else ""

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
            if resp.status_code in (200, 204):
                posted.append(link)
                posted_set.add(link)
                updated = True

    if updated:
        save_posted(posted)

if __name__ == "__main__":
    main()
