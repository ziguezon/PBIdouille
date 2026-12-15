# -*- coding: utf-8 -*-
"""Tables paramètre : l'ICP affiché par n'importe quelle colonne de
TD_Indicateurs (labelColumn), table par table.

    py tests\\test_libelle_colonne.py

  1. le DAX : la colonne choisie, une case vide retombe sur la mesure, une
     colonne de nombres est convertie ; sans choix, rien ne change ;
  2. l'aperçu lit la même colonne, et prévient d'un libellé en double ;
  3. une colonne absente du modèle : repli, et le journal le dit ;
  4. la propagation lit une table dont l'ICP paraît sous un libellé ;
  5. l'ICP choisi reconnaît la colonne citée dans les réglages ;
  6. l'éditeur propose les colonnes du modèle et écrit le choix.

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
reglages_jetables("libelle_colonne")

from openpyxl import load_workbook                  # noqa: E402

import generate_measures as gm                      # noqa: E402
import propagate_cf as pc                           # noqa: E402

_ok = True


def check(label, cond):
    global _ok
    _ok = _ok and bool(cond)
    print(("  ok   " if cond else "  ECHEC ") + label)


TMP = tempfile.TemporaryDirectory(prefix="pbid_libelle_")
D = Path(TMP.name)
for s in (".SemanticModel", ".Report"):
    shutil.copytree(PBI / (P + s), D / (P + s))
for f in (P + ".pbip", "measures_config.json", "TD_Indicateurs.xlsx"):
    shutil.copy2(PBI / f, D / f)
M = D / (P + ".SemanticModel")
T = M / "definition" / "tables"

# deux colonnes de plus, dans l'Excel ET dans le modèle : un nom court rempli en
# partie, un numéro
wb = load_workbook(D / "TD_Indicateurs.xlsx")
ws = wb.active
entetes = [c.value for c in ws[1]]
n = len(entetes)
ws.cell(1, n + 1, "nom court")
ws.cell(1, n + 2, "numero")
cle = entetes.index("mesure") + 1
ICP = [ws.cell(r, cle).value for r in range(2, ws.max_row + 1)]
COURT = {ICP[0]: "Som", ICP[-1]: 'Pds "kg"'}
for r, k in enumerate(ICP, start=2):
    ws.cell(r, n + 1, COURT.get(k))
    ws.cell(r, n + 2, r - 1)
wb.save(D / "TD_Indicateurs.xlsx")
wb.close()
td = T / "TD_Indicateurs.tmdl"
texte = td.read_text(encoding="utf-8")
i = texte.index("\tpartition ")
td.write_text(texte[:i] + "\tcolumn 'nom court'\n\t\tdataType: string\n\t\tsourceColumn: nom court\n\n"
              "\tcolumn numero\n\t\tdataType: int64\n\t\tsourceColumn: numero\n\n" + texte[i:],
              encoding="utf-8")

conf = json.loads((D / "measures_config.json").read_text(encoding="utf-8"))
conf["fieldParameter"] = {
    "enabled": True, "baseLabel": "Réel", "noBranchLabel": "Réel",
    "kpiLabelLookup": {"table": "TD_Indicateurs", "keyColumn": "mesure",
                       "labelColumn": "libelle_indicateur"},
    "tables": [
        {"name": "P_commun", "rows": "kpi"},
        {"name": "P_court", "rows": "kpi", "labelColumn": "Nom Court"},
        {"name": "P_numero", "baseRow": "kpi", "labelColumn": "numero"},
        {"name": "P_absente", "rows": "kpi", "labelColumn": "nom_disparu"},
    ]}


def generer(dry):
    logs = []
    st = gm.generate(M, json.loads(json.dumps(conf)), dry_run=dry, remove_orphans=False,
                     log=lambda x="": logs.append(str(x)), project_dir=D)
    return st, "\n".join(logs)


print("1. le DAX")
check("colonnes_table : les colonnes du modèle et leur type",
      gm.colonnes_table(T, "td_indicateurs").get("nom court") == "string"
      and gm.colonnes_table(T, "TD_Indicateurs").get("numero") == "int64"
      and gm.colonnes_table(T, "Absente") == {})
st, log = generer(False)
dax = {t: (T / (t + ".tmdl")).read_text(encoding="utf-8")
       for t in ("P_commun", "P_court", "P_numero", "P_absente")}
k0 = ICP[0]
cherche = "LOOKUPVALUE('TD_Indicateurs'[%s], 'TD_Indicateurs'[mesure], \"" + k0 + '")'
check("sans choix : le libellé commun, le même DAX qu'avant",
      "    (" + cherche % "libelle_indicateur" + ", NAMEOF(" in dax["P_commun"]
      and "COALESCE" not in dax["P_commun"])
check("la colonne choisie (à la casse du modèle), repli sur la mesure",
      "(COALESCE(" + cherche % "nom court" + f', "{k0}"), NAMEOF(' in dax["P_court"])
check("une colonne de nombres devient du texte",
      "(COALESCE(" + cherche % "numero" + f', "{k0}") & "", NAMEOF(' in dax["P_numero"])
check("… et seule la rangée de base affiche l'ICP", '("PY", NAMEOF(' in dax["P_numero"])

print("2. l'aperçu")
ap = {t["name"]: t["rangees"] for t in st["parametres"]}
vu = {r["indicateur"]: r["affichage"] for r in ap["P_court"]}
check("l'aperçu montre le nom court, ou la mesure quand il manque",
      vu[k0] == "Som" and vu[ICP[-1]] == 'Pds "kg"' and vu[ICP[1]] == ICP[1])
check("chaque table lit SA colonne",
      {r["affichage"] for r in ap["P_numero"] if r["indicateur"] == k0 and r["libelle"]} == {"1"})
check("pas de doublon signalé à tort", "ne les distinguera pas" not in log)
wb = load_workbook(D / "TD_Indicateurs.xlsx")
wb.active.cell(3, n + 1, "som")
wb.save(D / "TD_Indicateurs.xlsx")
wb.close()
check("deux ICP sous un même libellé : signalé",
      any("P_court" in x and "ne les distinguera pas" in x for x in generer(True)[0]["fp_statuses"]))

print("3. une colonne absente du modèle")
check("repli sur le libellé commun, sans référence cassée",
      "nom_disparu" not in dax["P_absente"] and cherche % "libelle_indicateur" in dax["P_absente"])
check("le journal le dit", "nom_disparu" in log and "P_absente" in log)
conf["fieldParameter"]["kpiLabelLookup"]["labelColumn"] = "disparu_aussi"
conf["fieldParameter"]["tables"] = [{"name": "P_absente", "rows": "kpi"}]
log = generer(False)[1]
check("le libellé commun absent lui aussi : le nom de la mesure",
      f'("{k0}", NAMEOF(' in (T / "P_absente.tmdl").read_text(encoding="utf-8")
      and "disparu_aussi" in log)

print("4. la propagation")
avant, inverse = pc.read_fp_maps(M, "P_court")
check("une table à libellés se lit comme une autre",
      (k0, "Réel", "Réel") in avant and len(inverse) == len(ap["P_court"]))

print("5. l'ICP choisi")
dax, _ = gm.dax_icp_choisi(["'TD'[nom court]"], [("A", "A CF", None)], {"A": ["Alpha", "Al"]})
check("le nom, le libellé et le nom court mènent à la mesure",
      all(f'"{x}", [A CF]' in dax for x in ("A", "Alpha", "Al")))

print("6. l'éditeur")
from qtpy.QtWidgets import QApplication             # noqa: E402

app = QApplication.instance() or QApplication([])
import tabs.tab_config as tc                        # noqa: E402
from core.project import Project                    # noqa: E402

conf["fieldParameter"]["kpiLabelLookup"]["labelColumn"] = "libelle_indicateur"
conf["fieldParameter"]["tables"] = [
    {"name": "P_commun", "rows": "kpi"},
    {"name": "P_court", "rows": "kpi", "labelColumn": "nom court"},
    {"name": "P_absente", "rows": "kpi", "labelColumn": "nom_disparu"},
    {"name": "P_calcul", "labelColumn": "numero"}]
(D / "measures_config.json").write_text(json.dumps(conf, ensure_ascii=False), encoding="utf-8")
ct = tc.ConfigTab()
ct.set_project(Project(D / (P + ".pbip")))
ct.inner.setCurrentIndex(tc.IDX_PARAM)
ed = ct.g_fp_tables
c = ed.cmb_libelle
choix = [c.itemData(i) for i in range(c.count())]
textes = [c.itemText(i) for i in range(c.count())]
check("le menu montre les colonnes du modèle, toutes et rien d'autre",
      {"mesure", "libelle_indicateur", "nom court", "numero"} <= set(textes)
      and all(" " not in t or t == "nom court" for t in textes))
check("… la clé donne le nom de la mesure, la commune suit les réglages communs",
      choix[textes.index("mesure")] is None
      and choix[textes.index("libelle_indicateur")] == ""
      and choix[textes.index("nom court")] == "nom court")
check("sans choix : la colonne commune", c.currentData() == ""
      and c.currentText() == "libelle_indicateur")
ed.liste.setCurrentRow(1)
check("le choix écrit revient", c.currentData() == "nom court" and c.isEnabled())
ed.liste.setCurrentRow(2)
check("une colonne absente reste choisie, et le dit",
      c.currentData() == "nom_disparu" and "absente" in c.currentText())
ed.liste.setCurrentRow(3)
check("choisissable même quand aucune rangée n'affiche l'ICP",
      c.isEnabled() and c.currentData() == "numero")
check("rien n'a été marqué modifié en se promenant", not ct._dirty)
ed.liste.setCurrentRow(0)
c.setCurrentIndex(c.findData("numero"))
check("choisir une colonne marque le config", ct._dirty and ct._save() is True)
ecrit = json.loads((D / "measures_config.json").read_text(encoding="utf-8"))["fieldParameter"]
check("… et n'écrit qu'elle ; les autres tables ne bougent pas",
      ecrit["tables"] == [{"name": "P_commun", "rows": "kpi", "labelColumn": "numero"}]
      + conf["fieldParameter"]["tables"][1:])
noms = [ed.pages.tabText(i) for i in range(ed.pages.count())]
check("une page par sujet, les réglages communs toujours visibles",
      noms == ["Table choisie", "ICP par table", "Réglages communs", "Libellés des calculs"])
ed.pages.setCurrentIndex(1)
ct._rafraichir_parametres()
ct.apercu_fp._on_case(0, 1)
check("cliquer une case ouvre la table", ed.pages.currentIndex() == 0
      and ed.ed_nom.text() == "P_court")

ct.deleteLater()
TMP.cleanup()
print("\n" + ("TOUT OK" if _ok else "*** DES ECHECS ***"))
sys.exit(0 if _ok else 1)
