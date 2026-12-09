"""Run processing separately from the API: python -m app.worker (set RUN_WORKER=false on the API)."""
import asyncio

from app.config import validate_config
from app.database.db import connect_to_mongo, disconnect_from_mongo
from app.services.job_service import run_worker
from app.vectorstore.pg_store import connect_to_postgres, disconnect_from_postgres
from app.utils.observability import setup_observability


async def main():
    await connect_to_mongo()
    await connect_to_postgres()
    try:
        await run_worker()
    finally:
        await disconnect_from_postgres()
        await disconnect_from_mongo()


if __name__ == "__main__":
    setup_observability()
    validate_config()
    asyncio.run(main())
