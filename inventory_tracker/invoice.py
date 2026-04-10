"""Invoice PDF generation utilities."""

from __future__ import annotations

from pathlib import Path

from fpdf import FPDF

from .models import Order


def _money(value: object) -> str:
    return f"{value:.2f}"


def generate_invoice_pdf(order: Order, output_dir: str = "invoices") -> str:
    """Create a PDF invoice for a processed order and return its path."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    created = order.created_at.strftime("%Y%m%d-%H%M%S")
    invoice_path = out_dir / f"invoice-{order.order_id}-{created}.pdf"

    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 10, "INVOICE", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    pdf.set_font("Helvetica", "", 11)
    pdf.cell(0, 8, f"Order ID: {order.order_id}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(
        0,
        8,
        f"Date: {order.created_at.strftime('%Y-%m-%d %H:%M:%S')}",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.cell(0, 8, f"Customer: {order.customer_name}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)

    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(45, 8, "SKU", border=1)
    pdf.cell(55, 8, "Item", border=1)
    pdf.cell(20, 8, "Qty", border=1, align="R")
    pdf.cell(30, 8, "Unit Price", border=1, align="R")
    pdf.cell(40, 8, "Line Total", border=1, align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "", 10)
    for line in order.lines:
        pdf.cell(45, 8, line.sku, border=1)
        pdf.cell(55, 8, line.name[:25], border=1)
        pdf.cell(20, 8, str(line.quantity), border=1, align="R")
        pdf.cell(30, 8, _money(line.unit_price), border=1, align="R")
        pdf.cell(
            40,
            8,
            _money(line.line_total),
            border=1,
            align="R",
            new_x="LMARGIN",
            new_y="NEXT",
        )

    pdf.ln(4)
    label_width = 150
    amount_width = 40

    pdf.set_font("Helvetica", "", 10)
    pdf.cell(label_width, 8, "Subtotal", border=1, align="R")
    pdf.cell(
        amount_width,
        8,
        _money(order.subtotal),
        border=1,
        align="R",
        new_x="LMARGIN",
        new_y="NEXT",
    )

    pdf.cell(label_width, 8, f"Tax ({(order.tax_rate * 100):.2f}%)", border=1, align="R")
    pdf.cell(
        amount_width,
        8,
        _money(order.tax_amount),
        border=1,
        align="R",
        new_x="LMARGIN",
        new_y="NEXT",
    )

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(label_width, 9, "Total", border=1, align="R")
    pdf.cell(
        amount_width,
        9,
        _money(order.total),
        border=1,
        align="R",
        new_x="LMARGIN",
        new_y="NEXT",
    )

    pdf.output(str(invoice_path))
    return str(invoice_path)
