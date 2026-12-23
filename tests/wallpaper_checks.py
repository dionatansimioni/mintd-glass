#!/usr/bin/env python3
"""Remover o tema devolve o papel de parede da pessoa. Rodar por meio de tools/nested.sh.

Precisa do Cinnamon em execução: é ele que move `picture-uri` para a lista por monitor.
"""
import pathlib, subprocess, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
from bench import ROOT, check, finish

BACKGROUND = "org.cinnamon.desktop.background"
MINE = "file:///usr/share/backgrounds/linuxmint/linuxmint.jpg"
OTHER = MINE.replace("linuxmint.jpg", "bookwood_ring.jpg")


def current():
    return subprocess.run(["gsettings", "get", BACKGROUND, "picture-uri-list"], capture_output=True, text=True, check=True).stdout


def installer(*args):
    subprocess.run([sys.executable, ROOT / "installer.py", *args], check=True)
    time.sleep(1.5)


def choose(uri):
    subprocess.run(["gsettings", "set", BACKGROUND, "picture-uri", uri], check=True)
    time.sleep(0.5)


# O Cinnamon só começa a cuidar do papel de parede alguns segundos depois de abrir.
for n in range(40):
    choose((OTHER, MINE)[n % 2])
    if n % 2 and MINE in current():
        break
check("papel de parede da pessoa em uso", MINE in current(), current())
installer("install", "dark")
check("o tema aplica o seu", "mintd-dark.jpg" in current(), current())
installer("install", "light")
check("trocar para o claro", "mintd-light.jpg" in current(), current())
installer("uninstall")
check("remover devolve o da pessoa", MINE in current(), current())

# Quem escolhe pela janela de Configurações grava a lista direto, sem picture-uri.
chosen = current().replace(MINE, OTHER)
subprocess.run(["gsettings", "reset", BACKGROUND, "picture-uri"], check=True)
time.sleep(1)
subprocess.run(["gsettings", "set", BACKGROUND, "picture-uri-list", chosen], check=True)
installer("install", "dark")
installer("uninstall")
check("remover devolve o escolhido nas Configurações", OTHER in current(), current())

# O Cinnamon destaca o applet recém-adicionado depois de 300 ms, e reclama se ele
# já tiver sido recarregado, como ao instalar e remover em seguida.
finish(ignore="which is not in the stage")
