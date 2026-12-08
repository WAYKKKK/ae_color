"""Petite fenêtre pour choisir la couleur d'accent de l'interface d'After Effects.

Lancer : double-clic sur ce fichier, ou  pythonw ae_couleur_interface.pyw
Le travail est fait par ae_theme_couleur.py (même dossier) : sauvegarde des originaux,
copie avec accord Windows (UAC). AE doit être fermé.
"""
import colorsys
import glob
import json
import os
import sys
import threading
import tkinter as tk
from tkinter import colorchooser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ae_theme_couleur as atc  # noqa: E402

FOND, CARTE, TEXTE, DOUX = "#1b1b1b", "#262626", "#e8e8e8", "#8a8a8a"
POLICE = "Segoe UI"
BLEU_REF = "3B63FB"  # bleu d'accent principal d'AE : sert d'aperçu
PRESETS = [("Red", 0, 1.0), ("Orange", 25, 1.0), ("Yellow", 48, 1.0), ("Green", 135, 1.0),
           ("Turquoise", 175, 1.0), ("Purple", 270, 1.0), ("Pink", 325, 1.0), ("White", 0, 0.0)]
CHOIX = os.path.join(os.environ["LOCALAPPDATA"], "AE theme couleur", "choix.json")


def hexa(rgb):
    return "#%02x%02x%02x" % rgb


def apercu(teinte, saturation):
    return hexa(atc.tourner(BLEU_REF, teinte, saturation))


def versions_installees():
    vs = []
    for d in glob.glob(r"C:\Program Files\Adobe\Adobe After Effects *\Support Files\dvaui.dll"):
        v = d.split("Adobe After Effects ")[1].split("\\")[0]
        if v.isdigit():
            vs.append(v)
    return sorted(vs, reverse=True) or ["2027"]


class Fenetre:
    def __init__(self, root):
        self.root = root
        root.title("AE Color")
        root.configure(bg=FOND)
        root.resizable(False, False)

        choix = {"teinte": 0, "saturation": 1.0}
        if os.path.exists(CHOIX):
            try:
                choix.update(json.load(open(CHOIX)))
            except ValueError:
                pass
        self.teinte, self.saturation = choix["teinte"], choix["saturation"]

        cadre = tk.Frame(root, bg=FOND, padx=22, pady=20)
        cadre.pack()

        tk.Label(cadre, text="Interface color", bg=FOND, fg=TEXTE,
                 font=(POLICE, 13, "bold")).pack(anchor="w")
        tk.Label(cadre, text="After Effects must be closed.", bg=FOND, fg=DOUX,
                 font=(POLICE, 9)).pack(anchor="w", pady=(2, 14))

        # Aperçu cliquable : ouvre le sélecteur de couleur
        self.pastille = tk.Canvas(cadre, width=300, height=64, bg=FOND, highlightthickness=0, cursor="hand2")
        self.pastille.pack()
        self.pastille.bind("<Button-1>", lambda e: self.choisir())
        tk.Label(cadre, text="Click to pick another color", bg=FOND, fg=DOUX,
                 font=(POLICE, 8)).pack(pady=(4, 12))

        ligne = tk.Frame(cadre, bg=FOND)
        ligne.pack()
        for nom, t, s in PRESETS:
            c = tk.Canvas(ligne, width=30, height=30, bg=FOND, highlightthickness=0, cursor="hand2")
            c.create_oval(3, 3, 27, 27, fill=apercu(t, s), outline="")
            c.pack(side="left", padx=3)
            c.bind("<Button-1>", lambda e, t=t, s=s: self.regler(t, s))
            c.bind("<Enter>", lambda e, n=nom: self.statut.set(n))
            c.bind("<Leave>", lambda e: self.statut.set(""))

        bas = tk.Frame(cadre, bg=FOND)
        bas.pack(fill="x", pady=(18, 0))
        self.version = tk.StringVar(value=versions_installees()[0])
        menu = tk.OptionMenu(bas, self.version, *versions_installees())
        menu.configure(bg=CARTE, fg=TEXTE, activebackground=CARTE, activeforeground=TEXTE,
                       highlightthickness=0, bd=0, relief="flat", font=(POLICE, 9))
        menu["menu"].configure(bg=CARTE, fg=TEXTE)
        menu.pack(side="left")

        self.bouton_bleu = self.bouton(bas, "Restore blue", CARTE, TEXTE, self.restaurer)
        self.bouton_bleu.pack(side="right")
        self.bouton_ok = self.bouton(bas, "Apply", "#000", "#fff", self.appliquer)
        self.bouton_ok.pack(side="right", padx=(0, 8))

        self.statut = tk.StringVar()
        tk.Label(cadre, textvariable=self.statut, bg=FOND, fg=DOUX, font=(POLICE, 9),
                 wraplength=300, justify="left").pack(anchor="w", pady=(14, 0))
        self.dessiner()

    def bouton(self, parent, texte, fond, encre, action):
        return tk.Button(parent, text=texte, command=action, bg=fond, fg=encre, activebackground=fond,
                         activeforeground=encre, relief="flat", bd=0, padx=14, pady=6,
                         font=(POLICE, 9, "bold"), cursor="hand2")

    def dessiner(self):
        couleur = apercu(self.teinte, self.saturation)
        self.pastille.delete("all")
        self.pastille.create_rectangle(0, 0, 300, 64, fill=couleur, outline="")
        self.bouton_ok.configure(bg=couleur, activebackground=couleur)

    def regler(self, teinte, saturation):
        self.teinte, self.saturation = round(teinte) % 360, max(0.0, min(1.0, saturation))
        self.dessiner()

    def choisir(self):
        rgb, _ = colorchooser.askcolor(color=apercu(self.teinte, self.saturation),
                                       title="Interface color", parent=self.root)
        if rgb:
            h, s, _ = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
            # AE garde sa luminosité : seules la teinte et la saturation comptent.
            self.regler(h * 360, s)

    def lancer(self, travail):
        if atc.ae_ouvert():
            self.statut.set("Close After Effects first.")
            return
        for b in (self.bouton_ok, self.bouton_bleu):
            b.configure(state="disabled")
        self.statut.set("Working... accept the Windows prompt if it appears.")

        def fil():
            messages = []
            try:
                travail(messages.append)
            except SystemExit as e:
                messages.append(str(e))
            except Exception as e:  # noqa: BLE001
                messages.append(f"Error: {e}")
            self.root.after(0, lambda: self.fin(messages[-1] if messages else ""))

        threading.Thread(target=fil, daemon=True).start()

    def fin(self, message):
        for b in (self.bouton_ok, self.bouton_bleu):
            b.configure(state="normal")
        self.statut.set(message)

    def appliquer(self):
        os.makedirs(os.path.dirname(CHOIX), exist_ok=True)
        json.dump({"teinte": self.teinte, "saturation": self.saturation}, open(CHOIX, "w"))
        self.lancer(lambda log: atc.appliquer(self.version.get(), self.teinte, self.saturation, log))

    def restaurer(self):
        self.lancer(lambda log: atc.restaurer(self.version.get(), log))


if __name__ == "__main__":
    racine = tk.Tk()
    Fenetre(racine)
    racine.mainloop()
