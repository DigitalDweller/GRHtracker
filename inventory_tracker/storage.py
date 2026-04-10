"""SQLite-backed persistence for inventory and order data."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Iterator

from .errors import InsufficientStockError, ItemNotFoundError
from .models import InventoryItem, Order, OrderLine, OrderLineInput


class InventoryRepository:
    """Repository for inventory and order persistence."""

    def __init__(self, db_path: str | Path = "inventory.db") -> None:
        self.db_path = str(db_path)
        self._initialize()

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _initialize(self) -> None:
        with self._connection() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS inventory_items (
                    sku TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    quantity INTEGER NOT NULL CHECK(quantity >= 0),
                    unit_price TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    customer_name TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    subtotal TEXT NOT NULL,
                    tax_rate TEXT NOT NULL,
                    tax_amount TEXT NOT NULL,
                    total TEXT NOT NULL,
                    invoice_path TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS order_lines (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_id INTEGER NOT NULL,
                    sku TEXT NOT NULL,
                    name TEXT NOT NULL,
                    quantity INTEGER NOT NULL CHECK(quantity > 0),
                    unit_price TEXT NOT NULL,
                    line_total TEXT NOT NULL,
                    FOREIGN KEY(order_id) REFERENCES orders(id)
                );
                """
            )

    def upsert_item(self, item: InventoryItem) -> InventoryItem:
        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO inventory_items (sku, name, quantity, unit_price)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(sku) DO UPDATE SET
                    name = excluded.name,
                    quantity = excluded.quantity,
                    unit_price = excluded.unit_price
                """,
                (item.sku, item.name, item.quantity, str(item.unit_price)),
            )
        return item

    def list_items(self) -> list[InventoryItem]:
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT sku, name, quantity, unit_price FROM inventory_items ORDER BY sku"
            ).fetchall()

        return [
            InventoryItem(
                sku=row["sku"],
                name=row["name"],
                quantity=int(row["quantity"]),
                unit_price=Decimal(row["unit_price"]),
            )
            for row in rows
        ]

    def get_item(self, sku: str) -> InventoryItem:
        with self._connection() as conn:
            row = conn.execute(
                "SELECT sku, name, quantity, unit_price FROM inventory_items WHERE sku = ?",
                (sku,),
            ).fetchone()

        if row is None:
            raise ItemNotFoundError(sku)

        return InventoryItem(
            sku=row["sku"],
            name=row["name"],
            quantity=int(row["quantity"]),
            unit_price=Decimal(row["unit_price"]),
        )

    def create_order(
        self,
        customer_name: str,
        lines_input: list[OrderLineInput],
        tax_rate: Decimal,
        invoice_path: str,
        created_at: datetime,
    ) -> Order:
        if not lines_input:
            raise ValueError("Order must include at least one line item.")

        with self._connection() as conn:
            order_lines: list[OrderLine] = []
            subtotal = Decimal("0.00")

            # Validate stock first; update in the same transaction below.
            for line in lines_input:
                row = conn.execute(
                    """
                    SELECT sku, name, quantity, unit_price
                    FROM inventory_items
                    WHERE sku = ?
                    """,
                    (line.sku,),
                ).fetchone()

                if row is None:
                    raise ItemNotFoundError(line.sku)

                current_quantity = int(row["quantity"])
                if current_quantity < line.quantity:
                    raise InsufficientStockError(
                        sku=line.sku,
                        requested=line.quantity,
                        available=current_quantity,
                    )

                unit_price = Decimal(row["unit_price"])
                line_total = (unit_price * Decimal(line.quantity)).quantize(
                    Decimal("0.01")
                )
                order_lines.append(
                    OrderLine(
                        sku=row["sku"],
                        name=row["name"],
                        quantity=line.quantity,
                        unit_price=unit_price,
                        line_total=line_total,
                    )
                )
                subtotal += line_total

            subtotal = subtotal.quantize(Decimal("0.01"))
            tax_amount = (subtotal * tax_rate).quantize(Decimal("0.01"))
            total = (subtotal + tax_amount).quantize(Decimal("0.01"))

            cursor = conn.execute(
                """
                INSERT INTO orders (
                    customer_name, created_at, subtotal, tax_rate, tax_amount, total, invoice_path
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    customer_name,
                    created_at.isoformat(),
                    str(subtotal),
                    str(tax_rate),
                    str(tax_amount),
                    str(total),
                    invoice_path,
                ),
            )
            order_id = int(cursor.lastrowid)

            for line in order_lines:
                conn.execute(
                    """
                    INSERT INTO order_lines (
                        order_id, sku, name, quantity, unit_price, line_total
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        order_id,
                        line.sku,
                        line.name,
                        line.quantity,
                        str(line.unit_price),
                        str(line.line_total),
                    ),
                )
                conn.execute(
                    """
                    UPDATE inventory_items
                    SET quantity = quantity - ?
                    WHERE sku = ?
                    """,
                    (line.quantity, line.sku),
                )

        return self.get_order(order_id)

    def get_order(self, order_id: int) -> Order:
        with self._connection() as conn:
            order_row = conn.execute(
                """
                SELECT id, customer_name, created_at, subtotal, tax_rate, tax_amount, total, invoice_path
                FROM orders
                WHERE id = ?
                """,
                (order_id,),
            ).fetchone()

            if order_row is None:
                raise ValueError(f"Order with id {order_id} does not exist.")

            line_rows = conn.execute(
                """
                SELECT sku, name, quantity, unit_price, line_total
                FROM order_lines
                WHERE order_id = ?
                ORDER BY id
                """,
                (order_id,),
            ).fetchall()

        lines = [
            OrderLine(
                sku=row["sku"],
                name=row["name"],
                quantity=int(row["quantity"]),
                unit_price=Decimal(row["unit_price"]),
                line_total=Decimal(row["line_total"]),
            )
            for row in line_rows
        ]

        return Order(
            order_id=int(order_row["id"]),
            customer_name=order_row["customer_name"],
            created_at=datetime.fromisoformat(order_row["created_at"]),
            lines=lines,
            subtotal=Decimal(order_row["subtotal"]),
            tax_rate=Decimal(order_row["tax_rate"]),
            tax_amount=Decimal(order_row["tax_amount"]),
            total=Decimal(order_row["total"]),
            invoice_path=order_row["invoice_path"],
        )

    def update_invoice_path(self, order_id: int, invoice_path: str) -> None:
        with self._connection() as conn:
            cursor = conn.execute(
                "UPDATE orders SET invoice_path = ? WHERE id = ?",
                (invoice_path, order_id),
            )
            if cursor.rowcount == 0:
                raise ValueError(f"Order with id {order_id} does not exist.")
