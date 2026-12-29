"""The desktop window. Started by `python3 main.py`; runs app/workflow.py on a background thread.

    title bar   client, ID, contract signed, insolvency start              title_bar.py
    panels      case and claim facts, needs attention, now, and the live
                check of the case folder; each shows once it has content   panels.py
    mode line   current step                                               status_line.py
    : line      every question; click or type anywhere to answer here      command_line.py
"""
import os
import sys

os.environ.setdefault("GDK_BACKEND", "x11")  # the same window under X11 and Wayland
try:
    import gi

    gi.require_version("Gdk", "3.0")
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: F401
except (ImportError, ValueError):
    sys.exit("The window needs GTK3 for Python: sudo apt install python3-gi gir1.2-gtk-3.0")

from gui.fonts import load_bundled_fonts  # noqa: E402

load_bundled_fonts()

from gui.window import Window, run  # noqa: E402,F401
