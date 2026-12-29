"""Reads the two inputs: the loan export (JSON) and the saved page of the demo insolvency register (HTML)."""
import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from html.parser import HTMLParser

from app.amounts import amount, day


class SourceError(Exception):
    """An input that is missing or cannot be used."""


@dataclass(frozen=True)
class Loan:
    client_id: str
    name: str
    born: date
    contract: str
    signed: date
    account: str
    limit: Decimal
    instalment: Decimal
    rate: Decimal  # % a year
    principal: Decimal
    payments: tuple  # (date, amount), oldest first
    missed: tuple  # (due date, amount)
    reminders: int


@dataclass(frozen=True)
class Case:
    number: str
    court: str
    name: str
    born: date
    address: str
    opened: date


def _dated(rows):
    return tuple(sorted((day(row["date"]), amount(row["amount"])) for row in rows))


def read_loan(path):
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        reminders = raw["reminders"]
        if type(reminders) is not int or reminders < 0:
            raise ValueError(f"reminders {reminders!r} must be a whole number")
        return Loan(raw["client_id"], raw["name"], day(raw["born"]), raw["contract"], day(raw["signed"]), raw["account"],
                    amount(raw["limit"]), amount(raw["instalment"]), amount(raw["rate"]), amount(raw["principal"]),
                    _dated(raw["payments"]), _dated(raw["missed"]), reminders)
    except (OSError, KeyError, TypeError, ValueError) as error:
        raise SourceError(f"{path.name}: {error!r}") from error


class _Page(HTMLParser):
    """Collects the page's <th>label</th><td>value</td> pairs."""

    def __init__(self):
        super().__init__()
        self.pairs, self.cell = [], None

    def handle_starttag(self, tag, attrs):
        if tag == "th":
            self.pairs.append(["", ""])
        self.cell = tag if tag in ("th", "td") and self.pairs else self.cell

    def handle_endtag(self, tag):
        self.cell = None if tag == self.cell else self.cell

    def handle_data(self, data):
        if self.cell:
            self.pairs[-1][self.cell == "td"] += data


def read_register(path):
    page = _Page()
    try:
        page.feed(path.read_text(encoding="utf-8"))
        values = {}
        for label, value in page.pairs:
            label, value = " ".join(label.split()), " ".join(value.split())
            if label in values:  # two debtors on one page: never guess which one is meant
                raise ValueError(f"{label!r} is on the page twice")
            values[label] = value
        found = [values.get(label, "") for label in ("Spisová značka", "Soud", "Dlužník", "Datum narození", "Bydliště", "Zahájeno")]
        if not all(found):
            raise ValueError("the page is not complete")
        number, court, name, born, address, opened = found
        return Case(number, court, name, day(born), address, day(opened))
    except (OSError, ValueError) as error:
        raise SourceError(f"{path.name}: {error}") from error
