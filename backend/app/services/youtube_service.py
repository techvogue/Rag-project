import os

import yt_dlp

from app.utils.errors import ProcessingError

MAX_BYTES = 100 * 1024 * 1024
MAX_DURATION_SECONDS = 3 * 3600


def download_youtube_audio(link: str, directory: str) -> str:
    """Blocks, so call it with run_in_threadpool. ffmpeg must be on PATH."""
    options = {
        "format": "bestaudio/best",
        "outtmpl": os.path.join(directory, "youtube.%(ext)s"),
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }],
        "noplaylist": True,
        "max_filesize": MAX_BYTES,
        "socket_timeout": 30,
        "quiet": True,
        "no_warnings": True,
    }
    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(link, download=False)
        if info.get("is_live"):
            raise ProcessingError("Live streams are not supported.")
        if (info.get("duration") or 0) > MAX_DURATION_SECONDS:
            raise ProcessingError("The video is longer than 3 hours.")
        if not any(f.get("acodec") != "none" for f in info.get("formats", [])):
            raise ProcessingError("The video has no audio.")
        ydl.download([link])

    path = os.path.join(directory, "youtube.mp3")
    if not os.path.exists(path):
        raise ProcessingError("The video could not be downloaded or is too large.")
    return path
