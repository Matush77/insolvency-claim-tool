"""The case folder: which documents a claim needs and which of them are there. The list is made up for the demo."""
import re
import shutil
import unicodedata

LIMIT_MB = 10
CONTRACT = "Smlouva o úvěru"
# (name on the form, how the file name starts)
KINDS = ((CONTRACT, "smlouva"), ("Přehled plateb", "platby"), ("Doklad totožnosti", "doklad"),
         ("Upomínky", "upominky"), ("Plná moc", "plna-moc"))


def required(loan):
    return [kind for kind in KINDS if kind[0] != "Upomínky" or loan.reminders]


def _plain(name):
    text = unicodedata.normalize("NFKD", name)
    return re.sub(r"[\s_]+", "-", "".join(char for char in text if not unicodedata.combining(char)).lower())


def scan(folder, loan):
    """[(name on the form, file or None)] in the form's order; None when the folder is gone."""
    if not folder.is_dir():
        return None
    files = sorted(path for path in folder.glob("*.pdf") if path.is_file())
    return [(label, next((path for path in files if _plain(path.name).startswith(start)), None))
            for label, start in required(loan)]


def folder_name(name):
    words = re.sub(r"[^\w\s-]", " ", name).split()
    return " ".join(words[-1:] + words[:-1]) or "Bez jména"


def open_case_folder(output, name, documents):
    """The client's folder with a copy of every document. A file that is already there is left alone."""
    folder = output / folder_name(name)
    folder.mkdir(parents=True, exist_ok=True)
    for path in sorted(documents.glob("*.pdf")):
        if not (folder / path.name).exists():
            shutil.copy2(path, folder / path.name)
    return folder
