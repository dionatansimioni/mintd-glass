# Tema Diolinux para Linux Mint (Cinnamon)

Visual translúcido com blur, cantos arredondados em todas as janelas e modos
claro e escuro, para Linux Mint 27 com Cinnamon 6.8.

![Modo escuro](docs/dark.png)
![Modo claro](docs/light.png)

## Instalar

    ./install.sh              # escuro
    ./install.sh light        # claro

| Comando | Efeito |
|---|---|
| `./install.sh --mode light` ou `dark` | alterna o modo |
| `./install.sh --uninstall` | remove tudo e restaura o visual anterior |
| `./install.sh --no-root` | não pede senha (sem cores de pastas no Nemo e sem tema nos programas de administrador) |

Quase tudo vai para a sua pasta pessoal. Com a sua senha, o instalador também
copia temas, ícones e fonte para `/usr/local/share` (para os programas de
administrador) e cria `/usr/share/folder-color-switcher/colors.d/Diolinux.json`
(cores de pastas do Nemo). A desinstalação remove os dois. As preferências
anteriores ficam em `~/.local/share/diolinux-theme/backup.json`, e a lista do que
foi instalado, em `installed.json`: ao atualizar, o que a versão nova não usa mais
é apagado.

**Se algo der errado:** `Ctrl+Alt+F3`, entre com seu usuário e execute
`python3 ~/.local/share/diolinux-theme/installer.py uninstall`.

## Opções do menu

Clique com o botão direito no ícone do menu → **Configurar**: ícone do menu,
aplicativos em lista ou grade (nela, um botão revela as categorias), ícones simbólicos nas categorias, favoritos por
linha, menu no centro da tela e atalho de teclado.

## O que há aqui

| Pasta | Conteúdo |
|---|---|
| `extension/` | Diolinux Glass: blur e cantos arredondados |
| `applet/` | Diolinux Menu: busca, favoritos em grade, categorias |
| `theme/` | cores (`palette.json`), medidas do painel (`metrics.json`) e estilos aplicados sobre o Mint-Y |
| `wallpapers/`, `fonts/` | arte original e fonte Inter |
| `tools/` | geradores e sessão aninhada para desenvolver |
| `tests/` | `tests/run-all.sh` executa tudo |

## Apps Flatpak

O instalador libera, só para leitura, `~/.themes` e os `gtk.css` do usuário para
todos os Flatpaks, inclusive os que você instalar depois. A desinstalação
retira essa permissão.

## Limitações conhecidas

- Notificações, Alt+Tab e popovers (balões dentro das janelas) são quase
  sólidos, sem blur.
- Programas de administrador (Timeshift, Firewall, Fontes de aplicativos) leem
  uma cópia do tema em `/usr/local/share`. O `install.sh` a cria, pedindo a sua
  senha; com `--no-root`, eles ficam sem o tema.
- No X11, a área reservada para o painel é maior que a barra encostada.
- Alguns apps GTK4 com barra própria, como o Fontes, deixam o botão fechar
  cerca de 3 px mais baixo.
- O vidro vale para apps GTK3, GTK4 e libadwaita. Apps Qt, Electron e outros
  recebem os cantos arredondados, mas mantêm as próprias cores.

- Janelas maximizadas ou em tela cheia ficam com cantos retos, de propósito.
- Só foi testado no Cinnamon 6.8 com Wayland.

## Desenvolver

`tools/nested.sh COMANDO` abre um Cinnamon isolado, sem afetar a sua sessão.
Os temas são gerados por `tools/build-theme.py` a partir do Mint-Y instalado.
Os testes requerem Pillow e gitleaks.

`cjs tests/rules/run.js` testa em um instante as regras que não dependem da tela
(busca e grade do menu, forma das janelas, posição do painel). Os outros testes
usam `tools/bench.py` para conversar com a sessão isolada. Os termos do projeto
estão em [GLOSSARY.md](GLOSSARY.md).

### Auditoria visual

`tools/audit.py` abre programas em uma sessão isolada, captura cada janela e
mede a distância do botão fechar até as bordas (o padrão é 20 px):

```sh
NEST_SETUP=$PWD/tests/nested-setup.sh tools/nested.sh python3 tools/audit.py /tmp/telas "calc=gnome-calculator"
```

## Licenças

Os temas derivam do Mint-Y (GPL-3+). A fonte Inter usa a OFL 1.1
(`fonts/LICENSE-Inter.txt`).
