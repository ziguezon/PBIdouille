# -*- coding: utf-8 -*-
"""Crée ou rafraîchit la copie figée des projets que lisent les tests.

    py tests/figer_projet_demo.py            crée PowerBI_tests\\ s'il manque
    py tests/figer_projet_demo.py --refaire  le remplace par l'état actuel

La copie vient du dossier de projets de travail (PowerBI\\, ou
PBIDOUILLE_PROJETS) et va dans PowerBI_tests\\ (ou PBIDOUILLE_PROJETS_TESTS).
Les sauvegardes de l'outil ne sont pas copiées.

Rafraîchir la copie change ce que les tests voient : des tests écrits contre
l'ancien état peuvent alors échouer sans qu'aucun code ait bougé. On ne la
refait donc que pour une raison, et on relance la suite tout de suite après.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

OUTIL = Path(__file__).resolve().parents[1]
SOURCE = Path(os.environ.get("PBIDOUILLE_PROJETS", "").strip()
              or OUTIL.parent / "PowerBI")
CIBLE = Path(os.environ.get("PBIDOUILLE_PROJETS_TESTS", "").strip()
             or OUTIL.parent / "PowerBI_tests")
IGNORES = ("_backupsPBIdouille", "_tmdl_backups", "_propagate_backups",
           "_wireframe_backups", "*.bak", ".tmp.drive*")


def main(argv):
    if SOURCE.resolve() == CIBLE.resolve():
        print("La source et la copie sont le même dossier : " + str(SOURCE))
        return 1
    if not (SOURCE / "Fitbit.pbip").exists():
        print("Projet de démonstration introuvable dans " + str(SOURCE))
        return 1
    if CIBLE.exists():
        if "--refaire" not in argv:
            print("La copie existe déjà : " + str(CIBLE))
            print("(--refaire pour la remplacer par l'état actuel)")
            return 0
        shutil.rmtree(CIBLE)
    shutil.copytree(SOURCE, CIBLE, ignore=shutil.ignore_patterns(*IGNORES))
    print("Copie figée : " + str(SOURCE) + " -> " + str(CIBLE))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
