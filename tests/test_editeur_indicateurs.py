# -*- coding: utf-8 -*-
"""L'éditeur de TD_Indicateurs : l'Excel modifié sans l'ouvrir.

    py tests\\test_editeur_indicateurs.py

  1. ecrire_tableau : cellules, lignes et colonnes écrites, le tableau Excel
     ajusté (zone, colonnes, filtre), les formules gardées ;
  2. ses refus : un en-tête vide ou en double, une cellule hors du tableau
     qui serait écrasée ;
  3. la fenêtre : la grille, ajouter et retirer lignes et colonnes, renommer,
     les mesures manquantes, l'enregistrement et sa sauvegarde ;
  4. ses refus : une clé en double, un Excel verrouillé ;
  5. un classeur vide, celui que crée l'onglet Mesures, se remplit.

Travaille sur une COPIE de l'Excel du projet de démonstration.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
FIT = Path(__file__).resolve().parent.parent
PBI = FIT.parent / "PowerBI_tests"   # copie figée, cf. tests/_fixture.py
if os.environ.get("PBIDOUILLE_PROJETS_TESTS", "").strip():
    PBI = Path(os.environ["PBIDOUILLE_PROJETS_TESTS"].strip())
for p in (FIT, FIT / "bidouille", FIT / "bidouille" / "moteurs", Path(__file__).resolve().parent):
    sys.path.insert(0, str(p))
from _fixture import exiger_projet, reglages_jetables, PROJET_DEMO as P   # noqa: E402

exiger_projet(PBI, P, "TD_Indicateurs.xlsx")
reglages_jetables("editeur_indicateurs")

import openpyxl                                     # noqa: E402

import demarrage                                    # noqa: E402
import xlsx_lecture as xl                           # noqa: E402

_ok = True


def check(label, cond):
    global _ok
    _ok = _ok and bool(cond)
    print(("  ok   " if cond else "  ECHEC ") + label)


TMP = tempfile.TemporaryDirectory(prefix="pbid_editeur_td_")
D = Path(TMP.name)
X = D / "TD_Indicateurs.xlsx"
shutil.copy2(PBI / "TD_Indicateurs.xlsx", X)


def classeur(x=X):
    wb = openpyxl.load_workbook(x)
    ws = wb.worksheets[0]
    lignes = [[c.value for c in r] for r in ws.iter_rows()]
    # ws.tables.items() rend (nom, zone) : values() rend les tableaux
    tables = {t.name: (t.ref, [c.name for c in t.tableColumns],
                       t.autoFilter.ref if t.autoFilter is not None else None)
              for t in ws.tables.values()}
    wb.close()
    return lignes, tables


print("1. ecrire_tableau")
entetes, lignes = xl.lire_tableau(X)
print("   colonnes :", entetes, "·", len(lignes), "lignes")
check("lire_tableau : les en-têtes et les lignes remplies",
      "mesure" in entetes and len(lignes) >= 3)
_l0, tables0 = classeur()
check("le classeur de démonstration est un tableau Excel", len(tables0) == 1)
nom_t = next(iter(tables0))
k = entetes.index("mesure")
neuves = [list(l) for l in lignes[:-1]]                     # une ligne retirée
neuves[0][k + 1 if k + 1 < len(entetes) else 0] = "Libellé changé"
neuves = [l + [i * 10] for i, l in enumerate(neuves, 1)]    # une colonne ajoutée
neuves.append([None] * len(entetes) + ["=B2"])              # une formule
neuves[-1][k] = "Nouvel ICP"
entetes2 = entetes + ["ordre"]
xl.ecrire_tableau(X, entetes2, neuves)
rel, tables = classeur()
ref, cols, filtre = tables[nom_t]
n = len(neuves)
check("les en-têtes et les lignes sont écrits",
      rel[0][:len(entetes2)] == entetes2
      and [r[k] for r in rel[1:n + 1]] == [r[k] for r in neuves])
check("le tableau couvre exactement la nouvelle zone",
      ref == f"A1:{openpyxl.utils.get_column_letter(len(entetes2))}{n + 1}"
      and filtre in (None, ref))
check("… et ses colonnes portent les nouveaux noms", cols == entetes2)
check("la ligne retirée ne laisse rien sous le tableau",
      all(v is None for r in rel[n + 1:] for v in r))
check("une formule reste une formule", rel[n][len(entetes)] == "=B2")
check("relu par lire_tableau : la même chose",
      xl.lire_tableau(X) == (entetes2, [[v for v in r] for r in neuves]))

print("2. les refus d'ecrire_tableau")
for titre, e in (("un en-tête vide", entetes2[:-1] + [""]),
                 ("un en-tête en double", entetes2[:-1] + [entetes2[0].upper()])):
    try:
        xl.ecrire_tableau(X, e, neuves)
        refuse = False
    except ValueError:
        refuse = True
    check(f"{titre} : refusé, rien n'est écrit", refuse and classeur()[1] == tables)
wb = openpyxl.load_workbook(X)
ws = wb.worksheets[0]
col_note = len(entetes2) + 2
ws.cell(1, col_note, "note à garder")
wb.save(X)
wb.close()
try:
    xl.ecrire_tableau(X, entetes2 + ["a", "b"], [r + [1, 2] for r in neuves])
    refuse = False
except ValueError as e:
    refuse = "hors du tableau" in str(e)
check("une cellule remplie hors du tableau n'est jamais écrasée",
      refuse and classeur()[0][0][col_note - 1] == "note à garder")
xl.ecrire_tableau(X, entetes2, neuves[:2])
check("… mais ce qui est hors du tableau reste quand le tableau rétrécit",
      classeur()[0][0][col_note - 1] == "note à garder"
      and classeur()[1][nom_t][0].endswith("3"))

print("2b. ce qui touche le tableau en fait partie")
# l'éditeur des couleurs ajoute ses colonnes à la suite de la feuille sans
# agrandir le tableau : l'éditeur doit les montrer et les y faire entrer
shutil.copy2(PBI / "TD_Indicateurs.xlsx", X)
e0, l0 = xl.lire_tableau(X)
wb = openpyxl.load_workbook(X)
ws = wb.worksheets[0]
ws.cell(1, len(e0) + 1, "couleur_fill")
ws.cell(2, len(e0) + 1, "#123456")
ws.cell(len(l0) + 2, 1, "collée dessous")
ws.cell(1, len(e0) + 3, "séparée")                 # une colonne vide entre les deux
wb.save(X)
wb.close()
e1, l1 = xl.lire_tableau(X)
check("une colonne collée à droite et une ligne collée dessous sont lues",
      e1 == e0 + ["couleur_fill"] and l1[0][-1] == "#123456"
      and l1[-1][0] == "collée dessous" and len(l1) == len(l0) + 1)
xl.ecrire_tableau(X, e1, l1)
rel, tables = classeur()
check("… et le tableau les englobe à l'écriture, sans toucher ce qui est séparé",
      tables[nom_t][1] == e1
      and tables[nom_t][0] == f"A1:{openpyxl.utils.get_column_letter(len(e1))}{len(l1) + 1}"
      and rel[0][len(e0) + 2] == "séparée")

print("3. la fenêtre")
from qtpy.QtWidgets import QApplication, QInputDialog, QMessageBox   # noqa: E402

app = QApplication.instance() or QApplication([])
import tabs.dialog_indicateurs as di                # noqa: E402

shutil.copy2(PBI / "TD_Indicateurs.xlsx", X)
entetes, lignes = xl.lire_tableau(X)
MODELE = [r[k] for r in lignes] + ["ICP neuf A", "ICP neuf B"]
dlg = di.IndicateursDialog(X, key_col="mesure", model_kpis=MODELE, project_root=D)
check("la grille montre l'Excel", dlg.entetes() == entetes
      and dlg.table.rowCount() == len(lignes) and not dlg._sale)
check("deux mesures du modèle manquent, le bouton le dit",
      dlg.manquantes() == ["ICP neuf A", "ICP neuf B"]
      and "(2)" in dlg.btn_manquantes.text() and dlg.btn_manquantes.isEnabled())
dlg._ajouter_manquantes()
check("… et les ajoute, la clé seule remplie",
      dlg.cles()[-2:] == ["ICP neuf A", "ICP neuf B"] and not dlg.manquantes()
      and dlg._sale and not dlg.btn_manquantes.isEnabled())
dlg.table.item(0, k).setText(dlg.table.item(0, k).text())    # sans effet
c = dlg._ajouter_colonne("nom court")
dlg.table.item(0, c).setText("Court")
dlg._renommer_colonne(c, "nom_court")
check("ajouter puis renommer une colonne", dlg.entetes()[-1] == "nom_court")
dlg.table.setCurrentCell(1, 0)
dlg.table.item(1, 0).setSelected(True)
avant = dlg.table.rowCount()
dlg._retirer_lignes()
check("retirer la ligne sélectionnée", dlg.table.rowCount() == avant - 1)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
autre = next(i for i, h in enumerate(dlg.entetes()) if h != "mesure" and h != "nom_court")
nom_autre = dlg.entetes()[autre]
dlg._retirer_colonne(autre)
check("retirer une colonne (après confirmation)", nom_autre not in dlg.entetes())
check("rien n'est écrit avant « Enregistrer »", classeur()[0][0][:len(entetes)] == entetes)
check("enregistrer", dlg.enregistrer() and not dlg._sale)
rel, tables = classeur()
attendu = dlg.entetes()
check("l'Excel a la grille : colonnes, lignes, et le tableau suit",
      rel[0][:len(attendu)] == attendu and tables[nom_t][1] == attendu
      and [r[attendu.index("mesure")] for r in rel[1:dlg.table.rowCount() + 1]] == dlg.cles()
      and rel[1][attendu.index("nom_court")] == "Court")
sauv = list((D / "_backupsPBIdouille").rglob("TD_Indicateurs.xlsx"))
check("l'Excel d'avant est sauvegardé", len(sauv) == 1
      and xl.lire_tableau(sauv[0])[0] == entetes)

print("4. les refus de la fenêtre")
QMessageBox.critical = staticmethod(lambda *a, **k: QMessageBox.Ok)
dlg.table.item(1, dlg._col_cle()).setText(dlg.cles()[0])
check("une clé en double : rien n'est écrit", not dlg.enregistrer()
      and classeur()[0] == rel)
dlg.table.item(1, dlg._col_cle()).setText("Unique")


def verrou(*_a, **_k):
    raise PermissionError("verrouillé")


vrai = xl.substituer
xl.substituer = verrou
check("un Excel ouvert ailleurs : refusé, sans rien abîmer",
      not dlg.enregistrer() and classeur()[0] == rel and dlg._sale)
xl.substituer = vrai
os.utime(X, (1, 1))
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.No)
check("l'Excel a changé depuis l'ouverture : on demande avant d'écraser",
      not dlg.enregistrer() and classeur()[0] == rel)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
check("… et on écrit si on le confirme", dlg.enregistrer())

print("5. un classeur vide se remplit")
V = D / "Vide.xlsx"
demarrage.ecrire_td(V, [])
dv = di.IndicateursDialog(V, key_col="mesure", model_kpis=["A", "B"], project_root=D)
check("le classeur vide : ses en-têtes, aucune ligne",
      dv.entetes() == list(demarrage.COLONNES_TD) and dv.table.rowCount() == 0)
dv._ajouter_manquantes()
dv.table.item(0, 1).setText("Alpha")
check("rempli et enregistré", dv.enregistrer()
      and xl.lire_tableau(V)[1] == [["A", "Alpha", None, None], ["B", None, None, None]]
      and classeur(V)[1][demarrage.FEUILLE_TD][0] == "A1:D3")

dlg._sale = dv._sale = False
dlg.close()
dv.close()
TMP.cleanup()
print("\n" + ("TOUT OK" if _ok else "*** DES ECHECS ***"))
sys.exit(0 if _ok else 1)
