# AE Color

Change the accent color of the After Effects interface (the blue of buttons, active tools, focus outlines and scrubbable values) to any color you pick.

Adobe removed the hidden theme colorizing option in After Effects 24.6. This tool brings the effect back by recoloring the blue accent stored in two After Effects files.

## Use

Requirements: Windows, Python 3, After Effects installed in `C:\Program Files\Adobe`. Tested on After Effects 2027.

1. Close After Effects.
2. Double-click `ae_couleur_interface.pyw` (or run `pythonw ae_couleur_interface.pyw`).
3. Pick a color, click **Apply**, and accept the Windows administrator prompt.

**Restore blue** puts the original files back.

Command line, without the window:

```
python ae_theme_couleur.py appliquer --teinte 0 --saturation 1 --version 2027
python ae_theme_couleur.py restaurer --version 2027
```

`--teinte` is the hue in degrees (0 red, 120 green, 280 purple). `--saturation` goes from 0 (white) to 1 (full color).

## What it changes

- `dvaui.dll`: the Spectrum accent blues, stored as RGB float triplets. Each one is rotated to the chosen hue, keeping its brightness.
- `AfterFXLib.dll`: the hues of the "Drover" color theme, an XML file embedded in the DLL.

The original files are backed up to `%LOCALAPPDATA%\AE theme couleur\<version>\originaux` before anything is changed. File sizes never change.

Still blue: the Home screen (a web page) and text selection (a Windows setting).

## Good to know

- An After Effects update replaces the patched files. Run **Apply** again afterwards.
- This is an unofficial modification of Adobe files, for your own machine. Use it at your own risk.
