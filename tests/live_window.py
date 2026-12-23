#!/usr/bin/env python3
"""Janela vermelha que fica azul enquanto existir o arquivo dado no argumento."""
import os, sys
import gi
gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk

css = Gtk.CssProvider()
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 900)
win = Gtk.Window(title="dmt-live", default_width=400, default_height=240)
box = Gtk.EventBox(name="fundo")
win.add(box)
win.connect("destroy", Gtk.main_quit)
state = None


def tick():
    global state
    blue = os.path.exists(sys.argv[1])
    if blue != state:
        state = blue
        css.load_from_data(b"#fundo { background: %s; }" % (b"#00f" if blue else b"#f00"))
    return True


tick()
GLib.timeout_add(100, tick)
win.show_all()
Gtk.main()
