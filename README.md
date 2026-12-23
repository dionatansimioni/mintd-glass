# MintD Glass

**A blur theme for Cinnamon.** Frosted glass panel, menus and windows, rounded
corners everywhere, light and dark modes. Made for Linux Mint 27.

[Compare before and after with a slider](https://dionatansimioni.github.io/mintd-glass/) · [Português](README.pt-BR.md)

![MintD Glass, dark mode](docs/img/menu-after.webp)

## Install

```sh
git clone https://github.com/dionatansimioni/mintd-glass.git
cd mintd-glass
./install.sh
```

| Command | What it does |
|---|---|
| `./install.sh` | installs in dark mode |
| `./install.sh light` | installs in light mode |
| `./install.sh --mode light` or `dark` | switches modes |
| `./install.sh --no-root` | never asks for a password |

Then close and reopen Nemo and your terminal windows. To update, run `git pull`
and `./install.sh` again.

**Requirements:** Linux Mint 27 with Cinnamon 6.8. It was built and tested on
Wayland only; other versions and X11 are untested.

**About the password:** it is optional. It copies the themes, icons and font to
`/usr/local/share`, so programs that run as administrator follow the theme, and
adds one file to `/usr/share/folder-color-switcher/colors.d` for Nemo folder
colors. Everything else stays in your home folder.

## Remove

```sh
./install.sh --uninstall
```

This deletes everything that was installed and restores the look you had before.
Your original preferences are saved on the first install.

**If the desktop does not load properly:** press `Ctrl+Alt+F3`, log in and run
`python3 ~/.local/share/mintd-glass/installer.py uninstall`.

## What changes from stock Mint

| | Stock Mint | MintD Glass |
|---|---|---|
| **Windows** | Opaque title bars and sidebars | Translucent, with live blur of whatever is behind: wallpaper and other windows |
| **Corners** | Many windows end in square bottom corners | The same curve on all four corners, in every app, with an adjustable radius |
| **Menu** | Sidebar with places and favorites, search at the bottom | Search first, favorites in a grid, list or grid of apps, resizable, can open centered |
| **Panel** | Opaque bar attached to the edge, windows on the left | Floating glass bar, windows in the center, indicator visible on any wallpaper |
| **Maximized** | The panel never changes | The panel slides to the edge and turns opaque, with an animation |
| **Terminal** | Opaque background | Glass background and a readable color palette |
| **Apps** | Each toolkit has its own spacing and blue | One palette, a softer blue, window buttons at the same distance from the edge |
| **Settings** | Strong divider lines, no hover feedback | No heavy lines, and items light up under the pointer |

There is more in the details:

- App icons keep each brand's original artwork; folders and symbols come from Mint-Y
- Inter as the interface font, and new light and dark wallpapers
- Dialogs open in place instead of jumping across the screen
- Rounded window previews in the window list and Alt+Tab
- Flatpak apps follow the theme (read-only access to the theme files)

<details>
<summary>Before and after, side by side</summary>

| Windows | |
|---|---|
| ![Before](docs/img/files-before.webp) | ![After](docs/img/files-after.webp) |

| Corners | |
|---|---|
| ![Before](docs/img/corner-before.webp) | ![After](docs/img/corner-after.webp) |

| Menu | |
|---|---|
| ![Before](docs/img/menu-before.webp) | ![After](docs/img/menu-after.webp) |

| Panel | |
|---|---|
| ![Before](docs/img/calendar-before.webp) | ![After](docs/img/calendar-after.webp) |

| Maximized | |
|---|---|
| ![Before](docs/img/maximized-before.webp) | ![After](docs/img/maximized-after.webp) |

| Terminal | |
|---|---|
| ![Before](docs/img/terminal-before.webp) | ![After](docs/img/terminal-after.webp) |

| Apps | |
|---|---|
| ![Before](docs/img/apps-before.webp) | ![After](docs/img/apps-after.webp) |

| Settings | |
|---|---|
| ![Before](docs/img/settings-before.webp) | ![After](docs/img/settings-after.webp) |

</details>

In the dark screenshots both sides use the same wallpaper, so only the theme changes.

## Options

- **Menu:** right-click its icon and choose *Configure*: icon, list or grid,
  symbolic icons, favorites per row, centered position, keyboard shortcut.
- **Blur and corners:** *System Settings → Extensions → MintD Glass*: corner
  radius, blur strength, and apps to leave out.

## Known limitations

- Notifications and Alt+Tab are nearly solid, without blur, so they stay readable.
- Qt and Electron apps get rounded corners but keep their own colors.
- Maximized and full-screen windows have square corners on purpose.
- On X11 the space reserved for the panel is larger than the docked bar.

## What is in here

| Folder | Content |
|---|---|
| `extension/` | MintD Glass extension: blur, rounded corners, floating panel |
| `applet/` | MintD Menu |
| `theme/` | colors, panel measurements and styles applied on top of Mint-Y |
| `wallpapers/`, `fonts/` | original artwork and the Inter typeface |
| `tools/` | generators and the isolated session used for development |
| `tests/` | `tests/run-all.sh` runs everything |
| `docs/` | the website, and [notes on Cinnamon Spices](docs/spices.md) (Portuguese) |

Code comments and commit messages are in Portuguese. See
[CONTRIBUTING.md](CONTRIBUTING.md) before changing something.

## License

GPL-3.0-or-later. The themes derive from [Mint-Y](https://github.com/linuxmint/mint-themes),
by the Linux Mint team. The Inter typeface uses the SIL OFL 1.1
(`fonts/LICENSE-Inter.txt`). Independent project, not affiliated with Linux Mint.
