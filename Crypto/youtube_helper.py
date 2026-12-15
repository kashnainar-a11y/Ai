"""
YouTube Helper: Fetches channel info, RSS video feeds, and optional transcripts
without requiring any Google Cloud or YouTube Data API key.
"""

import re
import requests
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import List, Dict, Any, Optional

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

# Curated default list of popular crypto YouTube channels to get started immediately
DEFAULT_CHANNELS = [
    {
        "name": "Coin Bureau",
        "handle": "@CoinBureau",
        "channel_id": "UCqK_GSMbpiV8spgD3ZGloSw"
    },
    {
        "name": "Bankless",
        "handle": "@Bankless",
        "channel_id": "UCAl9Ld79qaZxp9JzEOWD3aA"
    },
    {
        "name": "Altcoin Daily",
        "handle": "@AltcoinDaily",
        "channel_id": "UCbLhGKVY-bJPcawebgtNfbw"
    },
    {
        "name": "Whiteboard Crypto",
        "handle": "@WhiteboardCrypto",
        "channel_id": "UCsYYksPHiGqXHPoGG4Wbpxg"
    },
    {
        "name": "Benjamin Cowen",
        "handle": "@intothecryptoverse",
        "channel_id": "UCRvqjQPSeaWgkrsUmtmVunj"
    }
]


def resolve_channel_id(channel_input: str) -> Optional[Dict[str, str]]:
    """
    Takes a channel handle (@name), full URL, or raw channel ID (UC...),
    and resolves it to the channel ID and title without an API key.
    """
    channel_input = channel_input.strip()
    if not channel_input:
        return None

    # 1. Direct Channel ID
    if channel_input.startswith("UC") and len(channel_input) == 24:
        return {
            "channel_id": channel_input,
            "name": channel_input,
            "handle": ""
        }

    # 2. Channel ID inside URL
    match_id = re.search(r"youtube\.com/channel/(UC[\w-]{22})", channel_input)
    if match_id:
        cid = match_id.group(1)
        return {
            "channel_id": cid,
            "name": cid,
            "handle": ""
        }

    # 3. Handle or custom URL
    handle = channel_input
    if "youtube.com/" in handle:
        # Extract handle or path
        parts = handle.split("youtube.com/")[-1].split("/")
        handle = parts[0]
        if handle.startswith("@"):
            pass
        elif handle:
            handle = "@" + handle
    elif not handle.startswith("@") and not handle.startswith("http"):
        handle = "@" + handle

    # Scrape channel HTML for canonical channelId and title
    url = f"https://www.youtube.com/{handle}" if not handle.startswith("http") else handle
    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"}, timeout=8)
        if resp.status_code == 200:
            html = resp.text
            # Look for channelId
            cid_match = re.search(r'["\']channelId["\']:\s*["\'](UC[\w-]{22})["\']', html)
            if not cid_match:
                cid_match = re.search(r'<meta itemprop="channelId" content="(UC[\w-]{22})">', html)
            if not cid_match:
                cid_match = re.search(r'<link rel="canonical" href="https://www\.youtube\.com/channel/(UC[\w-]{22})">', html)

            if cid_match:
                cid = cid_match.group(1)
                # Try to extract channel title
                title_match = re.search(r'<title>(.*?) - YouTube</title>', html)
                title = title_match.group(1) if title_match else handle
                return {
                    "channel_id": cid,
                    "name": title,
                    "handle": handle
                }
    except Exception as e:
        print(f"Error resolving channel {channel_input}: {e}")

    return None


def fetch_channel_videos(channel_id: str, channel_name: Optional[str] = None, max_results: int = 15) -> List[Dict[str, Any]]:
    """
    Fetches latest videos from a YouTube channel's public Atom RSS feed.
    Zero API key required.
    """
    rss_url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
    videos = []

    try:
        resp = requests.get(rss_url, headers={"User-Agent": USER_AGENT}, timeout=8)
        if resp.status_code != 200:
            return []

        root = ET.fromstring(resp.content)
        ns = {
            "atom": "http://www.w3.org/2005/Atom",
            "yt": "http://www.youtube.com/xml/schemas/2015",
            "media": "http://search.yahoo.com/mrss/"
        }

        # Determine feed channel title if not provided
        resolved_title = channel_name
        if not resolved_title:
            title_elem = root.find("atom:title", ns)
            resolved_title = title_elem.text if title_elem is not None else channel_id

        entries = root.findall("atom:entry", ns)
        for entry in entries[:max_results]:
            video_id_elem = entry.find("yt:videoId", ns)
            if video_id_elem is None:
                id_elem = entry.find("atom:id", ns)
                vid = id_elem.text.split(":")[-1] if id_elem is not None else ""
            else:
                vid = video_id_elem.text

            title_elem = entry.find("atom:title", ns)
            title = title_elem.text if title_elem is not None else "Untitled"

            link_elem = entry.find("atom:link", ns)
            link = link_elem.attrib.get("href", f"https://www.youtube.com/watch?v={vid}") if link_elem is not None else f"https://www.youtube.com/watch?v={vid}"

            pub_elem = entry.find("atom:published", ns)
            pub_str = pub_elem.text if pub_elem is not None else ""
            pub_date = pub_str[:10] if pub_str else ""

            # Media group details
            desc = ""
            thumb_url = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
            media_group = entry.find("media:group", ns)
            if media_group is not None:
                desc_elem = media_group.find("media:description", ns)
                if desc_elem is not None and desc_elem.text:
                    desc = desc_elem.text

                thumb_elem = media_group.find("media:thumbnail", ns)
                if thumb_elem is not None:
                    thumb_url = thumb_elem.attrib.get("url", thumb_url)

            videos.append({
                "video_id": vid,
                "title": title,
                "url": link,
                "published": pub_str,
                "published_date": pub_date,
                "description": desc,
                "thumbnail": thumb_url,
                "channel_id": channel_id,
                "channel_name": resolved_title
            })

    except Exception as e:
        print(f"Error fetching RSS for channel {channel_id}: {e}")

    return videos


def fetch_video_transcript(video_id: str) -> Optional[str]:
    """
    Attempts to fetch subtitles / transcripts using youtube-transcript-api.
    Returns concatenated transcript text, or None if disabled/unavailable.
    """
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        transcript_list = YouTubeTranscriptApi.get_transcript(video_id)
        full_text = " ".join([item["text"] for item in transcript_list])
        return full_text
    except Exception:
        return None
