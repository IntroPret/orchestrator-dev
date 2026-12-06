from contextlib import asynccontextmanager

from fastapi import FastAPI
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from config import READONLY_DB_URL, logger

pool = ConnectionPool(
    conninfo=READONLY_DB_URL,
    min_size=1,
    max_size=5,
    open=False,
    kwargs={"row_factory": dict_row, "connect_timeout": 5},
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    pool.open(wait=True)
    logger.info("Read-only PostgreSQL connection pool opened.")
    yield
    pool.close()
    logger.info("Read-only PostgreSQL connection pool closed.")
