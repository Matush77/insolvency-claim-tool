"""The window's look, and the small building blocks every part is made of."""
from gi.repository import Gdk, Gtk, Pango

# Atom One Dark
BG = "#282c34"
PANEL = "#21252b"
DEEP = "#181a1f"
RAISED = "#2c313a"
FAINT = "#4b5263"
DIM = "#5c6370"
TEXT = "#abb2bf"
HI = "#d7dae0"
ACCENT = "#568af2"
RED = "#e06c75"
ORANGE = "#d19a66"
YELLOW = "#e5c07b"
GREEN = "#98c379"
PURPLE = "#c678dd"
TAG_COLORS = {"text": TEXT, "dim": DIM, "faint": FAINT, "hi": HI, "num": ORANGE, "ok": GREEN, "bad": RED,
              "warn": YELLOW, "head": PURPLE, "accent": ACCENT, "path": GREEN}

MONO_FAMILIES = ("Ubuntu Sans Mono", "Ubuntu Mono")
SIZE = 14
PAD = 32


def pick_family():
    have = {family.get_name() for family in Gdk.pango_context_get().list_families()}
    return next((family for family in MONO_FAMILIES if family in have), "monospace")


def stylesheet(family):
    colors = "".join(f".t-{tag} {{ color: {color}; }}\n" for tag, color in TAG_COLORS.items())
    return f"""
    * {{ font-family: "{family}", monospace; font-size: {SIZE}px; }}
    window {{ background-color: {BG}; background-image: none; color: {TEXT}; }}
    label selection, entry selection {{ background-color: {RAISED}; color: {HI}; }}
    separator.rule {{ background: {FAINT}; min-height: 1px; }}
    label.copyable {{ text-decoration-line: underline; text-decoration-color: {FAINT}; }}
    tooltip, tooltip * {{ background: {DEEP}; background-image: none; border: none; box-shadow: none; color: {HI}; }}
    decoration {{ border-radius: 0; }}
    window.solid-csd decoration {{ background: {DEEP}; border: 1px solid {DEEP}; box-shadow: none; margin: 0; padding: 0; }}
    headerbar {{ background: {PANEL}; background-image: none; border: none; border-bottom: 1px solid {DEEP};
                 border-radius: 0; box-shadow: none; min-height: 40px; padding: 0 6px 0 {PAD}px; }}
    headerbar button {{ background: none; border: none; box-shadow: none; color: {DIM}; -gtk-icon-shadow: none; }}
    headerbar button:hover {{ background: none; color: {HI}; }}
    headerbar button.close:hover {{ color: {RED}; }}
    scrolledwindow undershoot, scrolledwindow overshoot {{ background: none; border: none; box-shadow: none; }}
    entry {{ background: {BG}; background-image: none; border: none; box-shadow: none; color: {HI};
             caret-color: {ACCENT}; min-height: 0; padding: 0; }}
    .mode {{ background-color: {PANEL}; }}
    .close-backdrop {{ background-color: alpha({DEEP}, 0.6); }}
    .close-card {{ background-color: {PANEL}; border: 1px solid {FAINT}; padding: 20px {PAD}px 16px {PAD}px; }}
    button.close-option {{ background: {BG}; background-image: none; border: 1px solid {FAINT}; border-radius: 0;
                           box-shadow: none; min-width: 170px; min-height: 44px; padding: 0 14px; }}
    button.close-option.selected {{ background: {ACCENT}; border-color: {ACCENT}; }}
    button.close-option.danger.selected {{ background: {RED}; border-color: {RED}; }}
    button.close-option.selected:active {{ background: {HI}; border-color: {HI}; }}
    button.close-option.selected label {{ color: {DEEP}; }}
    .small, .small * {{ font-size: {SIZE}px; }}
    .large, entry.large {{ font-size: {SIZE + 1}px; }}
    .bold {{ font-weight: bold; }}
    {colors}
    """.encode()


def install_stylesheet():
    settings = Gtk.Settings.get_default()
    settings.set_property("gtk-xft-antialias", 1)  # smooth letters on a Full HD monitor, whatever the desktop is set to
    settings.set_property("gtk-xft-hinting", 1)
    settings.set_property("gtk-xft-hintstyle", "hintslight")
    settings.set_property("gtk-xft-rgba", "rgb")
    provider = Gtk.CssProvider()
    provider.load_from_data(stylesheet(pick_family()))
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), provider,
                                             Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def tint(label, tag):
    context = label.get_style_context()
    for name in TAG_COLORS:
        context.remove_class(f"t-{name}")
    context.add_class(f"t-{tag}")


def make_label(text="", tag="text", *classes, shrinks=False):
    """shrinks: may be cut with '…' instead of holding the window wide."""
    label = Gtk.Label(label=text, xalign=0)
    if shrinks:
        label.set_ellipsize(Pango.EllipsizeMode.END)
    for name in classes:
        label.get_style_context().add_class(name)
    tint(label, tag)
    return label
