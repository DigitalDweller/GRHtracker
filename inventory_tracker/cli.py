"""Command-line interface for inventory tracking and invoice generation."""

from __future__ import annotations

import argparse
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .errors import InventoryError, ValidationError
from .models import OrderLineInput
from .service import InventoryService
from .storage import InventoryRepository


def _parse_decimal(value: str) -> Decimal:
    try:
        parsed = Decimal(value)
    except InvalidOperation as exc:
        raise argparse.ArgumentTypeError(f"Invalid decimal value: {value}") from exc

    if parsed < Decimal("0"):
        raise argparse.ArgumentTypeError("Value cannot be negative.")
    return parsed


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="inventory-tracker",
        description="Track inventory and auto-generate invoice PDFs from orders.",
    )
    parser.add_argument(
        "--db-path",
        default="inventory.db",
        help="Path to SQLite database file (default: inventory.db).",
    )
    parser.add_argument(
        "--invoice-dir",
        default="invoices",
        help="Directory where generated invoice PDFs are stored.",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    add_item_parser = subparsers.add_parser(
        "add-item", help="Create or update an inventory item."
    )
    add_item_parser.add_argument("sku", help="Product SKU (unique key).")
    add_item_parser.add_argument("name", help="Product name.")
    add_item_parser.add_argument("quantity", type=int, help="Quantity in stock.")
    add_item_parser.add_argument(
        "unit_price", type=_parse_decimal, help="Unit price for the item."
    )

    list_items_parser = subparsers.add_parser(
        "list-items", help="List all inventory items and quantities."
    )
    list_items_parser.add_argument(
        "--low-stock-at",
        type=int,
        default=None,
        help="Only show items where quantity is <= this threshold.",
    )

    create_order_parser = subparsers.add_parser(
        "create-order",
        help="Create an order, deduct inventory, and generate invoice PDF.",
    )
    create_order_parser.add_argument("customer_name", help="Customer name.")
    create_order_parser.add_argument(
        "lines",
        nargs="+",
        help="Order line format: SKU:QTY (example: WIDGET-1:2).",
    )
    create_order_parser.add_argument(
        "--tax-rate",
        type=_parse_decimal,
        default=Decimal("0.0"),
        help="Tax rate as decimal (example: 0.07 for 7%% tax).",
    )
    return parser


def _parse_order_lines(line_values: list[str]) -> list[OrderLineInput]:
    lines: list[OrderLineInput] = []
    for raw_value in line_values:
        if ":" not in raw_value:
            raise ValueError(
                f"Invalid order line '{raw_value}'. Use SKU:QTY format."
            )
        sku, qty_raw = raw_value.split(":", maxsplit=1)
        sku = sku.strip()
        try:
            quantity = int(qty_raw)
        except ValueError as exc:
            raise ValueError(
                f"Invalid quantity in '{raw_value}'. Quantity must be an integer."
            ) from exc

        lines.append(OrderLineInput(sku=sku, quantity=quantity))
    return lines


def main() -> int:
    parser = _build_parser()
    args = parser.parse_args()

    repo = InventoryRepository(args.db_path)
    service = InventoryService(repo, invoice_directory=Path(args.invoice_dir))

    try:
        if args.command == "add-item":
            item = service.add_or_update_item(
                sku=args.sku,
                name=args.name,
                quantity=args.quantity,
                unit_price=args.unit_price,
            )
            print(
                f"Saved {item.sku} ({item.name}) | qty={item.quantity} | price={item.unit_price}"
            )
            return 0

        if args.command == "list-items":
            items = service.list_items(low_stock_at=args.low_stock_at)
            if not items:
                print("No inventory items found.")
                return 0
            for item in items:
                print(
                    f"{item.sku:16} {item.name:20} qty={item.quantity:4} price={item.unit_price}"
                )
            return 0

        if args.command == "create-order":
            order_lines = _parse_order_lines(args.lines)
            order = service.create_order(
                customer_name=args.customer_name,
                line_inputs=order_lines,
                tax_rate=args.tax_rate,
            )
            print(f"Order #{order.order_id} created for {order.customer_name}")
            print(f"Subtotal: {order.subtotal}")
            print(f"Tax:      {order.tax_amount}")
            print(f"Total:    {order.total}")
            print(f"Invoice:  {order.invoice_path}")
            return 0

    except (InventoryError, ValidationError, ValueError) as exc:
        print(f"Error: {exc}")
        return 1

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
