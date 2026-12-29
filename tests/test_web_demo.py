"""The browser demo in docs/ must give the same results as the Python code. Skipped without Node.js."""
import json
import random
import shutil
import subprocess
import unittest
from datetime import date, timedelta
from pathlib import Path

from app import checks
from app.amounts import czech_amount
from app.calculation import calculate
from app.sources import read_loan, read_register

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = """
const cases = JSON.parse(require("fs").readFileSync(0, "utf8"));
console.log(JSON.stringify(cases.map(([loan, opened]) => {
  const claim = calculate(loan, opened);
  return [["principal", "interest", "statutory", "fee", "total"].map(key => czechAmount(claim[key])), claim.interestDays, dateProblems(loan, opened)];
})));
"""


@unittest.skipUnless(shutil.which("node"), "needs Node.js")
class WebDemo(unittest.TestCase):
    def test_same_results_as_python(self):
        page = (ROOT / "docs/index.html").read_text("utf-8")
        logic = page.split('<script id="logic">')[1].split("</script>")[0]
        demo = json.loads((ROOT / "demo/inbox/loan_export.json").read_text("utf-8"))
        pick = random.Random(1)

        def money(top):
            return f"{pick.randrange(1, top)}.{pick.randrange(100):02}"

        def dated(count):
            return [{"date": str(date(2024, 1, 1) + timedelta(pick.randrange(900))), "amount": money(9000)} for _ in range(count)]

        cases = [(demo, "2026-02-02")] + [
            (demo | {"principal": money(90000), "rate": money(40), "payments": dated(pick.randrange(5)),
                     "missed": dated(pick.randrange(6)), "reminders": pick.randrange(9)},
             str(date(2025, 1, 1) + timedelta(pick.randrange(700)))) for _ in range(300)]
        result = subprocess.run(["node", "-e", logic + SCRIPT], input=json.dumps(cases),
                                capture_output=True, text=True, check=True, timeout=30)
        register = read_register(ROOT / "demo/inbox/register.html")
        for (raw, opened), web in zip(cases, json.loads(result.stdout), strict=True):
            loan, opened = self.read(raw), date.fromisoformat(opened)
            claim = calculate(loan, opened)
            case = type(register)(**{**vars(register), "opened": opened})
            self.assertEqual(web, [[czech_amount(value) for value in (claim.principal, claim.interest, claim.statutory, claim.fee, claim.total)],
                                   claim.interest_days, checks.date_problems(loan, case)])

    def read(self, raw):
        class Source:
            name = "test"

            @staticmethod
            def read_text(encoding):
                return json.dumps(raw)
        return read_loan(Source)


if __name__ == "__main__":
    unittest.main()
