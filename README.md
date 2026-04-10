# GRHtracker

Inventory tracker with automatic invoice PDF generation.

## Features

- Add and update inventory items (SKU, name, quantity, unit price)
- List inventory and optionally filter low-stock items
- Create orders that:
  - validate inventory availability,
  - atomically deduct stock from SQLite inventory,
  - save order and order lines,
  - generate a PDF invoice automatically.

## Tech stack

- Python 3.10+
- SQLite (built-in)
- `fpdf2` for PDF creation
- `pytest` for tests

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## CLI usage

Run commands with:

```bash
python -m inventory_tracker.cli [--db-path inventory.db] [--invoice-dir invoices] <command> ...
```

### 1) Add inventory

```bash
python -m inventory_tracker.cli add-item SKU-1 "Widget A" 20 15.50
python -m inventory_tracker.cli add-item SKU-2 "Widget B" 8 4.25
```

### 2) List inventory

```bash
python -m inventory_tracker.cli list-items
python -m inventory_tracker.cli list-items --low-stock-at 5
```

### 3) Create order (deducts stock + creates invoice PDF)

```bash
python -m inventory_tracker.cli create-order "Acme Corp" SKU-1:2 SKU-2:3 --tax-rate 0.07
```

Example output:

```text
Order #1 created for Acme Corp
Subtotal: 43.75
Tax:      3.06
Total:    46.81
Invoice:  invoices/invoice-1-20260410-120000.pdf
```

## Run tests

```bash
python -m pytest
```
