"""The mode line: the current step, what comes next, when the case folder was last looked at."""
from gi.repository import Gdk, Gtk

from app import gui_model
from gui.theme import PAD, make_label, tint


class StatusLine:
    def __init__(self):
        self.box = box = Gtk.Box()
        box.get_style_context().add_class("mode")
        # the current step as coloured text, not a filled box: it is a status, not a button
        self.step = make_label("", "accent", "bold")
        self.step.set_margin_start(PAD)
        self.step.set_margin_top(7)
        self.step.set_margin_bottom(7)
        self.position = make_label()
        self.position.set_margin_start(14)
        self.position.set_margin_end(14)
        self.upcoming = make_label("", "dim", "small", shrinks=True)
        self.watching = make_label("", "dim", "small")
        self.watching.set_margin_start(16)
        hint = make_label("ctrl+o folder", "dim", "small")
        hint.set_margin_start(16)
        grip = Gtk.EventBox()
        grip.add(make_label("⋰", "faint"))
        grip.set_margin_start(PAD - 12)
        grip.set_margin_end(2)
        grip.connect("button-press-event", self._resize_drag)
        grip.connect("realize", lambda widget: widget.get_window().set_cursor(
            Gdk.Cursor.new_from_name(widget.get_display(), "se-resize")))
        box.pack_start(self.step, False, False, 0)
        box.pack_start(self.position, False, False, 0)
        box.pack_start(self.upcoming, True, True, 0)
        box.pack_start(hint, False, False, 0)
        box.pack_start(self.watching, False, False, 0)
        box.pack_start(grip, False, False, 0)

    @staticmethod
    def _resize_drag(grip, event):
        grip.get_toplevel().begin_resize_drag(Gdk.WindowEdge.SOUTH_EAST, event.button, int(event.x_root),
                                              int(event.y_root), event.time)
        return True

    def set_step(self, name):
        text, position, upcoming = gui_model.step_view(name)
        self.step.set_text(text)
        tint(self.step, "accent")
        self.position.set_text(position)
        self.upcoming.set_text(upcoming)

    def set_watching(self, text):
        self.watching.set_text(text)

    def finished(self):
        self.step.set_text("done")
        tint(self.step, "dim")
        self.position.set_text("")
        self.upcoming.set_text("close the window whenever you are ready")
