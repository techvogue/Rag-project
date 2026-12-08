from pydantic import BaseModel, Field, HttpUrl, model_validator
from typing import Optional


class DocumentUploadRequest(BaseModel):
    alias: str = Field(..., min_length=1, max_length=200)
    summary: Optional[str] = None
    is_confidential: str  # "yes" or "no"
    password: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def check_password_if_confidential(cls, values):
        is_conf = values.get("is_confidential", "").lower() == "yes"
        pwd = values.get("password")

        if is_conf and (not pwd or len(pwd) < 8):
            raise ValueError("Password must be at least 8 characters when confidentiality is enabled.")
        if is_conf and len(pwd) > 128:
            raise ValueError("Password must be at most 128 characters.")
        
        return values


# ✅ Request schema when uploading a file link instead of the actual file
class DocumentLinkUploadRequest(DocumentUploadRequest):
    filelink: HttpUrl = Field(..., description="Link to the file (e.g. audio, video, or document)")

    class Config:
        json_schema_extra = {
            "example": {
                "alias": "demo_pitch_video",
                "summary": "Pitch video for client X",
                "is_confidential": "no",
                "filelink": "https://example.com/video.mp4"
            }
        }


