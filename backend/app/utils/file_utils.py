import mimetypes
from typing import Union
from pydantic import AnyUrl
from fastapi import UploadFile
import magic




def get_file_type(file_name: Union[str, AnyUrl]) -> str:
    """
    Returns the type of the file based on its extension or MIME type.
    Possible return values: 'audio', 'video', 'document'
    """
    file_str = str(file_name)
    mimetype, _ = mimetypes.guess_type(file_str)

    if mimetype:
        if mimetype.startswith("audio"):
            return "audio"
        elif mimetype.startswith("video"):
            return "video"
        elif mimetype in [
            "application/pdf",
            "application/msword",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "text/plain",
            "application/vnd.ms-powerpoint",
            "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            "application/vnd.ms-excel",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ]:
            return "document"

    raise ValueError("Unsupported file type")



def detect_media_type(file_path: str) -> str:
    """Returns 'audio', 'video' or 'other' based on the file's content."""
    mime_type = magic.from_file(file_path, mime=True)
    major = mime_type.split("/")[0]
    return major if major in ("audio", "video") else "other"


async def get_file_size(file: UploadFile) -> float:
    if hasattr(file, 'size') and file.size is not None:
        size_bytes = file.size
    else:
        file.file.seek(0, 2)
        size_bytes = file.file.tell()
        file.file.seek(0)
    return size_bytes / (1024 * 1024)


