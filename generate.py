#!/usr/bin/env python3
"""Generate a language-filtered IPTV playlist from iptv-org public data.

The generator does not test stream availability: unverified/offline URLs remain
in the playlist. It removes only exact duplicate URLs within the same group.
"""
from __future__ import annotations

import json
import re
import urllib.request
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse

API = "https://iptv-org.github.io/api"
OUTPUT = Path("iptv.m3u")

LANGUAGES = {
    "ukr": "Українська",
    "rus": "Російська",
    "pol": "Польська",
}

# The required final group order.
GROUPS = [
    "General", "News", "Sports", "Movies", "Series", "Documentary",
    "Science", "Nature", "History", "Kids", "Music", "Entertainment",
    "Premium", "Other",
]

CATEGORY_MAP = {
    "general": "General",
    "news": "News",
    "sports": "Sports",
    "movies": "Movies",
    "movie": "Movies",
    "series": "Series",
    "tv shows": "Series",
    "documentary": "Documentary",
    "science": "Science",
    "nature": "Nature",
    "animals": "Nature",
    "history": "History",
    "kids": "Kids",
    "children": "Kids",
    "music": "Music",
    "entertainment": "Entertainment",
    "animation": "Entertainment",
    "anime": "Entertainment",
    "comedy": "Entertainment",
    "family": "Entertainment",
    "lifestyle": "Entertainment",
    "culture": "Entertainment",
    "education": "Entertainment",
    "travel": "Entertainment",
    "auto": "Entertainment",
    "business": "Entertainment",
    "shop": "Entertainment",
    "religious": "Entertainment",
    "classic": "Entertainment",
    "legislative": "Entertainment",
    " xxx ": "Other",
}

# Conservative Premium classification: both a known free/FAST network name
# and an official-domain match are required. Extend only after checking rights.
PREMIUM_NETWORKS = (
    "pluto tv", "rakuten tv", "samsung tv plus", "plex", "xumo",
    "red bull tv", "tubi", "roku channel", "lg channels",
)
OFFICIAL_PREMIUM_HOSTS = (
    "pluto.tv", "rakuten.tv", "samsungtvplus.com", "plex.tv",
    "xumo.com", "redbull.com", "tubitv.com", "therokuchannel.roku.com",
    "lgchannels.com",
)

def fetch(name: str):
    request = urllib.request.Request(
        f"{API}/{name}.json",
        headers={"User-Agent": "kulvol-my-iptv-generator/2.0"},
    )
    with urllib.request.urlopen(request, timeout=90) as response:
        return json.load(response)

def clean(value) -> str:
    return str(value or "").replace('"', "'").replace("\r", " ").replace("\n", " ").strip()

def normalized_categories(channel: dict) -> list[str]:
    raw = channel.get("categories") or []
    mapped = []
    for value in raw:
        key = clean(value).lower().replace("_", " ")
        group = CATEGORY_MAP.get(key)
        if group and group not in mapped:
            mapped.append(group)
    return mapped

def is_premium(channel: dict, stream: dict) -> bool:
    name = " ".join((
        clean(channel.get("name")),
        clean(channel.get("id")),
        clean(stream.get("title")),
    )).lower()
    if not any(brand in name for brand in PREMIUM_NETWORKS):
        return False
    host = (urlparse(clean(stream.get("url"))).hostname or "").lower()
    return any(host == domain or host.endswith("." + domain)
               for domain in OFFICIAL_PREMIUM_HOSTS)

def stream_languages(stream: dict, channel: dict, feeds_by_id: dict) -> list[str]:
    feed_id = stream.get("feed")
    feed = feeds_by_id.get(feed_id) if feed_id else None
    codes = (feed or {}).get("languages") or channel.get("languages") or []
    result = []
    for code in codes:
        if code in LANGUAGES and LANGUAGES[code] not in result:
            result.append(LANGUAGES[code])
    return result

def main():
    channels = {item["id"]: item for item in fetch("channels") if item.get("id")}
    feeds_by_id = {item["id"]: item for item in fetch("feeds") if item.get("id")}

    logos = {}
    for item in fetch("logos"):
        if item.get("in_use") and item.get("url") and item.get("channel"):
            key = (item["channel"], item.get("feed"))
            if key not in logos or item.get("feed") is not None:
                logos[key] = item["url"]

    entries = []
    seen = set()
    streams = fetch("streams")

    for stream in streams:
        channel_id = stream.get("channel")
        url = clean(stream.get("url"))
        channel = channels.get(channel_id)
        if not channel or not url or channel.get("is_nsfw"):
            continue

        languages = stream_languages(stream, channel, feeds_by_id)
        if not languages:
            continue

        categories = normalized_categories(channel)
        if is_premium(channel, stream):
            groups = ["Premium"]
        elif categories:
            # A channel is assigned to its most specific available mapped group.
            groups = [categories[0]]
        else:
            groups = ["Other"]

        # Do not probe URLs: offline/unverified streams are intentionally retained.
        for group in groups:
            for language in languages:
                duplicate_key = (url, group, language)
                if duplicate_key in seen:
                    continue
                seen.add(duplicate_key)

                channel_name = clean(channel.get("name") or channel_id)
                title = clean(stream.get("title") or channel_name)
                quality = clean(stream.get("quality"))
                display_title = f"{title} ({quality})" if quality else title
                logo = logos.get((channel_id, stream.get("feed"))) or logos.get((channel_id, None)) or ""

                attrs = [f'tvg-id="{clean(channel_id)}"']
                if logo:
                    attrs.append(f'tvg-logo="{clean(logo)}"')
                attrs.append(f'group-title="{group}"')
                lines = [f'#EXTINF:-1 {" ".join(attrs)},{display_title}']
                if stream.get("referrer"):
                    lines.append(f'#EXTVLCOPT:http-referrer={clean(stream["referrer"])}')
                if stream.get("user_agent"):
                    lines.append(f'#EXTVLCOPT:http-user-agent={clean(stream["user_agent"])}')
                lines.append(url)
                entries.append((GROUPS.index(group), language, channel_name.lower(), url, lines))

    entries.sort(key=lambda row: (row[0], row[1], row[2], row[3]))
    output_lines = ["#EXTM3U"]
    for _, _, _, _, lines in entries:
        output_lines.extend(lines)

    OUTPUT.write_text("\n".join(output_lines) + "\n", encoding="utf-8")
    print(f"Created {OUTPUT}: {len(entries)} entries.")
    print("Groups: " + ", ".join(GROUPS))

if __name__ == "__main__":
    main()
