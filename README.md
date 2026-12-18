# Viaduct

A Kitty setup for Arch Linux with a custom tab bar, a Bash prompt and a tiny pixel art editor.

![Viaduct with two tabs and its pixel art welcome screen](docs/viaduct.png)

## Install

On an up-to-date **Arch Linux** desktop, download or clone the repository. Open a terminal in the project folder and run

```sh
./install.sh
```

If your archive tool drops executable permissions, use `bash install.sh`. Run it as your regular user. The installer uses `sudo pacman` only for missing packages. It checks the configuration, backs up affected files and prints a restore command. Open a new Kitty window when it finishes.

Viaduct uses Bash inside Kitty. It reads your existing `~/.bashrc` and leaves your login shell unchanged. Reinstalling restores the bundled settings and keeps your current artwork and gallery.

## Make it yours

Click **⚙** or press **Ctrl + Shift + ,** to open Settings.

- **Appearance** — choose one of five themes and adjust opacity, font, spacing and cursor.
- **Colors** — customize the palette, tabs and borders. Find **Close button hover (×)** under **Tabs and panes**.
- **Info** — edit the tab bar label and choose what appears in the welcome screen and prompt.
- **Artwork** — paint on a 26 × 12 grid, import a PNG or save a copy to the gallery.

Click **Save** to apply changes. Open a new tab to see updated artwork and prompt settings.

<p align="center">
  <img src="docs/colors.png" width="46%" alt="Color settings with the close button hover swatch">
  <img src="docs/artwork.png" width="46%" alt="Pixel editor with a live terminal preview">
</p>

## Shortcuts

Hold **Ctrl + Shift** with any key below.

| Key | Action |
| --- | --- |
| `F1` | Show the full shortcut list |
| `T` | Open a tab in the current directory |
| `Enter` / `J` | Split right / below |
| Arrow keys | Move between panes |
| `Z` | Zoom or restore a pane |
| `F4` | Open htop |
| `F5` | Reload Kitty settings |

## Restore

Use the backup path printed during installation. Restoring replaces the Viaduct files with their previous versions and leaves installed packages in place.

```sh
./install.sh --restore ~/.local/state/viaduct/backup-XXXXXXXX
```

## Compatibility

Tested on **Arch Linux · GNOME · Wayland · Kitty 0.51.1**. The tab controls use Kitty internals. Hover effects depend on its GLFW backend and may be unavailable with multiple identical windows in one process. Transparency is included. Background blur depends on your desktop compositor, such as GNOME with Blur my Shell.

To run the offline tests on a machine with the dependencies installed, use `/usr/bin/python -m unittest discover -s tests` and `./tests/install.sh`.
