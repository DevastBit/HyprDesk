from __future__ import annotations

import sys

from module_manager import ModuleError
from desktop_utilities import (
    clipboard_clear,
    clipboard_copy,
    clipboard_read,
    take_screenshot,
)


def main() -> int:
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk, Gdk, GLib
    except (ImportError, ValueError):
        print("Desktop Utilities requires GTK 3 introspection.", file=sys.stderr)
        return 2

    from gtk_theme import apply_noctalia_theme

    apply_noctalia_theme(Gtk, Gdk)
    from window_policy import install_floating_policy
    install_floating_policy(Gtk, GLib)

    class UtilitiesWindow(Gtk.Window):
        def __init__(self):
            super().__init__(title="HyprDesk — Desktop Utilities")
            self.set_default_size(720, 560)
            self.set_border_width(14)
            self.connect("destroy", Gtk.main_quit)
            self.set_decorated(False)

            root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            self.add(root)
            header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            heading = Gtk.Label()
            heading.set_markup("<b>Desktop Utilities</b>")
            heading.set_xalign(0)
            header.pack_start(heading, True, True, 0)
            close_button = Gtk.Button.new_from_icon_name("window-close-symbolic", Gtk.IconSize.BUTTON)
            close_button.set_tooltip_text("Close Desktop Utilities")
            close_button.get_style_context().add_class("destructive-action")
            close_button.connect("clicked", lambda *_: self.destroy())
            header.pack_end(close_button, False, False, 0)
            root.pack_start(header, False, False, 0)
            clipboard_title = Gtk.Label()
            clipboard_title.set_markup("<b>Clipboard text</b>")
            clipboard_title.set_xalign(0)
            root.pack_start(clipboard_title, False, False, 0)

            self.clipboard = Gtk.TextView()
            self.clipboard.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
            self.clipboard.get_buffer().set_text("")
            scroll = Gtk.ScrolledWindow()
            scroll.set_min_content_height(240)
            scroll.add(self.clipboard)
            root.pack_start(scroll, True, True, 0)

            clipboard_actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            for label, callback in (
                ("Read clipboard", self.read_clipboard),
                ("Copy editor text", self.copy_editor),
                ("Clear clipboard", self.clear_clipboard),
            ):
                button = Gtk.Button(label=label)
                button.connect("clicked", lambda _button, fn=callback: fn())
                clipboard_actions.pack_start(button, False, False, 0)
            root.pack_start(clipboard_actions, False, False, 0)

            separator = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
            root.pack_start(separator, False, False, 0)
            screenshot_title = Gtk.Label()
            screenshot_title.set_markup("<b>Screenshots</b>")
            screenshot_title.set_xalign(0)
            root.pack_start(screenshot_title, False, False, 0)
            screenshot_actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            full = Gtk.Button(label="Capture full screen")
            full.connect("clicked", lambda *_: self.capture(False))
            region = Gtk.Button(label="Select region")
            region.connect("clicked", lambda *_: self.capture(True))
            screenshot_actions.pack_start(full, False, False, 0)
            screenshot_actions.pack_start(region, False, False, 0)
            root.pack_start(screenshot_actions, False, False, 0)

            footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self.status = Gtk.Label(label="Clipboard access is on demand. Screenshots are saved to Pictures/Screenshots.")
            self.status.set_xalign(0)
            footer.pack_start(self.status, True, True, 0)
            close = Gtk.Button(label="Close")
            close.connect("clicked", lambda *_: self.destroy())
            footer.pack_end(close, False, False, 0)
            root.pack_start(footer, False, False, 0)
            self.read_clipboard()

        def show_error(self, error):
            dialog = Gtk.MessageDialog(
                transient_for=self, flags=Gtk.DialogFlags.MODAL,
                message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.CLOSE,
                text="Desktop utility failed",
            )
            dialog.format_secondary_text(str(error))
            dialog.run()
            dialog.destroy()

        def read_clipboard(self):
            try:
                self.clipboard.get_buffer().set_text(clipboard_read())
                self.status.set_text("Clipboard text loaded.")
            except ModuleError as error:
                self.status.set_text(str(error))

        def copy_editor(self):
            buffer = self.clipboard.get_buffer()
            start, end = buffer.get_bounds()
            try:
                clipboard_copy(buffer.get_text(start, end, True))
                self.status.set_text("Text copied to the Wayland clipboard.")
            except ModuleError as error:
                self.show_error(error)

        def clear_clipboard(self):
            try:
                clipboard_clear()
                self.clipboard.get_buffer().set_text("")
                self.status.set_text("Clipboard cleared.")
            except ModuleError as error:
                self.show_error(error)

        def capture(self, region):
            try:
                path = take_screenshot(region)
                self.status.set_text(f"Screenshot saved: {path}")
            except ModuleError as error:
                self.show_error(error)

    window = UtilitiesWindow()
    window.show_all()
    Gtk.main()
    return 0
