# -*- coding: utf-8 -*-
"""Tables paramètre : ce qu'affiche chaque rangée.

    py tests\\test_affichage_rangees.py

  1. « l'ICP et le calcul » : « Poids », « Poids 7d avg »… la base n'affiche
     que l'ICP, et le DAX colle le libellé et le calcul ;
  2. « nommer la branche » : la base d'une branche affiche la branche (son
     libellé s'il en a un) au lieu d'un second « Réel », ses variations la
     portent devant leur calcul ;
  3. les deux ensemble, et avec la rangée de base qui affiche l'ICP ;
  4. sans les options, le DAX est celui d'avant ;
  5. la propagation lit ces tables comme les autres ;
  6. l'éditeur propose les deux réglages et les écrit.

Travaille sur une COPIE du projet de démonstration.
"""

from __future__ import annotations

import json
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

exiger_projet(PBI, P, "measures_config.json")
reglages_jetables("affichage_rangees")

import generate_measures as gm                      # noqa: E402
import propagate_cf as pc                           # noqa: E402

_ok = True


def check(label, cond):
    global _ok
    _ok = _ok and bool(cond)
    print(("  ok   " if cond else "  ECHEC ") + label)


TMP = tempfile.TemporaryDirectory(prefix="pbid_affichage_")
D = Path(TMP.name)
for s in (".SemanticModel", ".Report"):
    shutil.copytree(PBI / (P + s), D / (P + s))
for f in (P + ".pbip", "measures_config.json", "TD_Indicateurs.xlsx"):
    shutil.copy2(PBI / f, D / f)
M = D / (P + ".SemanticModel")
T = M / "definition" / "tables"

conf = json.loads((D / "measures_config.json").read_text(encoding="utf-8"))
conf["fieldParameter"] = {
    "enabled": True, "baseLabel": "Réel", "noBranchLabel": "Réel",
    "kpiLabelLookup": {"table": "TD_Indicateurs", "keyColumn": "mesure",
                       "labelColumn": "libelle_indicateur"},
    "tables": [
        {"name": "P_nom", "rows": "kpi_calcul"},
        {"name": "P_nom_mesure", "rows": "kpi_calcul", "kpiLabel": False},
        {"name": "P_branche", "branchInDisplay": True},
        {"name": "P_tout", "rows": "kpi_calcul", "branchInDisplay": True},
        {"name": "P_base", "baseRow": "kpi", "branchInDisplay": True},
        {"name": "P_avant"},
    ]}


def generer(c, dry=False):
    st = gm.generate(M, json.loads(json.dumps(c)), dry_run=dry, remove_orphans=False,
                     log=lambda *_: None, project_dir=D)
    dax = {t["name"]: (T / (t["name"] + ".tmdl")).read_text(encoding="utf-8")
           for t in st["parametres"] if (T / (t["name"] + ".tmdl")).exists()}
    return {t["name"]: t["rangees"] for t in st["parametres"]}, dax


# la sortie du DAX d'avant, pour la comparer
ap, dax = generer(conf)
K = "Weight"
L = next(r["affichage"] for r in ap["P_nom"] if r["indicateur"] == K
         and r["calcul"] == "Réel" and r["branche"] == "Réel")


def vus(table, kpi=K):
    return {(r["calcul"], r["branche"]): r["affichage"] for r in ap[table]
            if r["indicateur"] == kpi}


print("1. l'ICP et le calcul")
v = vus("P_nom")
print("   libellé de", K, ":", L)
check("la base affiche l'ICP seul", v[("Réel", "Réel")] == L)
check("une variation : l'ICP puis son calcul", v[("7d avg", "Réel")] == L + " 7d avg")
check("une cible : l'ICP puis « Cible »",
      ("Cible", "Réel") not in v or v[("Cible", "Réel")] == L + " Cible")
check("le DAX colle le libellé et le calcul",
      "LOOKUPVALUE('TD_Indicateurs'[libelle_indicateur], 'TD_Indicateurs'[mesure], \""
      + K + '") & " 7d avg", NAMEOF([' + K + " 7d avg])" in dax["P_nom"])
check("… et la base n'a que le LOOKUPVALUE",
      "    (LOOKUPVALUE('TD_Indicateurs'[libelle_indicateur], 'TD_Indicateurs'[mesure], \""
      + K + '"), NAMEOF([' + K + "])" in dax["P_nom"])
check("par le nom de la mesure : « Weight 7d avg »",
      vus("P_nom_mesure")[("7d avg", "Réel")] == K + " 7d avg"
      and '("' + K + ' 7d avg", NAMEOF([' + K + " 7d avg])" in dax["P_nom_mesure"])
check("rangées rangées ICP par ICP",
      [r["indicateur"] for r in ap["P_nom"]]
      == sorted([r["indicateur"] for r in ap["P_nom"]],
                key=[r["indicateur"] for r in ap["P_nom"]].index))

print("2. nommer la branche")
v = vus("P_branche")
check("hors branche : « Réel », « 7d avg » comme avant",
      v[("Réel", "Réel")] == "Réel" and v[("7d avg", "Réel")] == "7d avg")
check("la base de la branche dit « YTD », plus un second « Réel »",
      v[("Réel", "YTD")] == "YTD")
check("ses variations la portent : « YTD 7d avg »", v[("7d avg", "YTD")] == "YTD 7d avg")
check("aucun affichage en double pour un même ICP",
      len(set(v.values())) == len(v))
check("le DAX dit la même chose", '("YTD 7d avg", NAMEOF([' + K + " YTD 7d avg])"
      in dax["P_branche"])
v = vus("P_avant")
check("sans l'option : deux « Réel », comme avant",
      v[("Réel", "Réel")] == v[("Réel", "YTD")] == "Réel")

conf2 = json.loads(json.dumps(conf))
conf2.setdefault("branches", {}).setdefault("YTD", {})["label"] = "Annuel"
ap, dax = generer(conf2)
check("une branche qui a un libellé l'affiche : « Annuel », « Annuel 7d avg »",
      vus("P_branche")[("Réel", "YTD")] == "Annuel"
      and vus("P_branche")[("7d avg", "YTD")] == "Annuel 7d avg")

print("3. les deux ensemble")
v = vus("P_tout")
check("« Poids », « Poids 7d avg », « Poids Annuel », « Poids Annuel 7d avg »",
      v[("Réel", "Réel")] == L and v[("7d avg", "Réel")] == L + " 7d avg"
      and v[("Réel", "YTD")] == L + " Annuel"
      and v[("7d avg", "YTD")] == L + " Annuel 7d avg")
check("le DAX : le libellé, puis la branche et le calcul",
      '[mesure], "' + K + '") & " Annuel 7d avg", NAMEOF([' + K + " YTD 7d avg])"
      in dax["P_tout"])
v = vus("P_base")
check("base = l'ICP, et sa branche : « Poids », « Poids Annuel », « Annuel 7d avg »",
      v[("Réel", "Réel")] == L and v[("Réel", "YTD")] == L + " Annuel"
      and v[("7d avg", "YTD")] == "Annuel 7d avg")

print("4. sans les options")
conf3 = json.loads(json.dumps(conf))
conf3["fieldParameter"]["tables"] = [{"name": "P_avant", "rows": "kpi"},
                                     {"name": "P_base", "baseRow": "kpi"}]
_ap, dax3 = generer(conf3)
check("par ICP : le LOOKUPVALUE seul, sans concaténation",
      ' & "' not in dax3["P_avant"] and "LOOKUPVALUE(" in dax3["P_avant"])
check("base = ICP : idem, et les variations leur calcul",
      ' & "' not in dax3["P_base"] and '("7d avg", NAMEOF([' + K + " 7d avg])" in dax3["P_base"])

print("5. la propagation")
ap, dax = generer(conf2)
for t in ("P_tout", "P_branche"):
    avant, inverse = pc.read_fp_maps(M, t)
    check(f"{t} se lit comme une autre table",
          (K, "7d avg", "YTD") in avant and len(inverse) == len(ap[t]))

print("6. l'éditeur")
from qtpy.QtWidgets import QApplication             # noqa: E402

app = QApplication.instance() or QApplication([])
import tabs.tab_config as tc                        # noqa: E402
from core.project import Project                    # noqa: E402

conf["fieldParameter"]["tables"] = [{"name": "P_tout", "rows": "kpi_calcul",
                                     "branchInDisplay": True},
                                    {"name": "P_simple"}]
(D / "measures_config.json").write_text(json.dumps(conf, ensure_ascii=False), encoding="utf-8")
ct = tc.ConfigTab()
ct.set_project(Project(D / (P + ".pbip")))
ct.inner.setCurrentIndex(tc.IDX_PARAM)
ed = ct.g_fp_tables
check("le choix « l'ICP et le calcul » est proposé et relu",
      ed.cmb_rows.findData("kpi_calcul") >= 0 and ed.cmb_rows.currentData() == "kpi_calcul")
check("… la rangée de base est alors grisée (elle affiche déjà l'ICP)",
      not ed.cmb_base.isEnabled())
check("« nommer la branche » est relu", ed.chk_branche.isChecked())
ed.liste.setCurrentRow(1)
check("une table sans réglage : décoché, le calcul",
      not ed.chk_branche.isChecked() and ed.cmb_rows.currentData() == "calcul")
check("rien n'a été marqué modifié en se promenant", not ct._dirty)
ed.chk_branche.setChecked(True)
ed.cmb_rows.setCurrentIndex(ed.cmb_rows.findData("kpi_calcul"))
check("cocher marque le config", ct._dirty and ct._save() is True)
ecrit = json.loads((D / "measures_config.json").read_text(encoding="utf-8"))["fieldParameter"]
check("… et l'écrit", ecrit["tables"][1] == {"name": "P_simple", "rows": "kpi_calcul",
                                             "branchInDisplay": True})

ct.deleteLater()
TMP.cleanup()
print("\n" + ("TOUT OK" if _ok else "*** DES ECHECS ***"))
sys.exit(0 if _ok else 1)
