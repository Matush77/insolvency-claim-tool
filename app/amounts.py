"""Dates and amounts: strict when reading, Czech when writing."""
import re
from datetime import date
from decimal import Decimal


def amount(value):
    """Decimal from text such as "120.50". Anything that could be read two ways is refused."""
    if not isinstance(value, str) or not re.fullmatch(r"\d+(\.\d{1,2})?", value):
        raise ValueError(f'amount {value!r} must be text such as "120.50"')
    return Decimal(value)


def day(value):
    return date.fromisoformat(value)


def czech_amount(value):
    """67890 -> '67 890,00'; None -> '—'"""
    return "—" if value is None else f"{value:,.2f}".replace(",", " ").replace(".", ",")


def czech_date(value):
    return f"{value:%d.%m.%Y}"
