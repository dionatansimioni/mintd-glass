#!/usr/bin/env python3
"""Janela que abre um diálogo filho e, com --arquivo, um seletor de arquivos.
Imprime a cor diolinux_probe sempre que o tema é relido."""
import sys
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

win = Gtk.Window(title="dmt-pai", default_width=700, default_height=400)
win.connect("destroy", Gtk.main_quit)


def probe(*_):
    found, color = win.get_style_context().lookup_color("diolinux_probe")
    print(color.to_string() if found else "sem cor", flush=True)


def child():
    if "--arquivo" in sys.argv:
        dialog = Gtk.FileChooserDialog(title="dmt-filho", transient_for=win)
    else:
        dialog = Gtk.AboutDialog(transient_for=win, program_name="Teste", comments="Sobre")
        dialog.set_title("dmt-filho")
    dialog.show()


win.connect("style-updated", probe)
win.show_all()
probe()
if "--tema" not in sys.argv:
    GLib.timeout_add(1200, child)
Gtk.main()
