"""Recolore l'interface d'After Effects (accent bleu -> autre teinte) en modifiant deux DLL.

Usage :
    python ae_theme_couleur.py appliquer [--teinte 0] [--saturation 1] [--version 2027]
    (fenêtre : ae_couleur_interface.pyw)
    python ae_theme_couleur.py restaurer [--version 2027]

Ce que ça touche (AE doit être fermé) :
- dvaui.dll : couleurs d'accent de l'interface Spectrum (boutons, cases, focus, sélection),
  stockées en triplets de flottants RGB. Chaque bleu connu est tourné vers --teinte
  en gardant saturation et luminosité.
- AfterFXLib.dll : thème « Drover » en XML embarqué (texte chaud bleu, barres de progression,
  contour de focus) : les teintes h="218/213/195/179" deviennent --teinte.

Les originaux sont copiés dans %LOCALAPPDATA%\\AE theme couleur\\<version>\\originaux avant toute
modification. La copie dans Program Files demande les droits admin : Windows affiche une
fenêtre UAC à accepter. Après une mise à jour d'AE, relancer « appliquer » (le script repère
que les fichiers ont changé et refait la sauvegarde).
"""
import argparse
import colorsys
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

# Bleus d'accent Spectrum 1 et 2 relevés dans dvaui.dll (AE 2027).
BLEUS_SPECTRUM = """
274DEA 3B63FB 4069FD 4B75FF 5681FF 345BF8 6995FE 5D89FF
0265DC 147AF3 72B7F9 5EAAF7 0054B6 0367E0 066CE7 0059C2 54A3F6 005CC8 4096F3
348FF4 1D80F5 8FCAFC 7CBDFA 3892F3 1379F3 96CEFD 78BBFA 59A7F6
004491 004DA3 004EA6 2680EB 1473E6 378EF0 4B9CF5 5AA9FA 0D66D0 095ABA
""".split()
TEINTES_DROVER = ["218", "213", "195", "179"]
FICHIERS = ["dvaui.dll", "AfterFXLib.dll"]


def dossier_ae(version):
    d = rf"C:\Program Files\Adobe\Adobe After Effects {version}\Support Files"
    if not os.path.isdir(d):
        sys.exit(f"After Effects {version} not found: {d}")
    return d


def dossier_travail(version):
    d = os.path.join(os.environ["LOCALAPPDATA"], "AE theme couleur", str(version))
    os.makedirs(os.path.join(d, "originaux"), exist_ok=True)
    os.makedirs(os.path.join(d, "patch"), exist_ok=True)
    return d


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def ae_ouvert():
    r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq AfterFX.exe"], capture_output=True, text=True)
    return "AfterFX.exe" in r.stdout


def tourner(hexa, teinte, saturation=1.0):
    r, g, b = (int(hexa[i:i + 2], 16) / 255 for i in (0, 2, 4))
    _, s, v = colorsys.rgb_to_hsv(r, g, b)
    nr, ng, nb = colorsys.hsv_to_rgb(teinte / 360, s * saturation, v)
    return tuple(round(x * 255) for x in (nr, ng, nb))


def triplet(rgb):
    return struct.pack("<3f", *(c / 255 for c in rgb))


def patch_dvaui(data, teinte, saturation=1.0):
    data = bytearray(data)
    pris = set()
    # Les couleurs qui finissent par FF passent en dernier : souvent ce sont les trois derniers
    # flottants d'un RGBA (G, B, alpha=1) déjà couvert par un autre bleu.
    ordre = sorted(BLEUS_SPECTRUM, key=lambda h: h.endswith("FF"))
    n = 0
    for h in ordre:
        src = triplet(tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)))
        dst = triplet(tourner(h, teinte, saturation))
        for m in re.finditer(re.escape(src), data):
            zone = set(range(m.start(), m.start() + 12))
            if zone & pris:
                continue
            data[m.start():m.start() + 12] = dst
            pris |= zone
            n += 1
    return bytes(data), n


def patch_afterfxlib(data, teinte):
    debut = data.find(b"<!DOCTYPE ThemeColors")
    if debut < 0:
        sys.exit("Drover theme not found in AfterFXLib.dll: this AE version is not supported.")
    fin = data.find(b"</ThemeColors>", debut)
    xml = data[debut:fin]
    nouvelle = ("%03d" % teinte).encode()
    n = 0
    for t in TEINTES_DROVER:
        n += xml.count(b'h="' + t.encode() + b'"')
        xml = xml.replace(b'h="' + t.encode() + b'"', b'h="' + nouvelle + b'"')
    return data[:debut] + xml + data[fin:], n


def copier_admin(paires):
    """Copie (source, destination) avec élévation : Windows affiche l'UAC."""
    lignes = ["$ErrorActionPreference = 'Stop'"]
    for src, dst in paires:
        lignes.append(f"Copy-Item -LiteralPath '{src}' -Destination '{dst}' -Force")
    ps1 = os.path.join(tempfile.gettempdir(), "ae_theme_couleur_copie.ps1")
    with open(ps1, "w", encoding="utf-8-sig") as f:
        f.write("\r\n".join(lignes))
    cmd = (f"$p = Start-Process powershell -Verb RunAs -Wait -PassThru -WindowStyle Hidden "
           f"-ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','\"{ps1}\"'; exit $p.ExitCode")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", cmd])
    os.remove(ps1)
    return r.returncode == 0


def appliquer(version, teinte, saturation=1.0, log=print):
    ae, travail = dossier_ae(version), dossier_travail(version)
    manifeste_p = os.path.join(travail, "manifeste.json")
    manifeste = json.load(open(manifeste_p)) if os.path.exists(manifeste_p) else {}
    paires = []
    for nom in FICHIERS:
        installe = os.path.join(ae, nom)
        orig = os.path.join(travail, "originaux", nom)
        h = sha(installe)
        info = manifeste.get(nom, {})
        if h != info.get("original") and h != info.get("patch"):
            # Premier passage, ou AE mis à jour : le fichier installé est le nouvel original.
            shutil.copy2(installe, orig)
            info = {"original": h}
            log(f"Backed up: {nom}")
        data = open(orig, "rb").read()
        if sha(orig) != info["original"]:
            sys.exit(f"Backup of {nom} is damaged, stopping.")
        if nom == "dvaui.dll":
            neuf, n = patch_dvaui(data, teinte, saturation)
        else:
            neuf, n = patch_afterfxlib(data, teinte)
        if len(neuf) != len(data):
            sys.exit(f"Size of {nom} changed, stopping.")
        sortie = os.path.join(travail, "patch", nom)
        open(sortie, "wb").write(neuf)
        info["patch"] = sha(sortie)
        manifeste[nom] = info
        log(f"{nom}: {n} colors replaced")
        paires.append((sortie, installe))
    json.dump(manifeste, open(manifeste_p, "w"), indent=2)
    log("Copying into After Effects (accept the Windows prompt)...")
    if not copier_admin(paires):
        sys.exit("Copy refused or failed: nothing changed in After Effects.")
    ok = all(sha(dst) == sha(src) for src, dst in paires)
    log("Color applied." if ok else "Check failed: run again or restore.")


def restaurer(version, log=print):
    ae, travail = dossier_ae(version), dossier_travail(version)
    paires = []
    for nom in FICHIERS:
        orig = os.path.join(travail, "originaux", nom)
        if not os.path.exists(orig):
            sys.exit(f"No backup for {nom}.")
        paires.append((orig, os.path.join(ae, nom)))
    log("Restoring the originals (accept the Windows prompt)...")
    if not copier_admin(paires):
        sys.exit("Copy refused or failed.")
    ok = all(sha(dst) == sha(src) for src, dst in paires)
    log("Original blue restored." if ok else "Check failed.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["appliquer", "restaurer"])
    ap.add_argument("--teinte", type=int, default=0, help="hue in degrees (0 red, 120 green, 280 purple)")
    ap.add_argument("--saturation", type=float, default=1.0, help="0 = white, 1 = original saturation")
    ap.add_argument("--version", default="2027")
    a = ap.parse_args()
    if ae_ouvert():
        sys.exit("Close After Effects first.")
    if a.action == "appliquer":
        appliquer(a.version, a.teinte % 360, max(0.0, min(1.0, a.saturation)))
    else:
        restaurer(a.version)
