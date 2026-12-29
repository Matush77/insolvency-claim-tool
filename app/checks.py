"""Compares the inputs with each other and with the contract."""
import re
import unicodedata
from decimal import Decimal

from pypdf import PdfReader
from pypdf.errors import PyPdfError

_CONTRACT_AMOUNTS = {"limit": r"Úvěrový limit", "instalment": r"Měsíční splátka", "rate": r"Roční sazba"}


def name_key(name):
    """The same for 'UKÁZKOVÁ Jana' and 'Jana Ukazkova'."""
    plain = unicodedata.normalize("NFKD", name)
    return sorted("".join(char for char in plain if not unicodedata.combining(char)).casefold().split())


def date_problems(loan, case):
    problems = []
    if loan.signed >= case.opened:
        problems.append("The contract was signed after the insolvency start.")
    if any(paid < loan.signed for paid, _ in loan.payments):
        problems.append("A payment is older than the contract.")
    if any(paid > case.opened for paid, _ in loan.payments):
        problems.append("A payment is newer than the insolvency start.")
    if any(due > case.opened for due, _ in loan.missed):
        problems.append("A missed instalment was not due before the insolvency start.")
    if loan.principal > loan.limit:
        problems.append("The principal is higher than the credit limit.")
    return problems


def check_contract(path, loan):
    """{"account": (verdict, text), "rows": [(label, contract, export, verdict)]}; a value not found is None."""
    try:
        text = "\n".join(page.extract_text() for page in PdfReader(path).pages)
    except (PyPdfError, OSError, ValueError, KeyError):
        text = ""
    account = re.search(r"Číslo účtu:\s*(\S+)", text)
    rows = []
    for label, caption in _CONTRACT_AMOUNTS.items():
        match = re.search(caption + r":\s*([\d ]+,\d\d)", text)
        found = Decimal(match.group(1).replace(" ", "").replace(",", ".")) if match else None
        exported = getattr(loan, label)
        rows.append((label, found, exported, "missing" if found is None else "match" if found == exported else "differs"))
    if account is None:
        return {"account": ("missing", "not in the contract"), "rows": rows}
    return {"account": ("match" if account.group(1) == loan.account else "differs", account.group(1)), "rows": rows}


def contract_problems(result):
    labels = [("account", result["account"][0])] + [(row[0], row[3]) for row in result["rows"]]
    return [f"The contract's {label} {'was not found' if verdict == 'missing' else 'differs from the export'}."
            for label, verdict in labels if verdict != "match"]
