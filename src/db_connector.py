from sqlalchemy import create_engine

from src.config import database_url


def get_engine():
    return create_engine(database_url(), pool_pre_ping=True)
