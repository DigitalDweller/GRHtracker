"""Inventory tracker package with automated invoice generation."""

from .service import InventoryService
from .storage import InventoryRepository

__all__ = ["InventoryRepository", "InventoryService"]
