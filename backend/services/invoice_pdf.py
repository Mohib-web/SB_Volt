"""
services/invoice_pdf.py - build the invoice PDF with ReportLab.

Everything printed comes from the stored invoice (v_invoice_payment_summary),
its booking lines and its payments, so the PDF always matches the screen.
Only plain characters are used in the text: the built-in Helvetica font has no
Unicode sub/superscripts or curly quotes.
"""
from io import BytesIO
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

LOGO = Path(__file__).resolve().parents[2] / "frontend" / "static" / "img" / "logo.png"

# Flat design palette (same as style.css)
NAVY = colors.HexColor("#2F4158")
SLATE = colors.HexColor("#34495E")
ORANGE = colors.HexColor("#E67E22")
LINE = colors.HexColor("#E3E8EB")
MUTED = colors.HexColor("#5D6D6E")
TEXT = colors.HexColor("#2C3E50")
STATUS_COLOURS = {"Paid": "#1E8449", "Partial": "#B9770E", "Unpaid": "#C0392B"}  # darker for print contrast


def pkr(amount):
    return f"PKR {amount:,.0f}"


def day(value):
    return value.strftime("%d %b %Y")


def build_invoice_pdf(invoice, booking):
    """Return the PDF file as bytes."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=16 * mm, bottomMargin=16 * mm,
                            title=f"Invoice {invoice['invoice_no']}", author="SB Volt")
    width = doc.width

    base = getSampleStyleSheet()["Normal"]
    normal = ParagraphStyle("normal", parent=base, fontName="Helvetica", fontSize=9.5, leading=13, textColor=TEXT)
    small = ParagraphStyle("small", parent=normal, fontSize=8.5, textColor=MUTED)
    label = ParagraphStyle("label", parent=normal, fontName="Helvetica-Bold", fontSize=8, textColor=MUTED,
                           spaceAfter=2)
    company = ParagraphStyle("company", parent=normal, fontName="Helvetica-Bold", fontSize=16, leading=19,
                             textColor=NAVY)
    inv_no = ParagraphStyle("invno", parent=company, alignment=TA_RIGHT)
    right = ParagraphStyle("right", parent=normal, alignment=TA_RIGHT)
    right_bold = ParagraphStyle("rightbold", parent=right, fontName="Helvetica-Bold")

    story = []

    # ---- Header: logo + company | invoice number, status, dates ---------------
    logo = Image(str(LOGO), width=22 * mm, height=22 * mm, kind="proportional") if LOGO.exists() else ""
    brand = Table([[logo, [Paragraph("SB Volt", company),
                           Paragraph("SB Services - It's all about trust", small),
                           Paragraph("Electrical, Solar and CCTV services - Karachi", small)]]],
                  colWidths=[26 * mm, None])
    brand.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                               ("LEFTPADDING", (0, 0), (-1, -1), 0)]))

    status_colour = STATUS_COLOURS.get(invoice["status"], "#34495E")
    meta = [
        [Paragraph(invoice["invoice_no"], inv_no)],
        [Paragraph(f'<font color="{status_colour}"><b>{invoice["status"].upper()}</b></font>', right)],
        [Paragraph(f"Issued: {day(invoice['issue_date'])}", right)],
        [Paragraph(f"Due: {day(invoice['due_date'])}", right)],
        [Paragraph(f"Job: {booking['code']}", right)],
    ]
    meta_table = Table(meta, colWidths=[60 * mm])
    meta_table.setStyle(TableStyle([("RIGHTPADDING", (0, 0), (-1, -1), 0),
                                    ("TOPPADDING", (0, 0), (-1, -1), 1),
                                    ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))

    header = Table([[brand, meta_table]], colWidths=[width - 62 * mm, 62 * mm])
    header.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                                ("LINEBELOW", (0, 0), (-1, 0), 2, ORANGE),
                                ("BOTTOMPADDING", (0, 0), (-1, 0), 8)]))
    story += [header, Spacer(1, 7 * mm)]

    # ---- Billed to --------------------------------------------------------------
    customer = invoice["customer"]
    contact = customer["phone"] + (f" - {customer['email']}" if customer.get("email") else "")
    story += [Paragraph("BILLED TO", label),
              Paragraph(f"<b>{_esc(customer['name'])}</b>", normal),
              Paragraph(_esc(contact), normal),
              Paragraph(_esc(booking["address"]), normal),
              Spacer(1, 6 * mm)]

    # ---- Service lines ----------------------------------------------------------
    rows = [["Service", "Qty", "Unit price", "Amount"]]
    for ln in booking["line_rows"]:
        rows.append([Paragraph(_esc(ln["service"]["name"]), normal), str(ln["qty"]),
                     pkr(ln["unit_price"]), pkr(ln["line_total"])])
    lines = Table(rows, colWidths=[width - 90 * mm, 18 * mm, 36 * mm, 36 * mm], repeatRows=1)
    lines.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), SLATE),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 1), (-1, -1), 0.5, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story += [lines, Spacer(1, 6 * mm)]

    # ---- Payments received (left) and totals (right) ------------------------------
    if invoice["payments"]:
        pay_rows = [[Paragraph(f"{day(p['date'])} - {_esc(p['method'])}"
                               + (f" ({_esc(p['reference'])})" if p["reference"] else ""), normal),
                     Paragraph(pkr(p["amount"]), right)] for p in invoice["payments"]]
    else:
        pay_rows = [[Paragraph("No payments yet.", small), ""]]
    payments = Table([[Paragraph("PAYMENTS RECEIVED", label), ""]] + pay_rows, colWidths=[62 * mm, 28 * mm])
    payments.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0),
                                  ("TOPPADDING", (0, 0), (-1, -1), 2),
                                  ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))

    totals = Table([
        [Paragraph("Lines total", normal), Paragraph(pkr(invoice["lines_total"]), right)],
        [Paragraph("Discount", normal), Paragraph("- " + pkr(invoice["discount"]), right)],
        [Paragraph("<b>Total</b>", normal), Paragraph(pkr(invoice["total"]), right_bold)],
        [Paragraph("Paid", normal), Paragraph("- " + pkr(invoice["paid"]), right)],
        [Paragraph("<b>Balance due</b>", normal), Paragraph(pkr(invoice["balance"]), right_bold)],
    ], colWidths=[34 * mm, 36 * mm])
    totals.setStyle(TableStyle([
        ("LINEABOVE", (0, 2), (-1, 2), 1, NAVY),
        ("BACKGROUND", (0, 4), (-1, 4), colors.HexColor("#FDF2E7")),
        ("LINEABOVE", (0, 4), (-1, 4), 1, ORANGE),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))

    bottom = Table([[payments, totals]], colWidths=[width - 72 * mm, 72 * mm])
    bottom.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    story += [bottom, Spacer(1, 12 * mm),
              Paragraph("Thank you for choosing SB Services. Please quote the invoice number with your payment.",
                        small)]

    doc.build(story)
    return buffer.getvalue()


def _esc(text):
    """ReportLab Paragraphs read a little HTML, so escape &, < and >."""
    return str(text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
