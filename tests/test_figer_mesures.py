# -*- coding: utf-8 -*-
"""Figer les mesures d'un visuel, puis revenir au paramètre de champ.

    py tests\\test_figer_mesures.py

Un petit rapport est fabriqué de toutes pièces dans un dossier jetable :

  1. figer : les mesures restent, le paramètre et ses filtres partent ;
  2. revenir : le visuel est identique à celui d'avant ;
  3. ce qui a été fait à la main entre les deux est gardé ;
  4. ce qui est refusé (rien n'est écrit) et ce qui est signalé ;
  5. l'onglet Rapport : pages et visuels cochés, rien sans case cochée.
"""

from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
FIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(FIT / "bidouille"))
sys.path.insert(0, str(FIT / "bidouille" / "moteurs"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _fixture import reglages_jetables                  # noqa: E402

reglages_jetables("figer")
import figer_mesures as fm                              # noqa: E402

_ok = True


def check(label, cond):
    global _ok
    _ok = _ok and bool(cond)
    print(("  ok   " if cond else "  ECHEC ") + label)


def col(table, nom):
    return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": nom}}


def mesure(nom):
    return {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": "_mesures"}},
                                  "Property": nom}},
            "queryRef": "_mesures." + nom, "nativeQueryRef": nom, "displayName": nom}


def filtre(nom, table, colonne, *valeurs):
    return {"name": nom, "field": col(table, colonne), "type": "Categorical",
            "filter": {"Version": 2, "From": [{"Name": "p", "Entity": table, "Type": 0}],
                       "Where": [{"Condition": {"In": {
                           "Expressions": [{"Column": {"Expression": {"SourceRef": {
                               "Source": "p"}}, "Property": colonne}}],
                           "Values": [[{"Literal": {"Value": f"'{v}'"}}]
                                      for v in valeurs]}}}]}}


def param(table, index, length):
    return {"parameterExpr": col(table, table), "index": index, "length": length}


def visuel(nom, genre, roles, filtres=(), objets=None):
    d = {"name": nom, "position": {"x": 0, "y": 0, "width": 10, "height": 10},
         "visual": {"visualType": genre, "query": {"queryState": roles},
                    "objects": objets or {}}}
    if filtres:
        d["filterConfig"] = {"filters": list(filtres)}
    return d


DATE = {"field": col("TD_Date", "Mois"), "queryRef": "TD_Date.Mois"}
VISUELS = {
    ("p1", "carte"): visuel("carte", "cardVisual", {"Data": {
        "projections": [mesure("Ventes"), mesure("Clients")],
        "fieldParameters": [param("P_KPI", 0, 2)]}},
        [filtre("f0", "TD_Date", "Mois", "Mars"), filtre("f1", "P_KPI", "Calcul", "Réel")],
        {"label": [{"selector": {"metadata": "_mesures.Ventes"}}]}),
    # une mesure posée à la main avant, une après, un axe piloté par un
    # paramètre de COLONNES
    ("p1", "ligne"): visuel("ligne", "lineChart", {
        "Category": {"projections": [DATE], "fieldParameters": [param("P_Date", 0, 1)]},
        "Y": {"projections": [mesure("Fixe"), mesure("Ventes"), mesure("Ventes PY"),
                              mesure("Autre")],
              "fieldParameters": [param("P_KPI", 1, 2)]}}),
    ("p2", "matrice"): visuel("matrice", "pivotTable", {
        "Rows": {"projections": [{"field": col("P_KPI", "Calcul"), "queryRef": "P_KPI.Calcul"}]},
        "Values": {"projections": [mesure("Ventes")],
                   "fieldParameters": [param("P_KPI", 0, 1)]}}),
    ("p2", "vide"): visuel("vide", "cardVisual", {"Data": {
        "projections": [], "fieldParameters": [param("P_KPI", 0, 0)]}}),
    ("p2", "simple"): visuel("simple", "cardVisual",
                             {"Data": {"projections": [mesure("Couleur")]}}),
}
P_KPI = """table P_KPI

\tcolumn P_KPI
\t\tsourceColumn: [Value1]

\tcolumn Indicateur
\t\tsourceColumn: [Value4]

\tcolumn Calcul
\t\tsourceColumn: [Value5]

\tpartition P_KPI = calculated
\t\tmode: import
\t\tsource =
\t\t\t\t{
\t\t\t\t    (LOOKUPVALUE(TD[l], TD[m], "Ventes"), NAMEOF([Ventes]), 0, "Ventes", "Réel", "Base"),
\t\t\t\t    ("Clients", NAMEOF([Clients]), 1, "Clients", "Réel", "Base"),
\t\t\t\t    ("PY", NAMEOF([Ventes PY]), 2, "Ventes", "PY", "Base")
\t\t\t\t}
"""
MESURES = """table _mesures

\tmeasure Ventes = 1

\tmeasure Clients = 2

\tmeasure Choix = SELECTEDVALUE('P_KPI'[Indicateur])

\tmeasure Couleur = IF([Choix] = "Ventes", "red")
"""


def rapport(racine):
    rep, mod = racine / "R.Report", racine / "R.SemanticModel"
    tables = mod / "definition" / "tables"
    tables.mkdir(parents=True)
    (tables / "P_KPI.tmdl").write_text(P_KPI, encoding="utf-8")
    (tables / "_mesures.tmdl").write_text(MESURES, encoding="utf-8")
    pages = rep / "definition" / "pages"
    pages.mkdir(parents=True)
    (pages / "pages.json").write_text(json.dumps({"pageOrder": ["p1", "p2"]}))
    for (p, v), d in VISUELS.items():
        vj = pages / p / "visuals" / v / "visual.json"
        vj.parent.mkdir(parents=True)
        vj.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        (pages / p / "page.json").write_text(json.dumps(
            {"name": p, "displayName": "Page " + p}), encoding="utf-8")
    return rep, mod


def lire(p, v):
    return json.loads((REP / "definition" / "pages" / p / "visuals" / v / "visual.json")
                      .read_text(encoding="utf-8"))


def ecrire(p, v, d):
    (REP / "definition" / "pages" / p / "visuals" / v / "visual.json").write_text(
        json.dumps(d), encoding="utf-8")


def noms(d, role):
    return [fm._nom_mesure(p) for p in
            d["visual"]["query"]["queryState"][role]["projections"]]


TMP = tempfile.TemporaryDirectory(prefix="pbidouille_figer_")
REP, MOD = rapport(Path(TMP.name))

print("1. figer")
inv = {x["cle"]: x for x in fm.inventaire(REP)}
check("l'inventaire ne garde que les paramètres de mesures",
      set(inv) == {"p1/carte", "p1/ligne", "p2/matrice"})
dit: list = []
r = fm.figer(REP, MOD, portee=["p1"], dry_run=True, log=dit.append)
check("un aperçu n'écrit rien", r["visuels"] == 2
      and all(lire(*k) == d for k, d in VISUELS.items()))
check("… mais nomme les mesures et le filtre retiré",
      "  + Clients" in dit and "  - filtre Calcul = Réel" in dit)
fm.figer(REP, MOD, portee=["p1/carte"], log=lambda *a: None)
check("un visuel coché : lui seul change",
      all(lire(*k) == d for k, d in VISUELS.items() if k != ("p1", "carte")))
d = lire("p1", "carte")
role = d["visual"]["query"]["queryState"]["Data"]
check("les mesures restent, le paramètre part",
      noms(d, "Data") == ["Ventes", "Clients"] and "fieldParameters" not in role)
check("le filtre du paramètre part, les autres restent",
      [f["name"] for f in d["filterConfig"]["filters"]] == ["f0"])
check("le formatage n'est pas touché",
      d["visual"]["objects"] == VISUELS[("p1", "carte")]["visual"]["objects"])
fm.figer(REP, MOD, portee=["p1"], log=lambda *a: None)
d = lire("p1", "ligne")["visual"]["query"]["queryState"]
check("le paramètre de colonnes (l'axe) est gardé",
      d["Category"] == VISUELS[("p1", "ligne")]["visual"]["query"]["queryState"]["Category"])
check("l'état se lit dans l'inventaire",
      {x["cle"]: x["etat"] for x in fm.inventaire(REP)}["p1/ligne"] == fm.FIGE)
check("figer deux fois ne fait rien de plus",
      fm.figer(REP, MOD, portee=["p1"], log=lambda *a: None)["visuels"] == 0)

print("2. revenir")
fm.defiger(REP, MOD, portee=["p1"], log=lambda *a: None)
check("les visuels sont identiques à ceux d'avant",
      all(lire(*k) == v for k, v in VISUELS.items()))

print("3. ce qui est fait à la main entre les deux est gardé")
fm.figer(REP, MOD, portee=["p1/ligne"], log=lambda *a: None)
d = lire("p1", "ligne")
y = d["visual"]["query"]["queryState"]["Y"]["projections"]
y[1]["displayName"] = "Mon nom"
del y[2]                                  # « Ventes PY » retirée
y.insert(0, mesure("Neuve"))              # une mesure ajoutée en tête
d["visual"]["objects"] = {"legend": [{"properties": {}}]}
ecrire("p1", "ligne", d)
dit = []
fm.defiger(REP, MOD, portee=["p1/ligne"], log=dit.append)
d = lire("p1", "ligne")
y = d["visual"]["query"]["queryState"]["Y"]
check("la mesure ajoutée reste, la mesure retirée revient à sa place",
      noms(d, "Y") == ["Neuve", "Fixe", "Ventes", "Ventes PY", "Autre"])
check("le paramètre couvre exactement ses mesures",
      (y["fieldParameters"][0]["index"], y["fieldParameters"][0]["length"]) == (2, 2))
check("le nom changé et le formatage ajouté restent",
      y["projections"][2]["displayName"] == "Mon nom" and "legend" in d["visual"]["objects"])
check("le journal dit ce qui revient", any("Ventes PY" in x and "⚠" in x for x in dit))
ecrire("p1", "ligne", VISUELS[("p1", "ligne")])

print("   deux paramètres dans un même puits")
deux = visuel("d", "cardVisual", {"Data": {
    "projections": [mesure("A"), mesure("B"), mesure("C")],
    "fieldParameters": [param("P_KPI", 0, 2), param("P_2", 2, 1)]}})
essai = copy.deepcopy(deux)
fm.figer_visuel(essai)
fm.defiger_visuel(essai)
check("les deux reviennent à leur place", essai == deux)

print("4. refus et signalements")
dit = []
r = fm.figer(REP, MOD, portee=["p2"], log=dit.append)
check("une matrice qui a le paramètre en lignes est refusée",
      any("matrice" in x or "puits Rows" in x for x in dit))
check("un paramètre sans mesure enregistrée est refusé",
      any("aucune mesure" in x for x in dit))
check("… rien n'est écrit", r == {"visuels": 0, "refuses": 2, "dry_run": False}
      and all(lire(*k) == v for k, v in VISUELS.items()))
d = copy.deepcopy(VISUELS[("p1", "carte")])
d["visual"]["objects"]["label"].append({"properties": {"color": {"solid": {"color": {
    "expr": mesure("Couleur")["field"]}}}}})
ecrire("p1", "carte", d)
dit = []
fm.figer(REP, MOD, portee=["p1/carte"], dry_run=True, log=dit.append)
check("une mesure qui lit le choix du paramètre, même par une autre, est signalée",
      any("lisent le choix" in x and "Couleur" in x for x in dit))
check("liste conforme aux filtres : pas d'avertissement",
      not any("segment" in x for x in dit))
d["visual"]["query"]["queryState"]["Data"]["projections"].pop()
d["visual"]["query"]["queryState"]["Data"]["fieldParameters"][0]["length"] = 1
ecrire("p1", "carte", d)
dit = []
fm.figer(REP, MOD, portee=["p1/carte"], dry_run=True, log=dit.append)
check("liste réduite par un segment : signalé, avec les nombres",
      any("1 mesure(s) affichée(s)" in x and "2 selon les filtres" in x for x in dit))
ecrire("p1", "carte", VISUELS[("p1", "carte")])
fm.figer(REP, MOD, portee=["p1/carte"], log=lambda *a: None)
(MOD / "definition" / "tables" / "P_KPI.tmdl").unlink()
fige = lire("p1", "carte")
dit = []
fm.defiger(REP, MOD, portee=["p1/carte"], log=dit.append)
check("paramètre disparu du modèle : le visuel reste figé",
      lire("p1", "carte") == fige and any("n'existe plus" in x for x in dit))

print("5. l'onglet Rapport")
from qtpy.QtCore import Qt                              # noqa: E402
from qtpy.QtWidgets import QApplication                 # noqa: E402
app = QApplication.instance() or QApplication([])
import tabs.tab_report as tr                            # noqa: E402

t = tr.ReportTab()


class Proj:
    valid, report_dir, model_dir = True, REP, MOD


t.project = Proj()
t._remplir_figer()
a = t.arbre_figer
check("une ligne par page, un visuel par ligne, avec son état",
      [a.topLevelItem(i).text(0) for i in range(a.topLevelItemCount())]
      == ["Page p1", "Page p2"]
      and {a.topLevelItem(0).child(k).text(1) for k in range(2)} == {"figé", "paramètre"})
partis: list = []
t._enqueue = partis.append
t._run_figer(fm.figer)
check("sans case cochée, rien ne part (surtout pas tout le rapport)", partis == [])
a.topLevelItem(0).setCheckState(0, Qt.Checked)
check("cocher une page coche ses visuels",
      sorted(t._coches_figer()) == ["p1/carte", "p1/ligne"])
t._run_figer(fm.figer)
check("… et ce sont eux qui partent, en aperçu par défaut",
      sorted(partis[0][0][1]["portee"]) == ["p1/carte", "p1/ligne"]
      and partis[0][0][1]["dry_run"] is True)
t._remplir_figer()
check("rafraîchir garde les cases", sorted(t._coches_figer()) == ["p1/carte", "p1/ligne"])

TMP.cleanup()
print("\n" + ("TOUT OK" if _ok else "*** DES ECHECS ***"))
sys.exit(0 if _ok else 1)
