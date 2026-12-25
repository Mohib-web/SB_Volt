"""routes/customers.py - customer list and the Add / Edit form."""
import mysql.connector
import queries
from db import ER_DUP_ENTRY, execute
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from services.security import admin_required

bp = Blueprint("customers", __name__, url_prefix="/admin/customers")


@bp.route("")
@admin_required
def list_customers():
    return render_template("admin/customers.html", customers=queries.list_customers())


@bp.route("/new", methods=["GET", "POST"])
@bp.route("/<int:customer_id>/edit", methods=["GET", "POST"])
@admin_required
def form(customer_id=None):
    customer = queries.get_customer(customer_id) if customer_id else None
    if customer_id and not customer:
        abort(404)
    errors, values = {}, dict(customer or {})

    if request.method == "POST":
        values = {k: request.form.get(k, "").strip() for k in ("name", "phone", "email", "address")}
        if not values["name"]:
            errors["name"] = "Name is required."
        elif len(values["name"]) > 100:
            errors["name"] = "Name can be at most 100 characters."
        if not values["phone"]:
            errors["phone"] = "Phone is required."
        elif len(values["phone"]) > 20:
            errors["phone"] = "Phone can be at most 20 characters."
        if values["email"] and ("@" not in values["email"] or len(values["email"]) > 120):
            errors["email"] = "Enter a valid email address, or leave it empty."
        if not values["address"]:
            errors["address"] = "Address is required."

        if not errors:
            params = (values["name"], values["phone"], values["email"] or None, values["address"])
            try:
                if customer:
                    execute(
                        """UPDATE customers
                           SET customer_name = %s, phone = %s, email = %s, address = %s
                           WHERE customer_id = %s""",
                        params + (customer_id,),
                    )
                    flash(f"Customer {values['name']} updated.", "success")
                else:
                    execute(
                        """INSERT INTO customers (customer_name, phone, email, address)
                           VALUES (%s, %s, %s, %s)""",
                        params,
                    )
                    flash(f"Customer {values['name']} added.", "success")
                return redirect(url_for("customers.list_customers"))
            except mysql.connector.IntegrityError as err:
                # The UNIQUE index uq_customers_phone refused a phone that is already used.
                if err.errno == ER_DUP_ENTRY and "uq_customers_phone" in err.msg:
                    errors["phone"] = "This phone number already belongs to another customer."
                else:
                    raise

    return render_template("admin/customer_form.html", customer=customer, values=values, errors=errors)
