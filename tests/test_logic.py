import json
import shutil
import tempfile
import threading
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest import mock

from pypdf import PdfReader

from app import checks, claim_pdf, documents, gui_model, workflow
from app.calculation import calculate
from app.session import Session, WindowClosed
from app.sources import SourceError, read_loan, read_register
from app.watcher import Poller

DEMO = Path(__file__).resolve().parents[1] / "demo/inbox"


class Folder(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.inbox, self.output = Path(temporary.name, "inbox"), Path(temporary.name, "out")
        shutil.copytree(DEMO, self.inbox)

    def change_loan(self, **changes):
        path = self.inbox / "loan_export.json"
        path.write_text(json.dumps(json.loads(path.read_text("utf-8")) | changes), encoding="utf-8")

    def loan(self):
        return read_loan(self.inbox / "loan_export.json")

    def case(self):
        return read_register(self.inbox / "register.html")


class Sources(Folder):
    def test_unclear_values_are_refused(self):
        for changes in ({"principal": 31500.0}, {"principal": "31 500"}, {"principal": "31,500"}, {"principal": "-1.00"},
                        {"born": "29.2.1988"}, {"reminders": -1}, {"reminders": "3"}, {"payments": [{}]}):
            self.change_loan(**changes)
            with self.subTest(changes), self.assertRaises(SourceError):
                self.loan()
            shutil.copy2(DEMO / "loan_export.json", self.inbox)

    def test_register_page_with_a_gap_or_two_debtors_is_refused(self):
        page = self.inbox / "register.html"
        text = page.read_text("utf-8")
        for changed in (text.replace("2026-02-02", ""), text.replace("</table>", "<tr><th>Dlužník</th><td>X</td></tr></table>")):
            page.write_text(changed, encoding="utf-8")
            with self.assertRaises(SourceError):
                self.case()


class Calculation(Folder):
    def test_demo_by_hand(self):
        claim = calculate(self.loan(), date(2026, 2, 2))
        # 15. 9. 2025 -> 2. 2. 2026 = 140 days: 31500 * 12 % * 140 / 365 = 1449.863
        # missed instalments: 110 + 79 + 49 + 18 = 256 days: 1850 * 10 % * 256 / 365 = 129.753
        self.assertEqual((claim.interest_days, claim.interest, claim.statutory, claim.fee),
                         (140, Decimal("1449.86"), Decimal("129.75"), Decimal(300)))
        self.assertEqual(claim.total, Decimal("33379.61"))

    def test_without_payments_interest_runs_from_signing(self):
        self.change_loan(payments=[], missed=[], reminders=9)
        claim = calculate(self.loan(), date(2025, 3, 20))
        self.assertEqual((claim.interest_days, claim.statutory, claim.fee), (10, Decimal(0), Decimal(500)))

    def test_nothing_accrues_after_the_insolvency_start(self):
        claim = calculate(self.loan(), date(2025, 9, 1))
        self.assertEqual((claim.interest, claim.statutory), (Decimal(0), Decimal(0)))


class Checks(Folder):
    def test_names(self):
        self.assertEqual(checks.name_key("UKÁZKOVÁ Jana"), checks.name_key("Jana Ukazkova"))

    def test_contract(self):
        contract = DEMO / "documents/smlouva_700200.pdf"
        self.assertEqual(checks.contract_problems(checks.check_contract(contract, self.loan())), [])
        self.change_loan(limit="50000.00", account="1/9999")
        self.assertEqual(checks.contract_problems(checks.check_contract(contract, self.loan())),
                         ["The contract's account differs from the export.", "The contract's limit differs from the export."])
        self.assertEqual(len(checks.contract_problems(checks.check_contract(DEMO / "register.html", self.loan()))), 4)

    def test_dates(self):
        self.assertEqual(checks.date_problems(self.loan(), self.case()), [])
        self.change_loan(signed="2026-03-01", principal="99999.00")
        self.assertEqual(len(checks.date_problems(self.loan(), self.case())), 3)


class Documents(Folder):
    def test_reminders_are_needed_only_when_claimed(self):
        self.assertEqual(len(documents.required(self.loan())), 5)
        self.change_loan(reminders=0)
        self.assertEqual(len(documents.required(self.loan())), 4)

    def test_file_names_with_accents_and_spaces_are_recognised(self):
        source = self.inbox / "documents"
        (source / "plna-moc.pdf").rename(source / "Plná moc podepsaná.pdf")
        self.assertEqual(dict(documents.scan(source, self.loan()))["Plná moc"].name, "Plná moc podepsaná.pdf")

    def test_folder_keeps_files_and_cannot_leave_the_output(self):
        folder = documents.open_case_folder(self.output, "../Petr Testovací", self.inbox / "documents")
        self.assertEqual(folder, self.output / "Testovací Petr")
        (folder / "platby.pdf").write_bytes(b"mine")
        documents.open_case_folder(self.output, "Petr Testovací", self.inbox / "documents")
        self.assertEqual((folder / "platby.pdf").read_bytes(), b"mine")

    def test_poller_checks_a_contract_once_per_change(self):
        poller = Poller(self.inbox / "documents", self.loan(), None, 1)
        self.assertIsNotNone(poller.scan().checks)
        self.assertIsNone(poller.scan().checks)
        self.assertIsNone(Poller(self.output, self.loan(), None, 1).scan().rows)


class ClaimPdf(Folder):
    def setUp(self):
        super().setUp()
        loan, case = self.loan(), self.case()
        self.attachments = documents.scan(self.inbox / "documents", loan)
        self.sections = claim_pdf.form_sections(loan, case, calculate(loan, case.opened), self.attachments)

    def test_correct_file_passes_and_a_changed_one_does_not(self):
        path, problems = claim_pdf.produce(self.inbox, self.sections, self.attachments)
        self.assertEqual((path.name, problems), ("Přihláška pohledávky.pdf", []))
        self.sections[1][1][0] = ("Jméno a příjmení", "Někdo Jiný")
        self.attachments[0][1].write_bytes(b"changed")
        self.assertEqual(len(claim_pdf.verify_claim(path, self.sections, self.attachments)), 2)
        self.assertEqual(len(claim_pdf.verify_claim(path, self.sections[:1], self.attachments[1:])), 1)

    def test_damaged_file(self):
        (self.inbox / "x.pdf").write_bytes(b"%PDF-1.7")
        self.assertIn("cannot be read", claim_pdf.verify_claim(self.inbox / "x.pdf", self.sections, [])[0])

    def test_rejected_file_never_gets_the_final_name(self):
        with mock.patch.object(claim_pdf, "verify_claim", return_value=["wrong"]):
            path, _ = claim_pdf.produce(self.inbox, self.sections, self.attachments)
        self.assertEqual(path.name, "CHYBNÉ - neodesílat.pdf")
        self.assertFalse((self.inbox / "Přihláška pohledávky.pdf").exists())


class Script(Session):
    """Answers questions from a list."""

    def __init__(self, *answers):
        super().__init__()
        self.answers, self.questions = list(answers), []

    def ask(self, question):
        self.questions.append(question)
        return self.answers.pop(0)

    def said(self, kind):
        return [event[2] for event in self.events.queue if event[:2] == ("console", kind)]


class Workflow(Folder):
    def test_whole_client(self):
        session = Script("", "y")  # a stray Enter does not count as an answer
        path = workflow.run_client(session, self.inbox, self.output)
        self.assertEqual(path, self.output / "Testovací Petr/Přihláška pohledávky.pdf")
        self.assertEqual(len(PdfReader(path).attachments), 5)
        self.assertEqual(len(session.said("warn")), 1)

    def test_other_birth_date_stops_at_once(self):
        self.change_loan(born="1988-02-28")
        session = Script()
        self.assertIsNone(workflow.run_client(session, self.inbox, self.output))
        self.assertFalse(self.output.exists())

    def test_missing_document_needs_a_decision(self):
        (self.inbox / "documents/plna-moc.pdf").unlink()
        self.assertIsNone(workflow.run_client(Script("y", "s"), self.inbox, self.output))
        path = workflow.run_client(Script("y", "c"), self.inbox, self.output)
        self.assertEqual(len(PdfReader(path).attachments), 4)

    def test_inputs_can_be_fixed_and_read_again(self):
        (self.inbox / "register.html").unlink()
        self.assertIsNone(workflow.run_client(Script("n"), self.inbox, self.output))

    def test_closing_the_window_frees_a_waiting_question(self):
        session = Session()
        thread = threading.Thread(target=workflow.run, args=(session, self.inbox, self.output))
        thread.start()
        session.close()
        thread.join(10)
        self.assertFalse(thread.is_alive())
        self.assertEqual(list(session.events.queue)[-1], ("finished",))
        self.assertRaises(WindowClosed, lambda: (session.close(), session.ask("?")))


class Model(unittest.TestCase):
    def test_attention_stays_when_the_section_changes(self):
        activity = gui_model.Activity()
        for kind, value in (("warn", "a"), ("warn", "a"), ("info", "b"), ("section", "next")):
            activity.add(kind, value)
        self.assertEqual((len(activity.attention), activity.now, activity.section), (1, [], "next"))

    def test_documents(self):
        view = gui_model.documents_view([("A", "a.pdf", 2048), ("B", None, None)], 10)
        self.assertEqual((view.count, view.count_tag, view.rows[0][-1], view.rows[1][4]), ("1/2", "bad", "2 KB", "missing"))


if __name__ == "__main__":
    unittest.main()
