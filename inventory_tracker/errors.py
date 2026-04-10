"""Custom errors used by inventory and order workflows."""


class InventoryError(Exception):
    """Base error for inventory-related failures."""


class ValidationError(InventoryError):
    """Raised when user-provided input is invalid."""


class ItemNotFoundError(InventoryError):
    """Raised when a requested SKU does not exist."""

    def __init__(self, sku: str) -> None:
        super().__init__(f"Item with SKU '{sku}' was not found.")
        self.sku = sku


class InsufficientStockError(InventoryError):
    """Raised when an order requests more stock than available."""

    def __init__(self, sku: str, requested: int, available: int) -> None:
        super().__init__(
            f"Insufficient stock for SKU '{sku}': requested {requested}, available {available}."
        )
        self.sku = sku
        self.requested = requested
        self.available = available
