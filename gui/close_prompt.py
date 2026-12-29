"""The "close the app?" confirmation, shown in the middle of the window after × or Alt+F4.

Two large options, one always selected and shown filled: the mouse selects by hovering and the keys by arrows or Tab.
It starts on "keep open", so a stray Enter never closes the app. It never takes keyboard focus; the window hands it the
keys while it is open, so what was typed on the command line stays as it was and no key reaches a question behind it.
"""
from gi.repository import Gdk, Gtk

from gui.theme import make_label

KEEP, CLOSE = 0, 1
_SWITCH_KEYS = (Gdk.KEY_Left, Gdk.KEY_Right, Gdk.KEY_Up, Gdk.KEY_Down, Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab)
_CONFIRM_KEYS = (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space)


class ClosePrompt:
    def __init__(self, on_confirm):
        self.on_confirm = on_confirm
        self.selected = KEEP
        self.backdrop = Gtk.EventBox()  # covers the window: nothing behind it can be clicked, a click on it keeps the app
        self.backdrop.get_style_context().add_class("close-backdrop")
        self.backdrop.set_no_show_all(True)
        self.backdrop.connect("button-press-event", self._on_backdrop_click)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.get_style_context().add_class("close-card")
        self.title = make_label("", "bad", "large", "bold")
        self.detail = make_label("", "text")
        self.detail.set_line_wrap(True)
        self.detail.set_max_width_chars(56)
        self.options = [self._option("Keep open", "n", self.cancel), self._option("Close app", "y", self.confirm, "danger")]
        row = Gtk.Box(spacing=10, homogeneous=True, margin_top=8)
        for option in self.options:
            row.pack_start(option, True, True, 0)
        hint = make_label("← → choose    enter confirm    esc keep open", "dim", "small")
        hint.set_margin_top(2)
        card.pack_start(self.title, False, False, 0)
        card.pack_start(self.detail, False, False, 0)
        card.pack_start(row, False, False, 0)
        card.pack_start(hint, False, False, 0)

        holder = Gtk.EventBox(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)  # a click on the card is not on the backdrop
        holder.connect("button-press-event", lambda _holder, _event: True)
        holder.add(card)
        self.backdrop.add(holder)
        holder.show_all()
        self.select(KEEP)

    def _option(self, text, key, action, *classes):
        button = Gtk.Button(can_focus=False, relief=Gtk.ReliefStyle.NONE)
        context = button.get_style_context()
        for name in ("close-option", *classes):
            context.add_class(name)
        row = Gtk.Box(spacing=10, halign=Gtk.Align.CENTER)
        row.pack_start(make_label(text, "hi", "large", "bold"), False, False, 0)
        row.pack_start(make_label(key, "dim", "large"), False, False, 0)
        button.add(row)
        button.connect("clicked", lambda _button: action())
        button.connect("enter-notify-event", self._on_hover)
        return button

    def _on_hover(self, button, _event):
        self.select(self.options.index(button))
        return False

    def _on_backdrop_click(self, _backdrop, event):
        if event.button == 1:
            self.cancel()
        return True

    def select(self, index):
        self.selected = index
        for number, option in enumerate(self.options):
            context = option.get_style_context()
            (context.add_class if number == index else context.remove_class)("selected")

    def is_open(self):
        return self.backdrop.get_visible()

    def text(self):
        return f"{self.title.get_text()}\n{self.detail.get_text()}"

    def open(self, question):
        """question: the first line is the title, the rest explains it."""
        title, _, detail = question.partition("\n")
        self.title.set_text(title)
        self.detail.set_text(detail)
        self.select(KEEP)
        self.backdrop.show()

    def confirm(self):
        self.backdrop.hide()
        self.on_confirm()

    def cancel(self):
        self.backdrop.hide()

    def on_key(self, event):
        """y and n answer at once; Enter or Space takes the selected option. Every key stops here."""
        key = event.keyval
        if key in (Gdk.KEY_y, Gdk.KEY_Y):
            self.confirm()
        elif key in (Gdk.KEY_n, Gdk.KEY_N, Gdk.KEY_Escape):
            self.cancel()
        elif key in _SWITCH_KEYS:
            self.select(CLOSE if self.selected == KEEP else KEEP)
        elif key in _CONFIRM_KEYS:
            (self.confirm if self.selected == CLOSE else self.cancel)()
        return True
