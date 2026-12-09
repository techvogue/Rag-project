import logging
logger = logging.getLogger(__name__)

import os
from beanie import init_beanie
from pymongo import AsyncMongoClient
from pymongo.collation import Collation
from pymongo.errors import PyMongoError
from app.models.user_model import User  # Beanie Document class for User
from app.models.document_model import DocumentModel  # Beanie Document class for Document
from app.models.qna_model import QADocument
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

# Emails are matched and kept unique regardless of case
EMAIL_COLLATION = Collation(locale="en", strength=2)

# Global variable to hold the database client
db_client: Optional[AsyncMongoClient] = None

# Initialize the MongoDB client
async def connect_to_mongo():
    global db_client
    mongo_uri = os.getenv("MONGO_URI")
    MONGO_DB = os.getenv("MONGO_DB")
    if not mongo_uri:
        raise ValueError("MongoDB URI is missing in environment variables.")
    db_client = AsyncMongoClient(mongo_uri, serverSelectionTimeoutMS=10000)
    logger.info("Connected to MongoDB")

    # Initialize Beanie with the database and models (User and Document)
    if not MONGO_DB:
        raise ValueError("MongoDB database name is missing in environment variables.")
    database = db_client.get_database(MONGO_DB) 
    # Bind the Beanie Document classes (User, DocumentModel) to the collection
    models = [User, DocumentModel, QADocument]  # List of Beanie Document classes
    await init_beanie(database, document_models=models)
    await create_indexes(database)
    logger.info(f"Beanie initialized with database: {database.name}")

async def create_indexes(database):
    wanted = [
        ("users", [("email", 1)], {"unique": True, "collation": EMAIL_COLLATION, "name": "email_unique"}),
        ("documents", [("user_id", 1), ("created_at", -1)], {}),
        ("qa_pairs", [("document_id", 1)], {}),  # Old chat format, moved on first visit
        ("chat_messages", [("document_id", 1), ("created_at", -1), ("_id", -1)], {}),
        ("chat_messages", [("legacy_key", 1)], {
            "unique": True, "partialFilterExpression": {"legacy_key": {"$exists": True}}, "name": "legacy_key_unique",
        }),
        ("jobs", [("state", 1), ("created_at", 1)], {}),
        ("account_tokens", [("user_id", 1), ("purpose", 1)], {}),
        ("account_tokens", [("expires_at", 1)], {"expireAfterSeconds": 0}),
        # MongoDB deletes these records once they expire
        ("rate_limits", [("expires_at", 1)], {"expireAfterSeconds": 0}),
        ("revoked_sessions", [("expires_at", 1)], {"expireAfterSeconds": 0}),
    ]
    for collection, keys, options in wanted:
        try:
            await database[collection].create_index(keys, **options)
        except PyMongoError:
            # For example duplicate emails in older data; fix them and restart
            logger.exception("Could not create index on %s", collection)

# Disconnect the MongoDB client
async def disconnect_from_mongo():
    global db_client
    if db_client:
        await db_client.close()
        db_client = None

# Get the database client
async def get_db():
    global db_client
    MONGO_DB = os.getenv("MONGO_DB")
    if db_client is None:
        raise RuntimeError("MongoDB client is not initialized.")
    return db_client.get_database(MONGO_DB)  
