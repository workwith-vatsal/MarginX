"""Lazy engine creation keeps /health independent of database configuration."""
import os
from functools import lru_cache

from fastapi import HTTPException
from sqlalchemy import create_engine


@lru_cache(maxsize=1)
def database():
    url = os.getenv("DATABASE_URL")
    if not url:
        raise HTTPException(503, "DATABASE_URL is not configured")
    return create_engine(url, pool_pre_ping=True, hide_parameters=True)
