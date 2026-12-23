"""Janela GTK3 vermelha e sem cantos arredondados próprios, usada nos testes."""
import gi
gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gtk

css = Gtk.CssProvider()
css.load_from_data(b"window,decoration,.titlebar{border-radius:0} decoration{box-shadow:0 0 0 1px #0f0} window,.titlebar{background:#f33;border:none;box-shadow:none}")
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, 900)
win = Gtk.Window(title="dmt-square")
win.set_titlebar(Gtk.HeaderBar())
win.set_default_size(400, 300)
win.connect("destroy", Gtk.main_quit)
win.show_all()
Gtk.main()
