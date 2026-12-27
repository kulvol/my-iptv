#!/usr/bin/env python3
"""Build one IPTV-org playlist grouped by category and broadcast-feed language."""
import json
import urllib.request
from collections import defaultdict
from pathlib import Path

API = "https://iptv-org.github.io/api"
LANGUAGES = {"ukr": "Українська", "rus": "Російська", "pol": "Польська"}
OUTPUT = Path("iptv.m3u")

def fetch(name):
    req = urllib.request.Request(f"{API}/{name}.json", headers={"User-Agent": "iptv-org-custom-playlist/1.0"})
    with urllib.request.urlopen(req, timeout=60) as response:
        return json.load(response)

def clean(value):
    return str(value or "").replace('"', "'").replace("\r", " ").replace("\n", " ").strip()

def main():
    channels = {x["id"]: x for x in fetch("channels")}
    feeds = defaultdict(list)
    for feed in fetch("feeds"):
        channel_id = feed.get("channel")
        if channel_id:
            feeds[channel_id].append(feed)

    logos = {}
    for logo in fetch("logos"):
        if logo.get("in_use") and logo.get("url"):
            key = (logo.get("channel"), logo.get("feed"))
            # Prefer a feed-specific logo, otherwise keep a channel logo.
            if key[0] and (key not in logos or key[1] is not None):
                logos[key] = logo["url"]

    streams = fetch("streams")
    lines = ["#EXTM3U"]
    seen = set()
    count = 0

    for stream in streams:
        channel_id = stream.get("channel")
        url = stream.get("url")
        channel = channels.get(channel_id)
        if not channel or not url or channel.get("is_nsfw"):
            continue

        stream_feed = stream.get("feed")
        matching_feeds = [f for f in feeds.get(channel_id, []) if stream_feed and f.get("id") == stream_feed]
        # Do not guess a language from the channel's country or name.
        if not matching_feeds:
            continue

        language_names = []
        for feed in matching_feeds:
            for code in feed.get("languages", []):
                if code in LANGUAGES and LANGUAGES[code] not in language_names:
                    language_names.append(LANGUAGES[code])
        if not language_names:
            continue

        categories = channel.get("categories") or ["uncategorized"]
        channel_name = clean(channel.get("name") or channel_id)
        title = clean(stream.get("title") or channel_name)
        quality = clean(stream.get("quality"))
        display_title = f"{title} ({quality})" if quality else title
        logo = logos.get((channel_id, stream_feed)) or logos.get((channel_id, None)) or ""

        for category in categories:
            category_name = clean(category).replace("_", " ").title()
            for language in language_names:
                key = (url, category_name, language)
                if key in seen:
                    continue
                seen.add(key)
                group = clean(f"{category_name} | {language}")
                attrs = [f'tvg-id="{clean(channel_id)}"']
                if logo:
                    attrs.append(f'tvg-logo="{clean(logo)}"')
                attrs.append(f'group-title="{group}"')
                lines.append(f'#EXTINF:-1 {" ".join(attrs)},{display_title}')
                if stream.get("referrer"):
                    lines.append(f'#EXTVLCOPT:http-referrer={clean(stream["referrer"])}')
                if stream.get("user_agent"):
                    lines.append(f'#EXTVLCOPT:http-user-agent={clean(stream["user_agent"])}')
                lines.append(url)
                count += 1

    OUTPUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Created {OUTPUT} with {count} entries.")

if __name__ == "__main__":
    main()
