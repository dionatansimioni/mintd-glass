#!/usr/bin/env python3
"""O botão fechar fica à mesma distância das bordas em cada tipo de janela.

Rodar por meio de tools/nested.sh. Usa tools/audit.py, que mede na tela.
"""
import os, pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
APPS = {    # um exemplo de cada kit gráfico
    "barra-comum": "cinnamon-settings effects",
    "gtk3-headerbar": "webapp-manager",
    "gtk4-libadwaita": "gnome-calculator",
}
apps = {n: c for n, c in APPS.items() if subprocess.run(["which", c.split()[0]], capture_output=True).returncode == 0}
out = subprocess.run([sys.executable, ROOT / "tools/audit.py", pathlib.Path(os.environ["NEST_DIR"]) / "audit",
                      *[f"{n}={c}" for n, c in apps.items()]], capture_output=True, text=True).stdout
bad = 0
for name in apps:
    m = re.search(rf"^{name} .*fechar=\(([\d.]+), ([\d.]+)\)", out, re.M)
    ok = bool(m) and all(abs(float(v) - 20) <= 1.3 for v in m.groups())
    bad += not ok
    print("ok  " if ok else "FALHA", f"botão fechar a 20px: {name}", m.groups() if m else "não medido")

# Diálogo de mensagem: o GTK impõe uma barra opaca, que o gtk.css do usuário desfaz.
probe = """
import gi; gi.require_version("Gdk", "3.0"); gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib
d = Gtk.MessageDialog(text="x"); d.show_all()
bar = []; d.forall(lambda w: bar.append(w) if isinstance(w, Gtk.HeaderBar) else None)
color = lambda w: w.get_style_context().get_property("background-color", w.get_state_flags()).to_string()
GLib.timeout_add(800, lambda: (print(color(d), color(bar[0]), sep="|"), Gtk.main_quit())); Gtk.main()
"""
colors = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, timeout=20).stdout.strip().split("|")
ok = len(colors) == 2 and colors[0] == colors[1] and "rgba" in colors[0]
bad += not ok
print("ok  " if ok else "FALHA", "barra do diálogo com a cor da janela", colors)
sys.exit(bool(bad))
