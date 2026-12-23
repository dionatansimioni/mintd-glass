#!/usr/bin/env python3
"""Janela opaca que abre e fecha um popover: no Wayland, uma superfície a mais."""
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

win = Gtk.Window(title="Camadas")
win.set_default_size(500, 350)
css = Gtk.CssProvider()
css.load_from_data(b"window, box { background: #e01010; }")
box = Gtk.Box()
box.get_style_context().add_provider(css, 900)
win.add(box)
popover = Gtk.Popover.new(box)
popover.add(Gtk.Label(label="popover", visible=True))
win.connect("destroy", Gtk.main_quit)
win.show_all()


def toggle():
    popover.popdown() if popover.get_visible() else popover.popup()
    return True


GLib.timeout_add(700, toggle)
Gtk.main()
