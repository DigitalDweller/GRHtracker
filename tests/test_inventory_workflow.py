from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from inventory_tracker.errors import InsufficientStockError, ItemNotFoundError
from inventory_tracker.models import OrderLineInput
from inventory_tracker.service import InventoryService
from inventory_tracker.storage import InventoryRepository


def test_create_order_deducts_inventory_and_generates_invoice(tmp_path: Path) -> None:
    db_path = tmp_path / "inventory.db"
    invoice_dir = tmp_path / "invoices"

    repo = InventoryRepository(db_path=db_path)
    service = InventoryService(repository=repo, invoice_directory=invoice_dir)

    service.add_or_update_item("SKU-1", "Widget A", 20, Decimal("15.50"))
    service.add_or_update_item("SKU-2", "Widget B", 8, Decimal("4.25"))

    order = service.create_order(
        customer_name="Acme Corp",
        line_inputs=[
            OrderLineInput(sku="SKU-1", quantity=2),
            OrderLineInput(sku="SKU-2", quantity=3),
        ],
        tax_rate=Decimal("0.07"),
    )

    assert order.order_id == 1
    assert order.subtotal == Decimal("43.75")
    assert order.tax_amount == Decimal("3.06")
    assert order.total == Decimal("46.81")
    assert Path(order.invoice_path).exists()
    assert Path(order.invoice_path).suffix.lower() == ".pdf"

    sku_1 = repo.get_item("SKU-1")
    sku_2 = repo.get_item("SKU-2")
    assert sku_1.quantity == 18
    assert sku_2.quantity == 5


def test_create_order_fails_without_changing_stock(tmp_path: Path) -> None:
    db_path = tmp_path / "inventory.db"
    invoice_dir = tmp_path / "invoices"

    repo = InventoryRepository(db_path=db_path)
    service = InventoryService(repository=repo, invoice_directory=invoice_dir)
    service.add_or_update_item("SKU-LOW", "Limited Item", 1, Decimal("9.99"))

    with pytest.raises(InsufficientStockError):
        service.create_order(
            customer_name="Beta LLC",
            line_inputs=[OrderLineInput(sku="SKU-LOW", quantity=2)],
            tax_rate=Decimal("0.05"),
        )

    unchanged_item = repo.get_item("SKU-LOW")
    assert unchanged_item.quantity == 1

    with pytest.raises(ItemNotFoundError):
        service.create_order(
            customer_name="Gamma LLC",
            line_inputs=[OrderLineInput(sku="UNKNOWN", quantity=1)],
        )
