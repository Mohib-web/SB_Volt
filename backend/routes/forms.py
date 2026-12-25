"""routes/forms.py - read typed values from the submitted form (bad input -> default)."""
from datetime import date
from decimal import Decimal, InvalidOperation

from flask import request


def form_int(name, default=0):
    """Whole number, e.g. a quantity or an id."""
    try:
        return int(request.form.get(name, default))
    except (TypeError, ValueError):
        return default


def form_date(name, default=None):
    """A yyyy-mm-dd date from <input type="date">."""
    try:
        return date.fromisoformat(request.form.get(name, ""))
    except ValueError:
        return default


def form_money(name, default=None):
    """A PKR amount with at most 2 decimals, e.g. '4500' or '4500.50'."""
    try:
        value = Decimal(request.form.get(name, "").strip())
    except (InvalidOperation, AttributeError):
        return default
    if not value.is_finite() or value != value.quantize(Decimal("0.01")) or abs(value) >= Decimal("1e10"):
        return default
    return value
