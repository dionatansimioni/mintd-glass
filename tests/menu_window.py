#!/usr/bin/env python3
"""Janela verde com um menu GTK3 aberto, para verificar as quinas do menu."""
import gi
gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk

win = Gtk.Window(title="menu-test", default_width=600, default_height=500)
css = Gtk.CssProvider()
css.load_from_data(b"#fundo { background: #00ff00; }")
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 900)
box = Gtk.EventBox(name="fundo")
label = Gtk.Label(label="", halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
box.add(label)
win.add(box)
menu = Gtk.Menu(attach_widget=label)
for n in range(5):
    menu.append(Gtk.MenuItem(label=f"Item de teste {n}"))
menu.show_all()
win.connect("destroy", Gtk.main_quit)
win.show_all()
GLib.timeout_add(1200, lambda: menu.popup_at_widget(label, Gdk.Gravity.CENTER, Gdk.Gravity.CENTER, None))
Gtk.main()
