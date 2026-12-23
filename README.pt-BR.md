# MintD Glass

**Um tema com blur para o Cinnamon.** Painel, menus e janelas de vidro, cantos
arredondados em tudo, modos claro e escuro. Feito para o Linux Mint 27.

[Compare antes e depois arrastando a imagem](https://dionatansimioni.github.io/mintd-glass/) · [English](README.md)

![MintD Glass no modo escuro](docs/img/menu-after.webp)

## Instalar

```sh
git clone https://github.com/dionatansimioni/mintd-glass.git
cd mintd-glass
./install.sh
```

| Comando | O que faz |
|---|---|
| `./install.sh` | instala no modo escuro |
| `./install.sh light` | instala no modo claro |
| `./install.sh --mode light` ou `dark` | troca o modo |
| `./install.sh --no-root` | não pede senha |

Depois, feche e abra o Nemo e as janelas do terminal. Para atualizar, execute
`git pull` e `./install.sh` de novo.

**Requisitos:** Linux Mint 27 com Cinnamon 6.8. Foi feito e testado só no
Wayland; outras versões e o X11 não foram testados.

**Sobre a senha:** é opcional. Ela copia os temas, ícones e fonte para
`/usr/local/share`, para que os programas de administrador sigam o tema, e cria
um arquivo em `/usr/share/folder-color-switcher/colors.d`, para as cores de
pastas do Nemo. Todo o resto fica na sua pasta pessoal.

## Remover

```sh
./install.sh --uninstall
```

Apaga tudo o que foi instalado e devolve o visual que você tinha antes. As suas
preferências originais são guardadas na primeira instalação.

**Se a tela não abrir direito:** aperte `Ctrl+Alt+F3`, entre com o seu usuário e
execute `python3 ~/.local/share/mintd-glass/installer.py uninstall`.

## O que muda em relação ao Mint original

| | Mint original | MintD Glass |
|---|---|---|
| **Janelas** | Barras e laterais opacas | Translúcidas, com blur ao vivo do que está atrás: papel de parede e outras janelas |
| **Cantos** | Muitas janelas terminam em quina reta embaixo | A mesma curva nos quatro cantos, em qualquer app, com raio ajustável |
| **Menu** | Lateral com locais e favoritos, busca embaixo | Busca primeiro, favoritos em grade, apps em lista ou grade, redimensionável, pode abrir no centro |
| **Painel** | Barra opaca presa à borda, janelas à esquerda | Barra de vidro flutuante, janelas no centro, indicador visível em qualquer papel de parede |
| **Maximizada** | O painel não muda | O painel desliza até a borda e fica opaco, com animação |
| **Terminal** | Fundo opaco | Fundo de vidro e paleta de cores legível |
| **Apps** | Cada kit gráfico com seu espaçamento e seu azul | Uma só paleta, azul mais brando, botões de janela à mesma distância da borda |
| **Configurações** | Linhas divisórias fortes, sem resposta ao mouse | Sem linhas pesadas, e os itens se destacam sob o ponteiro |

E nos detalhes:

- Ícones de apps com a arte original de cada marca; pastas e símbolos vêm do Mint-Y
- Fonte Inter na interface e novos papéis de parede, claro e escuro
- Diálogos abrem já no lugar, sem pular pela tela
- Miniaturas arredondadas na lista de janelas e no Alt+Tab
- Apps Flatpak seguem o tema (acesso só de leitura aos arquivos dele)

<details>
<summary>Antes e depois, lado a lado</summary>

| Janelas | |
|---|---|
| ![Antes](docs/img/files-before.webp) | ![Depois](docs/img/files-after.webp) |

| Cantos | |
|---|---|
| ![Antes](docs/img/corner-before.webp) | ![Depois](docs/img/corner-after.webp) |

| Menu | |
|---|---|
| ![Antes](docs/img/menu-before.webp) | ![Depois](docs/img/menu-after.webp) |

| Painel | |
|---|---|
| ![Antes](docs/img/calendar-before.webp) | ![Depois](docs/img/calendar-after.webp) |

| Maximizada | |
|---|---|
| ![Antes](docs/img/maximized-before.webp) | ![Depois](docs/img/maximized-after.webp) |

| Terminal | |
|---|---|
| ![Antes](docs/img/terminal-before.webp) | ![Depois](docs/img/terminal-after.webp) |

| Apps | |
|---|---|
| ![Antes](docs/img/apps-before.webp) | ![Depois](docs/img/apps-after.webp) |

| Configurações | |
|---|---|
| ![Antes](docs/img/settings-before.webp) | ![Depois](docs/img/settings-after.webp) |

</details>

Nas fotos do modo escuro, os dois lados usam o mesmo papel de parede, para que só
o tema mude.

## Opções

- **Menu:** clique com o botão direito no ícone e escolha *Configurar*: ícone,
  lista ou grade, ícones simbólicos, favoritos por linha, posição central, atalho.
- **Blur e cantos:** *Configurações do sistema → Extensões → MintD Glass*: raio
  dos cantos, força do blur e apps que ficam de fora.

## Limitações conhecidas

- Notificações e Alt+Tab são quase sólidos, sem blur, para facilitar a leitura.
- Apps Qt e Electron recebem os cantos redondos, mas mantêm as próprias cores.
- Janelas maximizadas ou em tela cheia têm cantos retos, de propósito.
- No X11, o espaço reservado para o painel é maior que a barra encostada.

## O que há aqui

| Pasta | Conteúdo |
|---|---|
| `extension/` | extensão MintD Glass: blur, cantos redondos, painel flutuante |
| `applet/` | MintD Menu |
| `theme/` | cores, medidas do painel e estilos aplicados sobre o Mint-Y |
| `wallpapers/`, `fonts/` | arte original e a fonte Inter |
| `tools/` | geradores e a sessão isolada usada no desenvolvimento |
| `tests/` | `tests/run-all.sh` executa tudo |
| `docs/` | o site e o [estudo sobre o Cinnamon Spices](docs/spices.md) |

Leia o [CONTRIBUTING.md](CONTRIBUTING.md) antes de mudar algo.

## Licença

GPL-3.0 ou posterior. Os temas derivam do [Mint-Y](https://github.com/linuxmint/mint-themes),
da equipe do Linux Mint. A fonte Inter usa a SIL OFL 1.1
(`fonts/LICENSE-Inter.txt`). Projeto independente, sem vínculo com o Linux Mint.
