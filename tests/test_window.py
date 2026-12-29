"""Drives the real window through one client. Skipped where there is no display."""
import tempfile
import threading
import time
import unittest
from pathlib import Path

try:
    import gi

    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk

    HAS_DISPLAY = Gtk.init_check()[0]
except (ImportError, ValueError):
    HAS_DISPLAY = False

DEMO = Path(__file__).resolve().parents[1] / "demo/inbox"


@unittest.skipUnless(HAS_DISPLAY, "needs GTK 3 and a display")
class Window(unittest.TestCase):
    def test_whole_client(self):
        import gui
        from app import workflow
        from app.session import Session

        with tempfile.TemporaryDirectory() as output:
            session = Session()
            window = gui.Window(session)
            window.worker = threading.Thread(target=workflow.run, args=(session, DEMO, Path(output)), daemon=True)
            window.worker.start()
            window.pump()

            def wait(condition):
                end = time.monotonic() + 15
                while not condition():
                    self.assertLess(time.monotonic(), end, window.command.question.get_text())
                    Gtk.main_iteration_do(False)
                    time.sleep(0.002)

            def question(text):
                return lambda: window.command.waiting and text in window.command.question.get_text()

            wait(question("documents ready"))
            self.assertEqual(window.title.client_name(), "Petr Testovací")
            wait(lambda: window.scanned is not None and window.checks is not None)
            window.submit_text("y")
            wait(question("new client"))
            self.assertTrue((Path(output) / "Testovací Petr/Přihláška pohledávky.pdf").exists())

            window._on_close()
            self.assertTrue(window.close_prompt.is_open())
            window.close_prompt.cancel()
            window.submit_text("n")
            wait(lambda: not window.worker_alive() and window.status.step.get_text() == "done")
            window._close_now()


if __name__ == "__main__":
    unittest.main()
