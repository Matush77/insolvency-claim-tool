"""The panels between the title bar and the status line. Every panel is rows in a grid: a narrow column for the
marks, and the text starting on one straight edge right of it, the same edge as the panel titles."""
from gi.repository import Gdk, GLib, Gtk, Pango

from app import gui_model
from gui.theme import PAD, make_label, tint

GUTTER = 16  # the marks' column
CELL_GAP = 16
ATTENTION_MAX_HEIGHT = 150
NOW_MIN_HEIGHT = 44
COPIED_MS = 1500  # how long the √ stays beside a value that was just copied


def copy_to_clipboard(text):
    Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(text, -1)


def clickable(widget, handler, *args):
    """widget, with a hand cursor; handler(area, event, *args) runs when it is pressed."""
    widget.get_style_context().add_class("copyable")
    area = Gtk.EventBox(halign=Gtk.Align.START)
    area.add(widget)
    area.connect("button-press-event", handler, *args)
    area.connect("realize", lambda box: box.get_window().set_cursor(
        Gdk.Cursor.new_from_name(box.get_display(), "pointer")))
    return area


def right(text, tag):
    label = make_label(text, tag)
    label.set_xalign(1)
    return label


def shrinking(text, tag, expand=True):
    """Cut with '…' when there is no room; the full text is in its tooltip."""
    label = make_label(text, tag, shrinks=True)
    label.set_width_chars(6)
    label.set_hexpand(expand)
    label.set_tooltip_text(text)
    return label


def wrapped(text, tag, selectable=False):
    """Takes as many lines as it needs, so nothing is ever cut."""
    label = make_label(text, tag)
    label.set_line_wrap(True)
    label.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    label.set_hexpand(True)
    label.set_width_chars(10)
    label.set_max_width_chars(10)  # only its natural width: it still fills the column and wraps there
    label.set_selectable(selectable)
    return label


class Section:
    """A title on a hairline, then rows. It only shows while it has something to show."""

    def __init__(self, title, title_tag="head"):
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin_top=12)
        head = Gtk.Box(spacing=8, margin_start=PAD, margin_end=PAD)
        self.title = make_label(title, title_tag)
        self.note = make_label("", "dim", shrinks=True)
        rule = Gtk.Separator(hexpand=True, valign=Gtk.Align.CENTER)
        rule.get_style_context().add_class("rule")
        self.sides = [make_label("", "faint"), make_label("", "faint")]
        for label in (self.note, *self.sides):
            label.set_no_show_all(True)  # an empty one would still take up its spacing
        head.pack_start(self.title, False, False, 0)
        head.pack_start(self.note, False, True, 0)
        head.pack_start(rule, True, True, 0)
        for side in self.sides:
            head.pack_start(side, False, False, 0)
        self.grid = Gtk.Grid(row_spacing=3, margin_start=PAD - GUTTER, margin_end=PAD, margin_top=5)
        self.box.pack_start(head, False, False, 0)
        self.body = self.grid

    @staticmethod
    def set_small(label, text, tag=None):
        label.set_text(text)
        label.set_visible(bool(text))
        if tag:
            tint(label, tag)

    def scrolling(self, expand):
        """Puts the rows in a scrolled area: the window's height stays the same however many there are."""
        self.body = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=expand)
        self.body.add(self.grid)
        return self.body

    def place_body(self, expand=False):
        self.box.pack_start(self.body, expand, expand, 0)
        return self

    def set_rows(self, rows):
        """rows: (mark, mark tag, cell, cell, ...); a cell is a widget, or (widget, columns it spans)."""
        for child in self.grid.get_children():
            child.destroy()
        for top, (mark, mark_tag, *cells) in enumerate(rows):
            mark_label = make_label(mark, mark_tag or "text")
            mark_label.set_size_request(GUTTER, -1)
            mark_label.set_valign(Gtk.Align.START)
            self.grid.attach(mark_label, 0, top, 1, 1)
            column = 1
            for cell in cells:
                widget, span = cell if isinstance(cell, tuple) else (cell, 1)
                if column > 1:
                    widget.set_margin_start(CELL_GAP)
                self.grid.attach(widget, column, top, span, 1)
                column += span
        self.show(bool(rows))

    def show(self, visible):
        if visible:
            self.box.show_all()
        else:
            self.box.hide()

    def has_selection(self):
        return any(isinstance(child, Gtk.Label) and child.get_selection_bounds()[0] for child in self.grid.get_children())


class FactsPanel:
    """Two columns: case and claim, last payments and the contract check."""

    def __init__(self):
        self.box = Gtk.Grid(column_homogeneous=True)
        self.case = Section("case").place_body()
        self.claim = Section("claim").place_body()
        self.payments = Section("last payments").place_body()
        self.checks = Section("contract vs export").place_body()
        self.label_width = Gtk.SizeGroup(mode=Gtk.SizeGroupMode.HORIZONTAL)  # case and claim values start on one edge
        self.facts = (None, None, None, None)
        self.copied = None  # the label of the case row just copied
        self.copied_timer = None
        for left, section in enumerate((self.case, self.payments)):
            self.box.attach(section.box, left, 0, 1, 1)
        for left, section in enumerate((self.claim, self.checks)):
            self.box.attach(section.box, left, 1, 1, 1)

    def _label(self, text, tag):
        label = make_label(text, tag)
        self.label_width.add_widget(label)
        return label

    def _case_value(self, label, value, copies):
        """A plain value, or one that a click copies."""
        if not copies:
            return shrinking(value, "hi")
        text = shrinking(value, "hi", expand=False)
        text.set_tooltip_text(f"click to copy {value}")
        return clickable(text, self._on_copy, label, value)

    def _on_copy(self, _area, event, label, copy):
        if event.button != 1:
            return False
        copy_to_clipboard(copy)
        self.copied = label
        if self.copied_timer is not None:
            GLib.source_remove(self.copied_timer)
        self.copied_timer = GLib.timeout_add(COPIED_MS, self._copied_over)
        GLib.idle_add(self._redraw)  # not from here: the redraw replaces the widget this click is on
        return False

    def _copied_over(self):
        self.copied, self.copied_timer = None, None
        self._redraw()
        return False

    def _redraw(self):
        self.update(*self.facts)
        return False

    def update(self, loan, case, claim, checks):
        """Everything may still be None: a panel shows once it has something to show."""
        self.facts = (loan, case, claim, checks)
        self.case.set_rows([("√" if label == self.copied else "", "ok", self._label(label, "dim"),
                             self._case_value(label, value, copies))
                            for label, value, copies in gui_model.case_rows(loan, case)] if loan else [])
        self.payments.set_rows([("", "", shrinking(paid, "hi"), right(value, "num"))
                                for paid, value in gui_model.payment_rows(loan)] if loan else [])
        self.claim.set_rows([("", "", self._label(label, "hi" if label == "total" else "dim"), right(value, "num"))
                             for label, value in gui_model.claim_rows(claim)] if claim else [])
        rows = []
        for label, contract, export, mark, tag in gui_model.check_rows(checks) if checks else []:
            if export is None:
                rows.append((mark, tag, make_label(label, "dim"), (shrinking(contract, "hi"), 2)))
            else:
                rows.append((mark, tag, make_label(label, "dim"), right(contract, "num" if contract != "—" else "faint"),
                             right(export, "num")))
        if rows:
            rows.insert(0, ("", "", make_label("", "faint"), right("contract", "faint"), right("export", "faint")))
        self.checks.set_rows(rows)


class ActivityPanel:
    """What needs attention, kept until the next client, and the current section's newest lines."""

    def __init__(self):
        self.attention = Section("needs attention", "warn")
        self.attention_area = self.attention.scrolling(expand=False)
        self.attention_area.connect("size-allocate", lambda _area, _allocation: self._fit_attention())
        self.attention.place_body()
        self.now = Section("now")
        scroller = self.now.scrolling(expand=True)
        scroller.set_min_content_height(NOW_MIN_HEIGHT)
        scroller.get_vadjustment().connect("changed", self._show_newest)
        self.now.place_body(expand=True)

    @staticmethod
    def _show_newest(adjustment):
        adjustment.set_value(adjustment.get_upper() - adjustment.get_page_size())

    @staticmethod
    def _now_cell(text, tag):
        return wrapped(text, tag)

    def _fit_attention(self):
        """As tall as its wrapped rows at this width, up to a limit; GTK cannot size a scrolled area that way itself."""
        width = self.attention_area.get_allocated_width()
        height = min(self.attention.grid.get_preferred_height_for_width(max(width, 1))[0], ATTENTION_MAX_HEIGHT)
        if height != self.attention_area.get_min_content_height():
            GLib.idle_add(self.attention_area.set_min_content_height, height)

    def update(self, activity):
        self.attention.set_rows([
            (mark, mark_tag, wrapped(text, tag, selectable=True)) for mark, mark_tag, text, tag in activity.attention])
        self.now.set_small(self.now.note, activity.section)
        self.now.set_rows([(mark, mark_tag, self._now_cell(text, tag)) for mark, mark_tag, text, tag in activity.now])
        self.now.show(True)  # keeps its place in the window even with nothing to say
        GLib.idle_add(self._fit_attention)


class DocumentsPanel:
    def __init__(self):
        self.section = Section("documents").place_body()
        self.box = self.section.box

    def update(self, folder_name, view):
        if folder_name is None:
            self.section.set_rows([])
            return
        section = self.section
        section.set_small(section.note, folder_name, "path")
        for side, (text, tag) in zip(section.sides, ((view.size_note, view.size_tag), (view.count, view.count_tag))):
            section.set_small(side, text, tag)
        if view.note:
            section.set_rows([("", "", make_label(*view.note))])
            return
        section.set_rows([(mark, mark_tag, make_label(name, name_tag), shrinking(detail, detail_tag), right(size, "faint"))
                          for mark, mark_tag, name, name_tag, detail, detail_tag, size in view.rows])
