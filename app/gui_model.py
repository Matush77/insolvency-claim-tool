"""What the desktop window shows, without any GUI toolkit: the gui package only puts this on screen.

A tag names a style the window defines (dim, faint, hi, num, ok, bad, warn, head, accent, path).
"""
from dataclasses import dataclass

from app.amounts import czech_amount, czech_date
from app.session import STEPS

NOW_LINES = 14
SHOWN_PAYMENTS = 4
VERDICTS = {"match": ("√", "ok"), "differs": ("×", "bad"), "missing": ("×", "bad")}
CONSOLE_STYLES = {"ok": ("√", "ok", "text"), "step": ("›", "head", "hi"), "info": ("·", "dim", "text")}
ATTENTION_KINDS = {"warn": ("!", "warn"), "error": ("×", "bad")}


# ------------------------------------------------------------------ the case's facts

def case_header(loan, case):
    return {"name": case.name, "client_id": loan.client_id, "signed": czech_date(loan.signed),
            "insolvency": czech_date(case.opened)}


def case_rows(loan, case):
    """(label, value, does a click copy it) for the "case" panel."""
    return [("contract", loan.contract, True), ("case", case.number, False), ("bank account", loan.account, True),
            ("paid so far", czech_amount(sum(value for _, value in loan.payments)), False)]


def payment_rows(loan):
    """(date, amount) of the newest payments, for the "last payments" panel."""
    return [(czech_date(paid), czech_amount(value)) for paid, value in reversed(loan.payments[-SHOWN_PAYMENTS:])]


def claim_rows(claim):
    return [(label, czech_amount(getattr(claim, label))) for label in ("principal", "interest", "statutory", "fee", "total")]


def check_rows(checks):
    """(label, contract, export, mark, tag) for the "contract vs export" panel; export None: one value for both columns."""
    verdict, account = checks["account"]
    return [("account", account, None, *VERDICTS[verdict])] + [
        (label, czech_amount(contract), czech_amount(export), *VERDICTS[result])
        for label, contract, export, result in checks["rows"]]


def step_view(name):
    """(current step, its position, what comes next) for the mode line."""
    steps = STEPS
    index = steps.index(name) if name in steps else 0
    rest = steps[index + 1:]
    return name, f"{index + 1}/{len(steps)}", ("next: " + " › ".join(rest)) if rest else ""


# ------------------------------------------------------------------ live documents

@dataclass(frozen=True)
class DocumentsView:
    note: tuple | None = None  # (text, tag) instead of rows: no list to show
    size_note: str = ""
    size_tag: str = "faint"
    count: str = ""
    count_tag: str = "faint"
    rows: tuple = ()  # (mark, mark tag, name, name tag, detail, detail tag, size)


def human_size(size):
    if size is None:
        return ""
    return f"{size / 1024:.0f} KB" if size < 1024 * 1024 else f"{size / 1024 / 1024:.1f} MB"


def documents_view(scanned, limit_mb):
    """scanned: [(name, file or None, size)], or None when the folder is gone."""
    if scanned is None:
        return DocumentsView(note=("case folder not found", "bad"))
    total_mb = sum(size or 0 for _, _, size in scanned) / 1024 / 1024
    present = sum(file is not None for _, file, _ in scanned)
    rows = tuple(("√", "ok", name, "text", file, "dim", human_size(size)) if file else
                 ("×", "bad", name, "hi", "missing", "bad", "") for name, file, size in scanned)
    return DocumentsView(size_note=f"{total_mb:.1f}/{limit_mb} MB", size_tag="bad" if total_mb >= limit_mb else "faint",
                         count=f"{present}/{len(scanned)}", count_tag="ok" if present == len(scanned) else "bad", rows=rows)


# ------------------------------------------------------------------ what the workflow says

class Activity:
    """What the workflow has said, sorted for the window: what needs attention stays until the next client;
    "now" is only the current section's newest lines, the context of the question being asked."""

    def __init__(self):
        self.clear()

    def clear(self):
        self.section = ""
        self.now = []  # (mark, mark tag, text, text tag)
        self.attention = []  # the same

    def add(self, kind, value):
        if kind == "section":
            self.section, self.now = value, []
        elif kind in ATTENTION_KINDS:
            mark, tag = ATTENTION_KINDS[kind]
            if not self.attention or self.attention[-1][2] != value:
                self.attention.append((mark, tag, value, tag))
        else:
            mark, mark_tag, tag = CONSOLE_STYLES[kind]
            self.now = (self.now + [(mark, mark_tag, value, tag)])[-NOW_LINES:]


# ------------------------------------------------------------------ command line

def close_question(worker_alive, client_name=""):
    """The confirmation after × or Alt+F4: a title line, then what closing means."""
    if worker_alive:
        detail = f"the workflow{' for ' + client_name if client_name else ''} stops"
    else:
        detail = "the workflow has finished"
    return f"close the app?\n{detail}."


class CommandHistory:
    """Earlier answers, recalled with Up / Down."""

    def __init__(self):
        self.items = []
        self.position = 0

    def add(self, answer):
        if answer and (not self.items or self.items[-1] != answer):
            self.items.append(answer)
        self.position = len(self.items)

    def recall(self, step):
        """The text for the command line; "" past the newest answer, None without any history."""
        if not self.items:
            return None
        self.position = max(0, min(len(self.items), self.position + step))
        return self.items[self.position] if self.position < len(self.items) else ""
