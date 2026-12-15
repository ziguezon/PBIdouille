# -*- coding: utf-8 -*-
"""Projet de démonstration exigé par les tests.

Les suites travaillent sur une COPIE d'un vrai projet PBIP — c'est ce qui leur
donne leur valeur : elles lisent du TMDL et des visual.json authentiques plutôt
que des fixtures inventées. Ce projet n'est PAS versionné (le dépôt ne contient
que l'outil), donc un clone frais ne l'a pas.

Plutôt que de planter avec une trace illisible, les tests s'arrêtent alors
proprement en disant ce qui manque et comment le fournir.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Les tests lisent une COPIE FIGÉE des projets, PowerBI_tests\, sœur de
# PowerBI\ : le vrai projet change au fil du travail, et des tests écrits
# contre son état d'un jour échouaient dès qu'on y ajoutait une cible ou un
# visuel. tests/figer_projet_demo.py crée ou rafraîchit cette copie.
# PBIDOUILLE_PROJETS_TESTS désigne un autre dossier.
PROJETS = Path(os.environ.get("PBIDOUILLE_PROJETS_TESTS", "").strip()
               or Path(__file__).resolve().parents[2] / "PowerBI_tests")
# l'app et les moteurs lancés par les tests (chemins.PROJETS) la lisent aussi
os.environ["PBIDOUILLE_PROJETS"] = str(PROJETS)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bidouille" / "moteurs"))
import chemins                                      # noqa: E402

PROJET_DEMO = chemins.PROJET_DEMO


def exiger_projet(racine, nom: str = PROJET_DEMO, *fichiers):
    """Vérifie que le projet de démo est là ; sinon, sort en code 0 (test
    ignoré, pas échoué) avec un message actionnable."""
    racine = Path(racine)
    manque = [nom + s for s in (".pbip", ".Report", ".SemanticModel")
              if not (racine / (nom + s)).exists()]
    manque += [f for f in fichiers if not (racine / f).exists()]
    if not manque:
        return True
    print("IGNORE : le projet de demonstration est absent de " + str(racine))
    print("   manque : " + ", ".join(manque))
    print("   Ces suites travaillent sur une copie figee d'un projet PBIP reel ;")
    print("   elle n'est pas versionnee (le depot ne porte que l'outil). La creer")
    print("   avec : py tests/figer_projet_demo.py (copie de PowerBI vers")
    print("   PowerBI_tests), ou poser un projet « " + nom + " » dans " + str(PROJETS) + ".")
    sys.exit(0)


def retirer_cibles(semantic_dir, calcul="Cible"):
    """Retire d'une COPIE du modèle les cibles que le projet porte déjà : les
    mesures « … cible… » et leurs lignes « Cible » dans les paramètres de
    champ. Pour les tests qui posent leurs propres cibles et ont besoin de
    savoir quels KPI n'en ont pas : le projet réel en gagne au fil du travail.
    Rend les noms de mesures retirés."""
    import re
    tables = Path(semantic_dir) / "definition" / "tables"
    retirees = []
    tmdl = tables / "_mesures.tmdl"
    texte = tmdl.read_text(encoding="utf-8")
    mot = calcul.lower()
    bloc = re.compile(r"^\tmeasure '([^']* " + re.escape(mot) + r"[^']*)'.*?(?=^\t(?!\t)|\Z)",
                      re.M | re.S)
    retirees = bloc.findall(texte)
    tmdl.write_text(bloc.sub("", texte), encoding="utf-8")
    ligne = re.compile(r"^[^\n]*, \"" + re.escape(calcul) + r"\", \"[^\n]*\n", re.M)
    for fp in tables.glob("*.tmdl"):
        t = fp.read_text(encoding="utf-8")
        t2 = ligne.sub("", t)
        # la dernière ligne retirée laisse une virgule devant l'accolade
        t2 = re.sub(r",(\s*\n\t*\})", r"\1", t2)
        if t2 != t:
            fp.write_text(t2, encoding="utf-8")
    return retirees


def ajouter_cibles(semantic_dir, kpis, field_parameter="P_Indicateurs_parCalcul",
                   dossier="_cibles", calcul="Cible",
                   variations=("écart", "écart %"), branches=("YTD",)):
    """Donne des CIBLES à quelques KPI d'une COPIE du modèle, comme dans un
    vrai rapport : la cible racine (« Weight cible ») dans son dossier dédié et au
    paramètre de champ (Calcul « Cible »), ses faces de branche au paramètre
    aussi — mais ses VARIATIONS (« Weight cible écart »…) seulement dans le
    modèle, hors paramètre de champ. Rend les noms de mesures créés."""
    import re
    tables = Path(semantic_dir) / "definition" / "tables"
    tmdl = tables / "_mesures.tmdl"
    texte = tmdl.read_text(encoding="utf-8")
    ajouts, lignes, crees = [], [], []
    ordre = 900
    for k in kpis:
        racine = f"{k} {calcul.lower()}"
        noms = [(racine, dossier)]
        noms += [(f"{racine} {b}", None) for b in branches]
        for v in variations:
            noms.append((f"{racine} {v}", None))
            noms += [(f"{racine} {b} {v}", None) for b in branches]
        for nom, dos in noms:
            if f"\tmeasure '{nom}' =" in texte:     # le projet l'a déjà
                continue
            ajouts.append(f"\tmeasure '{nom}' = 0\n"
                          + (f"\t\tdisplayFolder: {dos}\n" if dos else "")
                          + f"\t\tlineageTag: cible-{len(ajouts)}\n\n")
            crees.append(nom)
        for nom, branche in [(racine, "Réel")] + [(f"{racine} {b}", b)
                                                  for b in branches]:
            lignes.append(f'\t\t\t\t    ("{calcul}", NAMEOF([{nom}]), {ordre}, '
                          f'"{k}", "{calcul}", "{branche}")')
            ordre += 1
    coupe = texte.find("\tpartition ")
    tmdl.write_text(texte[:coupe] + "".join(ajouts) + texte[coupe:],
                    encoding="utf-8")
    fp = tables / (field_parameter + ".tmdl")
    ftexte = fp.read_text(encoding="utf-8")
    m = list(re.finditer(r"^\t{4}\}\s*$", ftexte, re.M))[-1]
    fp.write_text(ftexte[:m.start()] + ",\n" + ",\n".join(lignes) + "\n"
                  + ftexte[m.start():], encoding="utf-8")
    return crees


def reglages_jetables(nom: str):
    """Pointe l'app sur un magasin de réglages JETABLE, vidé avant et après.

    À appeler avant de construire la fenêtre : ouvrir un projet l'inscrit dans
    les récents et comme « dernier projet ». Sans ça, une suite qui ouvre la
    copie temporaire d'un projet laissait l'app de l'usager rouvrir ce dossier
    temporaire (disparu) au lancement suivant."""
    import atexit
    from qtpy.QtCore import QSettings
    from core import project as prj
    prj.ORG_REGLAGES = "ChopChop"
    prj.APP_REGLAGES = "BIdouille_TEST_" + nom
    prj._ANCIEN_MAGASIN = ("PBIdouille_TEST_" + nom,) * 2

    def vider():
        prj.reglages().clear()
        QSettings(*prj._ANCIEN_MAGASIN).clear()
    vider()
    atexit.register(vider)
