"""routes/inventory.py - stock list (low stock highlighted) and the Add / Update item modal."""
import mysql.connector
import queries
from db import ER_CHECK_VIOLATED, ER_DUP_ENTRY, execute
from flask import Blueprint, flash, redirect, render_template, request, url_for
from services.security import admin_required

from routes.forms import form_int, form_money

bp = Blueprint("inventory", __name__, url_prefix="/admin/inventory")


@bp.route("")
@admin_required
def list_items():
    items = queries.list_inventory()
    low_count = sum(1 for i in items if i["stock"] <= i["reorder_level"])
    return render_template("admin/inventory.html", items=items, low_count=low_count)


@bp.route("/save", methods=["POST"])
@admin_required
def save():
    """An empty item_id means a new item; otherwise update that item."""
    item_id = form_int("item_id") or None
    name = request.form.get("name", "").strip()
    category = request.form.get("category", "").strip()
    unit = request.form.get("unit", "").strip() or "pcs"
    supplier = request.form.get("supplier", "").strip()
    stock = form_int("stock", -1)
    reorder_level = form_int("reorder_level", -1)
    unit_cost = form_money("unit_cost")

    if not name or not category:
        flash("Item name and category are required.", "danger")
    elif len(name) > 100 or len(category) > 50 or len(unit) > 20 or len(supplier) > 100:
        flash("One of the fields is too long.", "danger")
    elif stock < 0 or reorder_level < 0 or unit_cost is None or unit_cost < 0:
        flash("Stock, reorder level and unit cost must be numbers of 0 or more.", "danger")
    else:
        params = (name, category, unit, stock, reorder_level, unit_cost, supplier or None)
        try:
            if item_id:
                execute(
                    """UPDATE inventory_items
                       SET item_name = %s, item_category = %s, unit = %s, stock_qty = %s,
                           reorder_level = %s, unit_cost = %s, supplier_name = %s
                       WHERE item_id = %s""",
                    params + (item_id,),
                )
                flash(f"{name} updated.", "success")
            else:
                execute(
                    """INSERT INTO inventory_items
                           (item_name, item_category, unit, stock_qty, reorder_level, unit_cost, supplier_name)
                       VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                    params,
                )
                flash(f"{name} added.", "success")
        except mysql.connector.Error as err:
            if err.errno == ER_DUP_ENTRY:
                flash(f"An item called \"{name}\" already exists. Update that item instead.", "danger")
            elif err.errno == ER_CHECK_VIOLATED:
                flash("Stock, reorder level and unit cost cannot be negative.", "danger")
            else:
                raise
    return redirect(url_for("inventory.list_items"))
