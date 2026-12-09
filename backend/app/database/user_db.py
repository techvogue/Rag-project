from typing import Optional

from bson import ObjectId
from bson.errors import InvalidId
from pymongo.errors import DuplicateKeyError

from app.database.db import EMAIL_COLLATION, get_db
from app.models.user_model import User


def _to_user(data: Optional[dict]) -> Optional[User]:
    if not data:
        return None
    data["id"] = str(data.pop("_id"))
    return User(**data)


async def create_user(user_data: dict) -> Optional[User]:
    """Returns None if the email is already taken."""
    try:
        await (await get_db())["users"].insert_one(user_data)
    except DuplicateKeyError:
        return None
    return _to_user(dict(user_data))


async def get_user_by_email(email: str) -> Optional[User]:
    db = await get_db()
    return _to_user(await db["users"].find_one({"email": email}, collation=EMAIL_COLLATION))


async def get_user_by_id(user_id: str) -> Optional[User]:
    try:
        object_id = ObjectId(user_id)
    except InvalidId:
        return None
    return _to_user(await (await get_db())["users"].find_one({"_id": object_id}))


async def update_user(user_id, changes: dict) -> None:
    """changes is a MongoDB update, e.g. {"$set": {...}, "$inc": {...}}."""
    await (await get_db())["users"].update_one({"_id": ObjectId(str(user_id))}, changes)


async def set_password_hash(user_id, hashed_password: str) -> None:
    await (await get_db())["users"].update_one(
        {"_id": ObjectId(str(user_id))}, {"$set": {"password": hashed_password}}
    )
