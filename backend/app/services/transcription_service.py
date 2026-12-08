import asyncio
import logging
import os
import time

import httpx
from dotenv import load_dotenv
from fastapi.concurrency import run_in_threadpool

from app.utils.errors import ProcessingError

load_dotenv()
logger = logging.getLogger(__name__)

BASE_URL = "https://api.assemblyai.com"
POLL_SECONDS = 3
DEADLINE_SECONDS = 30 * 60
TIMEOUT = httpx.Timeout(60, connect=10)


async def _read_chunks(filepath: str):
    with open(filepath, "rb") as f:
        while chunk := await run_in_threadpool(f.read, 1048576):
            yield chunk


async def transcribe_with_assemblyai(audio_path: str) -> str:
    """Transcribes a local audio file via AssemblyAI and returns the text."""
    api_key = os.getenv("ASSEMBLYAI_API_KEY")
    if not api_key:
        raise RuntimeError("ASSEMBLYAI_API_KEY is not set.")

    async with httpx.AsyncClient(base_url=BASE_URL, headers={"authorization": api_key}, timeout=TIMEOUT) as client:
        response = await client.post("/v2/upload", content=_read_chunks(audio_path))
        response.raise_for_status()

        response = await client.post(
            "/v2/transcript",
            json={"audio_url": response.json()["upload_url"], "speaker_labels": True},
        )
        response.raise_for_status()
        transcript_id = response.json()["id"]

        deadline = time.monotonic() + DEADLINE_SECONDS
        while time.monotonic() < deadline:
            try:
                response = await client.get(f"/v2/transcript/{transcript_id}")
                response.raise_for_status()
                transcript = response.json()
            except (httpx.HTTPError, ValueError):
                # A failed poll is harmless; restarting the job would pay for it twice
                logger.warning("Transcript poll failed, will retry")
            else:
                if transcript["status"] == "completed":
                    return transcript.get("text") or ""
                if transcript["status"] == "error":
                    raise ProcessingError("The audio could not be transcribed.")
            await asyncio.sleep(POLL_SECONDS)

    raise ProcessingError("Transcription took too long.")
