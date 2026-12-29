"""Looks at the case folder every second on its own thread, so a slow disk never holds up the window."""
import threading
from dataclasses import dataclass

from app import checks, documents


@dataclass
class Scan:
    rows: list | None  # [(name, file name or None, size)]; None: no folder
    checks: dict | None = None  # a new contract check, when the contract appeared or changed


class Poller:
    def __init__(self, folder, loan, events, interval):
        self.folder, self.loan, self.events, self.interval = folder, loan, events, interval
        self._stop = threading.Event()
        self._contract = None

    def start(self):
        threading.Thread(target=self._run, name="document-check", daemon=True).start()

    def stop(self):
        self._stop.set()

    def _run(self):
        while not self._stop.is_set():
            try:
                self.events.put(("scan", self, self.scan()))
            except OSError:
                pass  # a file vanished during the look; the next one is a second away
            self._stop.wait(self.interval)

    def scan(self):
        found = documents.scan(self.folder, self.loan)
        if found is None:
            return Scan(None)
        contract, result = dict(found).get(documents.CONTRACT), None
        if contract is not None:
            info = contract.stat()
            version = (contract, info.st_size, info.st_mtime_ns)
            if version != self._contract:
                self._contract, result = version, checks.check_contract(contract, self.loan)
        return Scan([(label, path and path.name, path and path.stat().st_size) for label, path in found], result)
