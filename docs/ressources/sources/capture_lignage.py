"""Les captures de l'article 6.1 (Lignage), sur le rapport fictif « Le
Fournil » (rapport_vitrine.py) : plusieurs genres de sources, des requêtes en
chaîne, des tables calculées, six pages.

    py docs\\ressources\\sources\\capture_lignage.py

Deux genres d'images : l'onglet tel qu'on le voit (barre d'outils, fiche),
et le graphe seul, rendu à une échelle où ses boîtes se lisent. Le graphe d'un
vrai rapport est plus large que l'écran : réduit à la largeur de l'onglet, ses
noms ne se lisent plus.

Le rapport est créé dans un dossier temporaire, avec un magasin de réglages
jetable, puis effacé. Aucun chemin de l'usager ne paraît dans les images."""
import os
import shutil
import stat
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
OUTIL = ICI.parents[2]                               # PBIdouille/
IMAGES = ICI.parent / "images"
sys.path[:0] = [str(ICI), str(OUTIL), str(OUTIL / "bidouille"),
                str(OUTIL / "bidouille" / "moteurs"), str(OUTIL / "tests")]
import rapport_vitrine                               # noqa: E402

c = Path(tempfile.mkdtemp(prefix="pbid_lignage_"))
pbip = rapport_vitrine.creer(c / "Fournil")
os.environ["PBIDOUILLE_PROJETS"] = str(pbip.parent)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", "C:/Windows/Fonts")

from _fixture import reglages_jetables              # noqa: E402
reglages_jetables("capture_lignage")
from core.project import reglages                    # noqa: E402
reglages().setValue("last_pbip", str(pbip))

from qtpy.QtCore import QRectF                       # noqa: E402
from qtpy.QtGui import QImage, QPainter              # noqa: E402
from qtpy.QtWidgets import QApplication, QMessageBox  # noqa: E402
import app as appmod                                 # noqa: E402
from lignage import BANDES                           # noqa: E402

QMessageBox.exec = QMessageBox.exec_ = lambda *a, **k: 0
qa = QApplication.instance() or QApplication([])
appmod.apply_app_theme(qa, appmod.APP_EMOJI, "PBIdouille.Radiographie")
w = appmod.BidouilleWindow()
w.resize(1900, 900)
w.show()
w._afficher_journal(False, memoriser=False)
w.tabs.setCurrentWidget(w.tab_radio)
t = w.tab_radio
vl = t.vue_lignage


def attendre():
    for _ in range(6):
        qa.processEvents()


def capturer(nom):
    """L'onglet, tel qu'on le voit."""
    attendre()
    t.grab().save(str(IMAGES / nom))
    print("écrit :", (IMAGES / nom).relative_to(OUTIL))


def rendre(nom, jusqua=None, echelle=1.25):
    """Le graphe seul, à `echelle` ; `jusqua` : la dernière bande gardée à
    droite, None pour tout le graphe."""
    attendre()
    r = vl.scene.sceneRect()
    if jusqua is not None:
        gardees = [b.sceneBoundingRect() for b in vl.boites.values()
                   if BANDES.index(b.noeud["bande"]) <= BANDES.index(jusqua)]
        droite = max(g.right() for g in gardees)
        bas = max(g.bottom() for g in gardees)
        r = QRectF(r.left(), r.top(), droite + 24 - r.left(), bas + 24 - r.top())
    img = QImage(int(r.width() * echelle), int(r.height() * echelle), QImage.Format_ARGB32)
    img.fill(vl.vue.backgroundBrush().color())
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    vl.scene.render(p, QRectF(0, 0, img.width(), img.height()), r)
    p.end()
    img.save(str(IMAGES / nom))
    print("écrit :", (IMAGES / nom).relative_to(OUTIL), f"({img.width()} x {img.height()})")


def noeud(genre, texte):
    return next(n for n, x in vl.graphe["noeuds"].items()
                if x["genre"] == genre and texte in x["libelle"])


def fiche(oui):
    t._montrer_fiche(oui)
    attendre()
    if oui:
        t._split.setSizes([1000, 430])
    attendre()


def remettre():
    vl.cb_chaine.setChecked(False)
    vl.deplies.clear()
    vl._reconstruire(None)
    vl.masquer_bandes(set())
    vl.choisir_pages(None)
    vl.cb_tout.setChecked(False)
    vl.puces_sens.choisir("deux")
    attendre()


def garder(*bandes):
    vl.masquer_bandes(set(BANDES) - set(bandes))


attendre()
t.vues.setCurrentWidget(vl)
attendre()

# 1. Le graphe entier, rien de choisi : sa forme, de la source à la page
fiche(False)
vl.ajuster()
capturer("lignage_ensemble.png")

# 2. Une source SQL Server : ses requêtes en chaîne, jusqu'aux mesures
vl.choisir(noeud("source", "srv-fournil · Fournil"))
rendre("lignage_source.png", jusqua="mesures")

# 3. La chaîne seule d'un visuel, de ses sources à sa page
vl.choisir(noeud("visuel", "Ventes selon la pluie"))
vl.cb_chaine.setChecked(True)
rendre("lignage_chaine.png")
remettre()

# 4. La fiche : un visuel, avec seulement Sources, Mesures, Filtres et Visuels
fiche(True)
garder("source", "mesures", "filtre", "visuel")
vl.choisir(noeud("visuel", "Par magasin"))
vl.ajuster()
capturer("lignage_fiche.png")
remettre()

# 5. Des colonnes masquées : Sources, Mesures et Visuels seuls
fiche(False)
garder("source", "mesures", "visuel")
vl.ajuster()
capturer("lignage_colonnes.png")

# 6. Sources et Pages seules : quelle source sert à quelle page
garder("source", "page")
vl.ajuster()
vl.choisir(noeud("page", "Budget"))
capturer("lignage_sources_pages.png")
remettre()

# 7. Une base dépliée : la chaîne d'une seule mesure
garder("mesures", "visuel", "page")
vl.choisir_mesure("Ventes YoY %")
vl.ajuster()
capturer("lignage_mesure.png")
remettre()

# 8. Ce qui ne mène à aucun visuel, en pointillés
vl.cb_tout.setChecked(True)
rendre("lignage_inutilise.png", jusqua="mesures")

w.close()
shutil.rmtree(c, onerror=lambda f, p, e: (os.chmod(p, stat.S_IWRITE), f(p)))
