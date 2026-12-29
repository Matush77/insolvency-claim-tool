"""The : line: every question and the answers typed to it."""
from gi.repository import Gdk, Gtk

from app.gui_model import CommandHistory
from gui.panels import GUTTER
from gui.theme import PAD, make_label, tint


class CommandLine:
    def __init__(self, window, is_running, on_answer):
        """on_answer(question, answer) once the operator has answered a question."""
        self.window = window
        self.is_running = is_running
        self.on_answer = on_answer
        self.waiting = False
        self.history = CommandHistory()

        self.box = Gtk.Box(margin_start=PAD - GUTTER, margin_end=PAD, margin_top=10, margin_bottom=14)
        self.colon = make_label(":", "faint", "large", "bold")
        self.colon.set_valign(Gtk.Align.START)
        self.colon.set_size_request(GUTTER, -1)  # hangs left of the text edge, like the panels' marks
        self.question = make_label("", "hi", "large")
        self.question.set_line_wrap(True)  # a long question takes a second line rather than hide its end
        self.question.set_valign(Gtk.Align.START)
        self.entry = Gtk.Entry(width_chars=4, margin_start=10, hexpand=True, has_frame=False, valign=Gtk.Align.START)
        self.entry.get_style_context().add_class("large")
        self.entry.connect("activate", self.submit)
        self.entry.connect("key-press-event", self._on_key)
        self.box.pack_start(self.colon, False, False, 0)
        self.box.pack_start(self.question, False, False, 0)
        self.box.pack_start(self.entry, True, True, 0)

    def _on_key(self, _entry, event):
        if event.keyval == Gdk.KEY_Up:
            return self._recall(-1)
        if event.keyval == Gdk.KEY_Down:
            return self._recall(1)
        return False

    def _recall(self, step):
        text = self.history.recall(step)
        if text is not None:
            self.entry.set_text(text)
            self.entry.set_position(-1)
        return True

    def set_waiting(self, prompt):
        """prompt: the question to show, or None when there is none."""
        self.waiting = prompt is not None
        if self.waiting:
            self.question.set_text(prompt)
            tint(self.question, "hi")
            tint(self.colon, "head")
            # only moves focus inside this window if it already has it - never steals it
            self.entry.grab_focus_without_selecting()
            self.window.set_title("insolvence · answer needed")
        else:
            self.question.set_text(self._idle_text())
            tint(self.question, "faint")
            tint(self.colon, "faint")
            self.window.set_title("insolvence")

    def _idle_text(self):
        return "running" if self.is_running() else "finished"

    def submit(self, _entry=None):
        if not self.waiting:
            return  # typed ahead: keep it until a question comes
        question, answer = self.question.get_text(), self.entry.get_text()
        self.history.add(answer)
        self.entry.set_text("")
        self.set_waiting(None)
        self.on_answer(question, answer)
