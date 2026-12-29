"""How the workflow talks to the window. No GTK here, so it is tested without a display.

Everything goes into one queue in the order it happens, so a question never appears before the
output that led to it:

    ("console", kind, value)   a line: section, info, ok, warn, error, step
    ("event", name, payload)   reset, step, case, claim, checks, case_folder
    ("prompt", question)       the workflow is waiting for an answer
    ("scan", poller, scan)     a look at the case folder (watcher.py)
    ("finished",)              the workflow ended
"""
import queue

STEPS = ("inputs", "identity", "calculation", "case folder", "documents", "claim form")
_CLOSED = object()


class WindowClosed(Exception):
    pass


class Session:
    def __init__(self):
        self.events = queue.Queue()
        self._answers = queue.Queue()

    def say(self, kind, value):
        self.events.put(("console", kind, value))

    def emit(self, event, **payload):
        self.events.put(("event", event, payload))

    def ask(self, question):
        self.events.put(("prompt", question))
        answer = self._answers.get()
        if answer is _CLOSED:
            raise WindowClosed
        return answer

    def choose(self, question, *answers):
        """Asks until one of the answers is typed, so a stray Enter never decides anything."""
        while True:
            answer = self.ask(question).strip().lower()
            if answer in answers:
                return answer
            self.say("warn", f"Please answer with {' or '.join(repr(value) for value in answers)}.")

    def answer(self, text):
        self._answers.put(text)

    def close(self):
        """Frees a workflow that is waiting for an answer."""
        self._answers.put(_CLOSED)
