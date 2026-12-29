# Insolvency Claim Tool

A desktop tool for preparing a loan company's claim in insolvency proceedings. It joins the loan data with the insolvency register, calculates the claim, watches the case folder for missing documents, and produces a checked PDF with its attachments.

**The problem:** when a client becomes insolvent, the loan company has to send the court a claim. By hand, that means copying data from two systems, calculating interest, and finding and attaching the right documents.

**The result:** at work, the original tool took me from about 7 to more than 30 claims a day. It takes the loan data from the company's portal and the case from the insolvency register (ISIR), and fills in the real official form.

![The window after a finished claim: case facts, amounts, contract check and documents](docs/window.png)

> **Portfolio version.** I adapted this tool only to show my work: the calculation rules, document list, form, company and all data are made up. It does not show any company's real process. It is not legal advice.

## What it does

1. **Inputs:** reads the loan export (JSON) and a saved page of a made-up insolvency register (HTML).
2. **Identity:** stops when the birth dates differ, asks when the names do.
3. **Calculation:** principal, interest, default interest and reminder costs.
4. **Documents:** creates the case folder and checks it live every second. The contract is compared with the export.
5. **Claim form:** draws the PDF, embeds the attachments, then reads the file back and compares it.

Every question is answered on the `:` line at the bottom of the window.

## The result

Made from the sample client:

![The finished claim form with the court, debtor, creditor, amounts and list of attachments](docs/claim.png)

## Run the desktop app

It runs on Linux (tested on Ubuntu):

```bash
sudo apt install python3-gi gir1.2-gtk-3.0 python3-cairo python3-venv
python3 -m venv --system-site-packages .venv
.venv/bin/pip install pypdf
.venv/bin/python main.py
```

1. The window reads the sample client and calculates the claim by itself.
2. It asks **Are all documents ready?** Type `y` and press Enter.
3. The checked claim form is in `out/Testovací Petr/`. The attachments are embedded in the PDF.
4. Type `n` to finish.

To see the checks at work, press Ctrl+O before step 2 and delete a PDF from the folder. It turns red in the list within a second, and the tool asks before it continues without it.

## Where to look in the code

| File | What it does |
|---|---|
| [`workflow.py`](app/workflow.py) | the whole process from start to end; start here |
| [`sources.py`](app/sources.py) | reads the loan export and the register page |
| [`calculation.py`](app/calculation.py) | calculates the claim |
| [`checks.py`](app/checks.py) | compares names, dates and the contract |
| [`documents.py`](app/documents.py), [`watcher.py`](app/watcher.py) | the case folder and its live check |
| [`claim_pdf.py`](app/claim_pdf.py) | draws the form and checks the saved file |
| [`gui/`](gui) | the window |

## Demo rules

| Part | Rule |
|---|---|
| Interest | contract's yearly rate on the principal, from the last payment to the insolvency start |
| Default interest | 10 % a year on each missed instalment, from its own due date |
| Reminders | 100 Kč each, at most 5 |

## Design decisions

- **The result is checked, not trusted.** A claim gets its final name only after its printed values and the SHA-256 of every attachment match. Otherwise it is saved as `CHYBNÉ - neodesílat.pdf`.
- **No guessing.** Amounts are exact decimals. An unclear number, or a page with two debtors, is refused.
- **A stray Enter decides nothing.** Each decision needs its own letter.
- **Calculation asks nothing and prints nothing.** [`calculation.py`](app/calculation.py) is tested against numbers worked out by hand.
- **The window never blocks.** The workflow and the folder check run on their own threads and report through one ordered queue ([`session.py`](app/session.py)).

## Tests

```bash
.venv/bin/python -m unittest discover -s tests -t . -v
```

One test drives the real window through a whole client. It is skipped without a display.

The bundled font is Ubuntu Sans Mono ([licence](gui/fonts/UBUNTU-FONT-LICENCE.txt)). Built with Claude Code.
