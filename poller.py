import json
import os
import re
import urllib.parse
import requests

WEBHOOK_URL = os.environ["WEBHOOK_URL"]
RAW_IG_SESSION = os.environ.get("IG_SESSION_ID", "").strip()
IG_SESSION_ID = urllib.parse.unquote(RAW_IG_SESSION)
STATE_FILE = "posted_urls.json"

INSTAGRAM_USERNAME = "hacknovate.abesit"
X_USERNAME = "hacknovate"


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
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "x-ig-app-id": "936619743392459",
        "Accept": "*/*",
        "Referer": f"https://www.instagram.com/{username}/",
    }
    cookies = {"sessionid": IG_SESSION_ID} if IG_SESSION_ID else {}

    try:
        url = f"https://www.instagram.com/api/v1/users/web_profile_info/?username={username}"
        resp = requests.get(url, headers=headers, cookies=cookies, timeout=15)
        print(f"[Instagram HTTP] status={resp.status_code}")
        if resp.status_code == 200:
            data = resp.json()
            edges = (
                data.get("data", {})
                .get("user", {})
                .get("edge_owner_to_timeline_media", {})
                .get("edges", [])
            )
            for edge in edges[:limit]:
                node = edge.get("node", {})
                shortcode = node.get("shortcode")
                caption_edges = node.get("edge_media_to_caption", {}).get("edges", [])
                caption = caption_edges[0]["node"]["text"] if caption_edges else ""
                if shortcode:
                    items.append({
                        "link": f"https://www.instagram.com/p/{shortcode}/",
                        "title": caption,
                    })
        else:
            print(f"[Instagram Body Snippet] {resp.text[:150]}")
    except Exception as e:
        print(f"[Instagram Error] {e}")

    print(f"[Instagram] fetched={len(items)}")
    return items


def fetch_x_posts(username, limit=5):
    items = []
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    }
    try:
        url = f"https://syndication.twitter.com/srv/timeline-profile/screen-name/{username}"
        resp = requests.get(url, headers=headers, timeout=15)
        print(f"[X HTTP] status={resp.status_code}")
        if resp.status_code == 200:
            match = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', resp.text)
            if match:
                data = json.loads(match.group(1))
                entries = data.get("props", {}).get("pageProps", {}).get("timeline", {}).get("entries", [])
                for entry in entries:
                    if entry.get("type") == "tweet":
                        tweet = entry.get("content", {}).get("tweet", {})
                        tweet_id = tweet.get("id_str")
                        text = tweet.get("full_text") or tweet.get("text") or ""
                        if tweet_id:
                            items.append({
                                "link": f"https://x.com/{username}/status/{tweet_id}",
                                "title": text,
                            })
                        if len(items) >= limit:
                            break
    except Exception as e:
        print(f"[X Error] {e}")

    print(f"[X] fetched={len(items)}")
    return items


def fetch_linkedin_posts(limit=5):
    items = []
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    }
    try:
        resp = requests.get("https://www.linkedin.com/company/hacknovate/posts/", headers=headers, timeout=15)
        print(f"[LinkedIn HTTP] status={resp.status_code}")
        urns = list(dict.fromkeys(re.findall(r'urn:li:(?:activity|ugcPost):(\d+)', resp.text)))
        for post_id in urns[:limit]:
            items.append({
                "link": f"https://www.linkedin.com/feed/update/urn:li:activity:{post_id}/",
                "title": "New update on Hacknovate LinkedIn",
            })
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
        ("LinkedIn", fetch_linkedin_posts(limit=5)),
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
