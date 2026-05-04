"""Database operations and connection management (SQLite-backed)"""
from .connection import get_db, init_db
from . import crud

__all__ = ['get_db', 'init_db', 'crud']
