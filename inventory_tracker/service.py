"""Business workflow for inventory operations and order processing."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from .errors import ValidationError
from .invoice import generate_invoice_pdf
from .models import InventoryItem, Order, OrderLineInput
from .storage import InventoryRepository


@dataclass
class InventoryService:
    repository: InventoryRepository
    invoice_directory: Path = Path("invoices")

    def __post_init__(self) -> None:
        self.invoice_directory = Path(self.invoice_directory)

    def add_or_update_item(
        self, sku: str, name: str, quantity: int, unit_price: Decimal
    ) -> InventoryItem:
        normalized_sku = sku.strip().upper()
        normalized_name = name.strip()
        if not normalized_sku:
            raise ValidationError("SKU is required.")
        if not normalized_name:
            raise ValidationError("Item name is required.")
        if quantity < 0:
            raise ValidationError("Quantity cannot be negative.")
        if unit_price < Decimal("0"):
            raise ValidationError("Unit price cannot be negative.")

        item = InventoryItem(
            sku=normalized_sku,
            name=normalized_name,
            quantity=quantity,
            unit_price=unit_price.quantize(Decimal("0.01")),
        )
        return self.repository.upsert_item(item)

    def list_items(self, low_stock_at: int | None = None) -> list[InventoryItem]:
        if low_stock_at is not None and low_stock_at < 0:
            raise ValidationError("Low-stock threshold cannot be negative.")

        items = self.repository.list_items()
        if low_stock_at is None:
            return items
        return [item for item in items if item.quantity <= low_stock_at]

    def create_order(
        self,
        customer_name: str,
        line_inputs: list[OrderLineInput],
        tax_rate: Decimal = Decimal("0.00"),
    ) -> Order:
        normalized_customer_name = customer_name.strip()
        if not normalized_customer_name:
            raise ValidationError("Customer name is required.")
        if not line_inputs:
            raise ValidationError("Order must include at least one line item.")
        if tax_rate < Decimal("0"):
            raise ValidationError("Tax rate cannot be negative.")

        consolidated: dict[str, int] = {}
        for line in line_inputs:
            sku = line.sku.strip().upper()
            if not sku:
                raise ValidationError("SKU cannot be empty.")
            if line.quantity <= 0:
                raise ValidationError(f"Quantity must be positive for SKU '{sku}'.")
            consolidated[sku] = consolidated.get(sku, 0) + line.quantity

        normalized_lines = [
            OrderLineInput(sku=sku, quantity=quantity)
            for sku, quantity in consolidated.items()
        ]
        created_at = datetime.now(timezone.utc)

        order = self.repository.create_order(
            customer_name=normalized_customer_name,
            lines_input=normalized_lines,
            tax_rate=tax_rate,
            invoice_path="PENDING",
            created_at=created_at,
        )

        invoice_path = generate_invoice_pdf(order, output_dir=str(self.invoice_directory))
        self.repository.update_invoice_path(order.order_id, invoice_path)
        return self.repository.get_order(order.order_id)
