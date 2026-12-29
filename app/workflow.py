"""One client after another, from the inputs to a checked claim form."""
import time

from app import calculation, checks, claim_pdf, documents
from app.amounts import czech_amount
from app.session import WindowClosed
from app.sources import SourceError, read_loan, read_register

CONTINUE = "Type 'c' to continue anyway, or 's' to stop:"


def continue_despite(session, title, problems):
    """True when there is no problem or the operator accepts them."""
    if not problems:
        return True
    session.say("section", title)
    for problem in problems:
        session.say("warn", problem)
    return session.choose(CONTINUE, "c", "s") == "c"


def read_inputs(session, inbox):
    session.emit("step", name="inputs")
    session.say("section", "waiting for required inputs")
    while True:
        try:
            loan, case = read_loan(inbox / "loan_export.json"), read_register(inbox / "register.html")
        except SourceError as error:
            session.say("error", str(error))
            if session.choose("Try to read the inputs again? (y/n):", "y", "n") == "n":
                return None
        else:
            session.say("ok", f"Loan export read for contract {loan.contract}")
            session.say("ok", f"Register page read for case {case.number}")
            return loan, case


def same_person(session, loan, case):
    session.emit("step", name="identity")
    if loan.born != case.born:
        session.say("error", "The birth dates in the export and in the register differ. This is another person.")
        return False
    names = [] if checks.name_key(loan.name) == checks.name_key(case.name) else [
        f"The export says {loan.name}, the register says {case.name}."]
    if not continue_despite(session, "names do not match", names):
        return False
    session.say("ok", "Client identity check passed")
    return continue_despite(session, "dates and amounts to check", checks.date_problems(loan, case))


def documents_ready(session, folder, loan):
    session.emit("step", name="documents")
    session.say("section", "documents")
    session.say("info", f"Add missing files to {folder.name}; the list below updates itself.")
    while session.choose("Are all documents ready? (y/n):", "y", "n") == "n":
        pass
    found = documents.scan(folder, loan)
    if found is None:
        session.say("error", "The case folder is gone.")
        return None
    missing = [f"{label} is missing." for label, path in found if path is None]
    if not continue_despite(session, "some documents are missing", missing):
        return None
    attachments = [(label, path) for label, path in found if path is not None]
    contract = dict(attachments).get(documents.CONTRACT)
    if contract is not None:
        result = checks.check_contract(contract, loan)
        session.emit("checks", result=result)
        if not continue_despite(session, "contract does not confirm the export", checks.contract_problems(result)):
            return None
    if sum(path.stat().st_size for _, path in attachments) > documents.LIMIT_MB * 1024 * 1024:
        session.say("error", f"The attachments are larger than {documents.LIMIT_MB} MB.")
        return None
    return attachments


def run_client(session, inbox, output):
    """The finished claim form, or None when the client was stopped."""
    session.emit("reset")
    inputs = read_inputs(session, inbox)
    if inputs is None:
        return None
    loan, case = inputs
    started = time.monotonic()
    session.emit("case", loan=loan, case=case)
    if not same_person(session, loan, case):
        return None

    session.emit("step", name="calculation")
    claim = calculation.calculate(loan, case.opened)
    session.emit("claim", claim=claim)
    session.say("section", "calculation")
    session.say("info", f"Interest for {claim.interest_days} days, {len(loan.missed)} missed instalments")
    session.say("ok", f"Total claim {czech_amount(claim.total)} Kč")

    session.emit("step", name="case folder")
    folder = documents.open_case_folder(output, case.name, inbox / "documents")
    session.emit("case_folder", path=folder)
    attachments = documents_ready(session, folder, loan)
    if attachments is None:
        return None

    session.emit("step", name="claim form")
    session.say("section", "claim form")
    session.say("step", f"Writing the form and {len(attachments)} attachments...")
    path, problems = claim_pdf.produce(folder, claim_pdf.form_sections(loan, case, claim, attachments), attachments)
    if problems:
        for problem in problems:
            session.say("error", problem)
        session.say("error", f"Do not send {path.name}.")
        return None
    session.say("info", "Saved. Printed values and attachments were read back and compared.")
    session.say("ok", f"Claim form finished and verified: {path.name}")
    session.say("info", f"This client took {time.monotonic() - started:.0f} s.")
    return path


def run(session, inbox, output):
    try:
        while True:
            if run_client(session, inbox, output) is None:
                session.say("warn", "Stopped. No claim form was finished for this client.")
            if session.choose("Start new client? (y/n):", "y", "n") == "n":
                break
    except WindowClosed:
        pass
    except Exception as error:  # shown in the window instead of ending the thread without a word
        session.say("error", f"The workflow ended: {error!r}")
    finally:
        session.events.put(("finished",))
