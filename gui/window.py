"""The window: puts the parts together, keeps the state of the case, and shows what the workflow sends."""
import queue
import subprocess
import threading
import time
from pathlib import Path

from gi.repository import Gdk, GLib, Gtk

from app import documents, gui_model, workflow
from app.gui_model import Activity, case_header
from app.session import STEPS, Session
from app.watcher import Poller
from gui.close_prompt import ClosePrompt
from gui.command_line import CommandLine
from gui.panels import ActivityPanel, DocumentsPanel, FactsPanel
from gui.status_line import StatusLine
from gui.theme import install_stylesheet
from gui.title_bar import TitleBar

WIDTH, MIN_WIDTH, MIN_HEIGHT = 880, 640, 700
TITLE_BAR_HEIGHT = 40  # sizes given to GTK leave the title bar out
POLL_MS = 40
DOC_POLL_MS = 1000


class Window:
    def __init__(self, session):
        self.session = session
        self.open = True
        self.case_folder = None
        self.loan = self.case = self.claim = None
        self.checks = None  # contract vs export (a live preview, then the workflow's own result)
        self.checks_final = False  # the workflow's own check arrived: no more previews for this case
        self.poller = None  # looks at the case folder, on its own thread, once there is one
        self.scanned = None
        self.worker = None
        self.activity = Activity()
        self._activity_pending = False  # one redraw for a burst of lines
        self._layout_pending = False
        self._width = 0  # of the column; not known until GTK has laid it out

        install_stylesheet()
        self._build()
        self.window.show_all()
        self.title.measure_controls()
        self._reset_case()
        self._render_activity()
        self.status.set_step(STEPS[0])
        self.command.set_waiting(None)

    def _build(self):
        self.window = window = Gtk.Window(title="insolvence")
        window.set_focus_on_map(False)  # the window opens without taking the keyboard from another one
        area = Gdk.Display.get_default().get_primary_monitor()
        area = area.get_workarea() if area else Gdk.Rectangle()
        height = max(760, min((area.height or 1000) - 80, 1080))
        window.set_default_size(WIDTH, height - TITLE_BAR_HEIGHT)
        window.move(max(area.x + (area.width or WIDTH) - WIDTH - 40, 0), area.y + 40)
        window.add_events(Gdk.EventMask.BUTTON_RELEASE_MASK)
        window.connect("delete-event", self._on_delete)
        window.connect("key-press-event", self._on_key)
        window.connect("button-release-event", self._focus_command_line)
        self.title = TitleBar()
        window.set_titlebar(self.title.bar)

        self.column = column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        column.set_size_request(MIN_WIDTH, MIN_HEIGHT - TITLE_BAR_HEIGHT)
        column.connect("size-allocate", self._on_allocate)
        self.close_prompt = ClosePrompt(self._close_now)
        overlay = Gtk.Overlay()
        overlay.add(column)
        overlay.add_overlay(self.close_prompt.backdrop)
        window.add(overlay)

        self.facts = FactsPanel()
        column.pack_start(self.facts.box, False, False, 0)
        self.activity_panel = ActivityPanel()  # needs attention and now
        column.pack_start(self.activity_panel.attention.box, False, False, 0)
        column.pack_start(self.activity_panel.now.box, True, True, 0)
        self.docs = DocumentsPanel()
        self.docs.box.set_margin_bottom(12)
        column.pack_start(self.docs.box, False, False, 0)
        self.status = StatusLine()
        column.pack_start(self.status.box, False, False, 0)
        self.command = CommandLine(window, self.worker_alive, self._on_answer)
        column.pack_start(self.command.box, False, False, 0)

    # ------------------------------------------------------------------ layout
    def _on_allocate(self, _column, allocation):
        """The new width can only change text after GTK has finished laying everything out."""
        if allocation.width == self._width:
            return  # any label's new text lays the window out again, at the same size
        self._width = allocation.width
        if not self._layout_pending:
            self._layout_pending = True
            GLib.idle_add(self._apply_width)

    def _apply_width(self):
        self._layout_pending = False
        if not self.open:
            return False
        self.title.width = self._width
        self.title.fit()
        return False

    # ------------------------------------------------------------------ typing goes to the command line
    def _focus_command_line(self, _widget, event):
        if event.button != 1:
            return False
        if not self.activity_panel.attention.has_selection():
            self.command.entry.grab_focus_without_selecting()  # only inside this window: never takes focus from another
        return False  # leave focus where it is when text is selected, so Ctrl+C copies it

    def _on_key(self, _window, event):
        if self.close_prompt.is_open():
            return self.close_prompt.on_key(event)
        control = event.state & Gdk.ModifierType.CONTROL_MASK
        if control and event.keyval in (Gdk.KEY_o, Gdk.KEY_O):
            self._open_folder()
            return True
        entry = self.command.entry
        if self.window.get_focus() is entry or control or event.state & Gdk.ModifierType.MOD1_MASK:
            return False
        code = Gdk.keyval_to_unicode(event.keyval)
        if code and chr(code).isprintable():
            entry.grab_focus_without_selecting()
            entry.insert_text(chr(code), -1)
            entry.set_position(-1)
            return True
        return False

    # ------------------------------------------------------------------ the case
    def _reset_case(self):
        self.case_folder = None
        self.loan = self.case = self.claim = None
        self.checks = None
        self.checks_final = False
        self._stop_poller()
        self.scanned = None
        self.title.reset()
        self.status.set_watching("")
        self._render_facts()
        self._render_docs()

    def _render_facts(self):
        self.facts.update(self.loan, self.case, self.claim, self.checks)

    def worker_alive(self):
        return self.worker is not None and self.worker.is_alive()

    # ------------------------------------------------------------------ live documents
    def _watch_folder(self, path):
        self.case_folder = Path(path)
        self._stop_poller()
        self.poller = Poller(self.case_folder, self.loan, self.session.events, DOC_POLL_MS / 1000)
        self.poller.start()

    def _stop_poller(self):
        if self.poller is not None:
            self.poller.stop()
            self.poller = None

    def _on_scan(self, poller, scan):
        if poller is not self.poller:
            return  # started before the case changed
        if scan.checks is not None and not self.checks_final:  # the workflow's check may have come during the scan
            self.checks = scan.checks
            self._render_facts()
        if scan.rows != self.scanned:
            self.scanned = scan.rows
            self._render_docs()
        self.status.set_watching(f"watching {time.strftime('%H:%M:%S')}")

    def _render_docs(self):
        self.docs.update(self.case_folder.name if self.case_folder else None,
                         gui_model.documents_view(self.scanned, documents.LIMIT_MB))

    def _open_folder(self):
        if self.case_folder is None:
            return
        try:
            subprocess.Popen(["xdg-open", str(self.case_folder)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass

    # ------------------------------------------------------------------ what the workflow sends
    def pump(self):
        if not self.open:
            return
        try:
            deadline = time.monotonic() + 0.03
            try:
                while time.monotonic() < deadline:
                    self._handle(self.session.events.get_nowait())
            except queue.Empty:
                pass
        finally:
            self.schedule(POLL_MS, self.pump)

    def _handle(self, item):
        kind = item[0]
        if kind == "console":
            self._console(item[1], item[2])
        elif kind == "prompt":
            self.command.set_waiting(item[1])
        elif kind == "event":
            self._on_event(item[1], item[2])
        elif kind == "scan":
            self._on_scan(item[1], item[2])
        elif kind == "finished":
            self.worker = None
            self.command.set_waiting(None)
            self.status.finished()

    def _console(self, kind, value):
        self.activity.add(kind, value)
        self._activity_changed()

    def _activity_changed(self):
        if not self._activity_pending:
            self._activity_pending = True
            GLib.idle_add(self._render_activity)

    def _render_activity(self):
        self._activity_pending = False
        if self.open:
            self.activity_panel.update(self.activity)
        return False

    def _on_event(self, name, payload):
        if name == "reset":
            self.activity.clear()
            self._activity_changed()
            self._reset_case()
        elif name == "step":
            self.status.set_step(payload["name"])
        elif name == "case":
            self.loan, self.case = payload["loan"], payload["case"]
            self.title.set_case(case_header(self.loan, self.case))
            self._render_facts()
        elif name == "claim":
            self.claim = payload["claim"]
            self._render_facts()
        elif name == "checks":
            self.checks = payload["result"]
            self.checks_final = True
            self._render_facts()
        elif name == "case_folder":
            self._watch_folder(payload["path"])

    # ------------------------------------------------------------------ answers and closing
    def _on_answer(self, _question, answer):
        self.session.answer(answer)

    def _on_delete(self, _window, _event):
        self._on_close()
        return True  # the window stays until the operator answers

    def _on_close(self):
        self.close_prompt.open(gui_model.close_question(self.worker_alive(), self.title.client_name() if self.case else ""))

    def _close_now(self):
        self.open = False
        self._stop_poller()
        self.session.close()
        self.window.destroy()
        if Gtk.main_level():
            Gtk.main_quit()

    def schedule(self, milliseconds, callback):
        def once():
            callback()
            return False
        GLib.timeout_add(milliseconds, once)

    def submit_text(self, text):
        """Exactly what typing the text and pressing Enter does."""
        self.command.entry.set_text(text)
        self.command.submit()


def run(inbox, output):
    GLib.set_prgname("insolvence")
    session = Session()
    window = Window(session)
    window.worker = threading.Thread(target=workflow.run, args=(session, inbox, output), name="workflow", daemon=True)
    window.worker.start()
    window.pump()
    Gtk.main()
