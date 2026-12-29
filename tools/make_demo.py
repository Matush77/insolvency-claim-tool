"""Rebuilds the made-up inputs in demo/inbox."""
import json
from pathlib import Path

import cairo

INBOX = Path(__file__).resolve().parents[1] / "demo/inbox"
LOAN = {
    "client_id": "100300", "name": "Petr Testovací", "born": "1988-02-29", "contract": "700200", "signed": "2025-03-10",
    "account": "000000-1000200/9999", "limit": "40000.00", "instalment": "1850.00", "rate": "12.00", "principal": "31500.00",
    "payments": [{"date": f"2025-{month:02}-15", "amount": "1850.00"} for month in range(4, 10)],
    "missed": [{"date": due, "amount": "1850.00"} for due in ("2025-10-15", "2025-11-15", "2025-12-15", "2026-01-15")],
    "reminders": 3}
REGISTER = {"Spisová značka": "KSVZ 00 INS 1024 / 2026", "Soud": "Krajský soud ve Vzorově", "Dlužník": "Petr Testovací",
            "Datum narození": "1988-02-29", "Bydliště": "Smyšlená 25, 000 00 Vzorov", "Zahájeno": "2026-02-02"}
DOCUMENTS = {
    "smlouva_700200": ["Smlouva o úvěru č. 700200", "Číslo účtu: 000000-1000200/9999", "Úvěrový limit: 40 000,00 Kč",
                       "Měsíční splátka: 1 850,00 Kč", "Roční sazba: 12,00 %"],
    "platby": ["Přehled plateb", *(f"15. {month}. 2025: 1 850,00 Kč" for month in range(4, 10))],
    "doklad": ["Doklad totožnosti", "Petr Testovací, 29. 2. 1988"],
    "upominky": ["Upomínky", "20. 10. 2025", "20. 11. 2025", "20. 12. 2025"],
    "plna-moc": ["Plná moc", "Ukázka bez podpisu"]}


def write_pdf(path, lines):
    surface = cairo.PDFSurface(str(path), 595, 842)
    context = cairo.Context(surface)
    context.select_font_face("sans-serif")
    for number, line in enumerate([*lines, "", "Smyšlený dokument pro ukázku programu."]):
        context.set_font_size(12 if number else 18)
        context.move_to(50, 80 + 24 * number)
        context.show_text(line)
    surface.finish()


(INBOX / "loan_export.json").write_text(json.dumps(LOAN, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
rows = "\n".join(f"  <tr><th>{label}</th><td>{value}</td></tr>" for label, value in REGISTER.items())
(INBOX / "register.html").write_text(
    f'<!DOCTYPE html>\n<html lang="cs">\n<head><meta charset="utf-8"><title>Ukázkový rejstřík</title></head>\n<body>\n'
    f"<h1>Ukázkový insolvenční rejstřík</h1>\n<table>\n{rows}\n</table>\n</body>\n</html>\n", encoding="utf-8")
for name, lines in DOCUMENTS.items():
    write_pdf(INBOX / f"documents/{name}.pdf", lines)
