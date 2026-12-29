"""Draws the claim form, embeds the attachments, and reads the saved file back to check it."""
import hashlib
import io
import os
import re

import cairo
from pypdf import PdfReader, PdfWriter
from pypdf.errors import PyPdfError

from app.amounts import czech_amount, czech_date

WIDTH, HEIGHT, LEFT, RIGHT = 595, 842, 40, 555
CREDITOR = "Vzorová úvěrová s.r.o., Ukázková 1, 000 00 Vzorov"


def form_sections(loan, case, claim, attachments):
    return [
        ("I. Soud a spisová značka", [("Soud", case.court), ("Spisová značka", case.number),
                                      ("Zahájení řízení", czech_date(case.opened))]),
        ("II. Dlužník", [("Jméno a příjmení", case.name), ("Datum narození", czech_date(case.born)),
                         ("Bydliště", case.address)]),
        ("III. Věřitel", [("Název a sídlo", CREDITOR), ("Číslo smlouvy", loan.contract)]),
        ("IV. Pohledávka", [("Jistina", f"{czech_amount(claim.principal)} Kč"),
                            (f"Úrok za {claim.interest_days} dní", f"{czech_amount(claim.interest)} Kč"),
                            ("Úrok z prodlení", f"{czech_amount(claim.statutory)} Kč"),
                            ("Náklady na upomínky", f"{czech_amount(claim.fee)} Kč"),
                            ("Celkem", f"{czech_amount(claim.total)} Kč")]),
        ("V. Přílohy", [(f"Příloha {number}", label) for number, (label, _) in enumerate(attachments, 1)]),
    ]


def draw_form(sections):
    buffer = io.BytesIO()
    surface = cairo.PDFSurface(buffer, WIDTH, HEIGHT)
    context = cairo.Context(surface)

    def text(x, y, value, size=10, bold=False, room=RIGHT - LEFT):
        context.select_font_face("sans-serif", cairo.FONT_SLANT_NORMAL,
                                 cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
        context.set_font_size(size)
        size *= min(1, room / max(context.text_extents(value).x_advance, 1))  # a long value gets smaller, never cut
        context.set_font_size(size)
        context.set_source_rgb(0.1, 0.1, 0.15)
        context.move_to(x, y)
        context.show_text(value)

    def box(x, y, width, height, color):
        context.set_source_rgb(*color)
        context.rectangle(x, y, width, height)
        context.fill()

    box(LEFT, 40, RIGHT - LEFT, 34, (0.70, 0.77, 0.85))
    text(LEFT + 12, 62, "Přihláška pohledávky", 15, True)
    text(LEFT, 90, "Ukázkový dokument. Nejde o úřední formulář a všechny údaje jsou smyšlené.", 8)
    y = 104
    for title, rows in sections:
        box(LEFT, y, RIGHT - LEFT, 20, (0.90, 0.92, 0.94))
        text(LEFT + 6, y + 14, title, 10, True)
        y += 26
        for label, value in rows:
            box(LEFT + 150, y, RIGHT - LEFT - 150, 18, (0.87, 0.90, 1.0))
            text(LEFT + 6, y + 13, label, 9, room=140)
            text(LEFT + 156, y + 13, value, 10, label == "Celkem", RIGHT - LEFT - 162)
            y += 22
        y += 8
    surface.finish()
    return buffer.getvalue()


def write_claim(target, sections, attachments):
    writer = PdfWriter(clone_from=io.BytesIO(draw_form(sections)))
    for label, path in attachments:
        writer.add_attachment(f"{label}.pdf", path.read_bytes())
    with target.open("wb") as file:
        writer.write(file)


def _squeezed(text):
    return re.sub(r"\s", "", text)


def verify_claim(path, sections, attachments):
    """What is wrong with the saved file; [] when it holds exactly what was meant to be written."""
    try:
        reader = PdfReader(path)
        printed = _squeezed("".join(page.extract_text() for page in reader.pages))
        embedded = {name: [hashlib.sha256(data).hexdigest() for data in versions]
                    for name, versions in reader.attachments.items()}
    except (PyPdfError, OSError, KeyError, ValueError) as error:
        return [f"The saved file cannot be read: {error}"]
    problems = [f"{label} is not printed as {value!r}." for _, rows in sections for label, value in rows
                if _squeezed(label + value) not in printed]
    wanted = {f"{label}.pdf": [hashlib.sha256(source.read_bytes()).hexdigest()] for label, source in attachments}
    problems += [f"Attachment {name} is missing or damaged." for name in wanted if embedded.get(name) != wanted[name]]
    return problems + [f"Attachment {name} does not belong here." for name in embedded.keys() - wanted.keys()]


def produce(folder, sections, attachments):
    """Returns (path, problems). The claim gets its final name only after every check has passed."""
    target, draft = folder / "Přihláška pohledávky.pdf", folder / "claim.tmp"
    rejected = folder / "CHYBNÉ - neodesílat.pdf"
    write_claim(draft, sections, attachments)
    problems = verify_claim(draft, sections, attachments)
    result = rejected if problems else target
    os.replace(draft, result)
    if not problems:
        rejected.unlink(missing_ok=True)
    return result, problems
