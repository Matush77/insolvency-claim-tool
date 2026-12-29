"""The claim. Only calculates: no questions, no output, no files.

These rules are made up for the demo. They are not any lender's method and not legal advice:
  - interest runs on the principal at the contract's yearly rate, from the last payment to the insolvency start,
  - default interest is a flat 10 % a year on every missed instalment, from its own due date,
  - each reminder costs 100 Kč, at most 5 are claimed.
"""
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

DEFAULT_RATE = Decimal(10)
REMINDER_COST, MAX_REMINDERS = Decimal(100), 5


@dataclass(frozen=True)
class Claim:
    principal: Decimal
    interest: Decimal
    interest_days: int
    statutory: Decimal
    fee: Decimal

    @property
    def total(self):
        return self.principal + self.interest + self.statutory + self.fee


def yearly(base, rate, days):
    """Simple interest for a number of days, not rounded."""
    return base * rate * days / Decimal(36500)


def cents(value):
    return value.quantize(Decimal("0.01"), ROUND_HALF_UP)


def calculate(loan, opened):
    since = loan.payments[-1][0] if loan.payments else loan.signed
    days = max(0, (opened - since).days)
    statutory = sum((yearly(value, DEFAULT_RATE, max(0, (opened - due).days)) for due, value in loan.missed), Decimal(0))
    return Claim(loan.principal, cents(yearly(loan.principal, loan.rate, days)), days, cents(statutory),
                 REMINDER_COST * min(loan.reminders, MAX_REMINDERS))
