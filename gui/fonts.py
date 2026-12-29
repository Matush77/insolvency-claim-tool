"""The window's own font, used without installing anything on the machine.

Ubuntu Sans Mono ships in gui/fonts/ (licence beside it) and is registered for this process only,
so the window looks the same everywhere.
"""
import ctypes
import os
from pathlib import Path

FONT_DIR = Path(__file__).resolve().parent / "fonts"


def load_bundled_fonts() -> bool:
    """Before GTK measures any text. False: the window falls back to an installed font."""
    try:
        fontconfig = ctypes.CDLL("libfontconfig.so.1")
        fontconfig.FcConfigAppFontAddDir.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        return bool(fontconfig.FcConfigAppFontAddDir(None, os.fsencode(FONT_DIR)))
    except (OSError, AttributeError):
        return False
