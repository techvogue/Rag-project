import ipaddress
import re
from typing import Optional
from urllib.parse import parse_qs, urlsplit

YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")


def is_public_ip(address: str) -> bool:
    """IPv4 only: IPv6 has transition ranges that can map back to private IPv4."""
    try:
        ip = ipaddress.IPv4Address(address)
    except ValueError:
        return False
    return ip.is_global and not ip.is_multicast and not ip.is_reserved


def validate_public_url(url: str) -> None:
    """
    Checks everything except DNS; hostnames are checked by the resolver at connect time.
    Raises ValueError if the URL is not allowed.
    """
    parts = urlsplit(url)
    host = parts.hostname
    if parts.scheme not in ("http", "https") or not host:
        raise ValueError("Only http and https links are allowed.")
    if parts.username or parts.password:
        raise ValueError("Links with credentials are not allowed.")
    if parts.port not in (None, 80, 443):
        raise ValueError("Links with custom ports are not allowed.")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return  # a hostname
    if not is_public_ip(host):
        raise ValueError("This link is not allowed.")


def youtube_url(url: str) -> Optional[str]:
    """Returns a clean YouTube URL, or None if this is not a YouTube video link."""
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    segments = [s for s in parts.path.split("/") if s]
    video_id = None

    if host == "youtu.be" and segments:
        video_id = segments[0]
    elif host in YOUTUBE_HOSTS:
        if parts.path == "/watch":
            video_id = parse_qs(parts.query).get("v", [None])[0]
        elif len(segments) == 2 and segments[0] in ("shorts", "live", "embed"):
            video_id = segments[1]

    if video_id and VIDEO_ID.fullmatch(video_id):
        return f"https://www.youtube.com/watch?v={video_id}"
    return None
