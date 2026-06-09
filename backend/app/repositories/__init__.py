"""
app/repositories/__init__.py — Repository registry.

C-02:
  - BaseRepository: generic tenant-scoped repository for all domain entities
"""
from app.repositories.base import BaseRepository  # noqa: F401

__all__ = ["BaseRepository"]
