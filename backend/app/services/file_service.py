import os
import subprocess

import docx2txt
import pypdf

from app.utils.errors import ProcessingError

SUPPORTED_DOCUMENTS = {".pdf", ".docx", ".txt"}
VIDEO_FORMATS = "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,avi,flv,mpeg,mpegts,asf,ogg"

# These functions block, so call them with run_in_threadpool.


def extract_text_from_document(file_path: str) -> str:
    """Extracts text from a PDF, DOCX or TXT file."""
    ext = os.path.splitext(file_path)[1].lower()
    try:
        if ext == ".pdf":
            reader = pypdf.PdfReader(file_path)
            return "\n".join(page.extract_text() or "" for page in reader.pages)
        if ext == ".docx":
            return docx2txt.process(file_path)
        if ext == ".txt":
            with open(file_path, "r", encoding="utf-8-sig", errors="replace") as f:
                return f.read()
    except Exception as e:
        raise ProcessingError("The document could not be read.") from e
    raise ProcessingError("Unsupported document format.")


def extract_audio_from_video(video_path: str, audio_path: str) -> str:
    # The whitelists stop playlist-style files from making ffmpeg open other files or URLs
    command = [
        "ffmpeg", "-nostdin", "-loglevel", "error", "-y",
        "-protocol_whitelist", "file",
        "-format_whitelist", VIDEO_FORMATS,
        "-i", video_path,
        "-map", "0:a:0", "-vn", "-b:a", "128k", audio_path,
    ]
    try:
        subprocess.run(command, check=True, capture_output=True, timeout=15 * 60)
    except subprocess.TimeoutExpired as e:
        raise ProcessingError("The video took too long to process.") from e
    except subprocess.CalledProcessError as e:
        raise ProcessingError("The video could not be read or has no audio.") from e
    return audio_path
