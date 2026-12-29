"""The title bar: who this case is about."""
from gi.repository import Gtk

from gui.theme import PAD, make_label, tint

SHORT_NAME = "M" * 8  # the shortest the client's name gets before the date captions go


class TitleBar:
    def __init__(self):
        self.width = 0  # of the window's column; not known until GTK has laid it out
        self.controls_w = 0
        self.bar = bar = Gtk.HeaderBar()
        bar.set_show_close_button(True)
        bar.set_decoration_layout(":minimize,close")
        row = Gtk.Box(hexpand=True)
        bar.set_custom_title(row)
        self.name = make_label("", "dim", "large", "bold", shrinks=True)
        self.name.set_width_chars(8)
        self.client_id = make_label("", "num", "large")
        self.signed_caption = make_label("signed ", "dim", "large", shrinks=True)
        self.signed = make_label("", "num", "large")
        self.insolvency_caption = make_label("insolvency ", "dim", "large", shrinks=True)
        self.insolvency = make_label("", "num", "large")
        self.client_id.set_margin_start(12)
        row.pack_start(self.name, False, True, 0)
        row.pack_start(self.client_id, False, False, 0)
        self.separators = [make_label("│", "faint", "large") for _ in range(2)]
        for separator, caption, value in ((self.separators[0], self.signed_caption, self.signed),
                                          (self.separators[1], self.insolvency_caption, self.insolvency)):
            separator.set_margin_start(14)
            separator.set_margin_end(14)
            row.pack_start(separator, False, False, 0)
            row.pack_start(caption, False, True, 0)
            row.pack_start(value, False, False, 0)

    def measure_controls(self):
        """The width of − ×, once the window has been shown."""
        self.controls_w = self.bar.get_preferred_width()[0] - self.bar.get_custom_title().get_preferred_width()[0]

    def reset(self):
        self.name.set_text("waiting for loan export + register")
        tint(self.name, "dim")
        for label in (self.client_id, self.signed, self.insolvency):
            label.set_text("—")
        self.fit()

    def set_case(self, header):
        self.name.set_text(header["name"])
        tint(self.name, "hi")
        self.client_id.set_text(header["client_id"])
        self.signed.set_text(header["signed"])
        self.insolvency.set_text(header["insolvency"])
        self.fit()

    def client_name(self):
        return self.name.get_text()

    def fit(self):
        """Keep the ID, both dates and − × visible however narrow the window:
        the client's name is cut with '…' by GTK (the full name is in the case panel), and when even a
        short name would not fit, the grey "signed" / "insolvency" captions go and only the dates stay."""
        if not self.width:
            return  # the first allocation fits it
        others = [self.client_id, self.signed, self.insolvency, *self.separators]
        captions = (self.signed_caption, self.insolvency_caption)
        # measured from the text: a hidden label reports no width, and the answer must not depend on the last one
        captions_w = sum(caption.create_pango_layout(caption.get_text()).get_pixel_size()[0] for caption in captions)
        short = self.name.create_pango_layout(SHORT_NAME).get_pixel_size()[0]
        room = self.width - PAD - self.controls_w - sum(widget.get_preferred_width()[1] for widget in others)
        keep = room - captions_w >= short
        for caption in captions:
            if caption.get_visible() != keep:
                caption.set_visible(keep)
