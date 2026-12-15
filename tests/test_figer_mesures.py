# -*- coding: utf-8 -*-
"""Figer les mesures d'un visuel, puis revenir au paramètre de champ.

    py tests\\test_figer_mesures.py

Un petit rapport est fabriqué de toutes pièces dans un dossier jetable :

  1. figer : les mesures restent, le paramètre et ses filtres partent ;
  2. revenir : le visuel est identique à celui d'avant ;
  3. ce qui a été fait à la main entre les deux est gardé ;
  4. ce qui est refusé (rien n'est écrit) et ce qui est signalé ;
  5. l'onglet Rapport : pages et visuels cochés, rien sans case cochée ;
  6. la carte (figer.json, dans le .Report) : les cases gardées d'une fois à
     l'autre, propres à chaque copie du rapport.
"""

from __future__ import annotations

import copy
import json
import os
import shutil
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
# l'ancien fichier partagé, à côté du .pbip : il dirait l'inverse de l'état
PARTAGE = REP.parent / "figer.json"
PARTAGE.write_text(json.dumps({"version": 1, "visuels": {}, "pages": {
    "p2": {"nom": "", "figer": True}}}), encoding="utf-8")
t._remplir_figer()
a = t.arbre_figer
figes = sorted(x["cle"] for x in fm.inventaire(REP) if x["etat"] != fm.PARAMETRE)
check("sans carte : ce qui est déjà figé est coché, le reste non",
      figes and sorted(t._coches_figer()) == figes and not fm.carte_path(REP).exists())
check("l'ancien figer.json partagé n'est pas lu, et le journal le dit une fois",
      t.journal.texte().count("n'est plus lu") == 1)
t._remplir_figer()
check("… une seule fois", t.journal.texte().count("n'est plus lu") == 1)
PARTAGE.unlink()
fm.ecrire_carte(REP, {"version": 1, "pages": {}, "visuels": {}})
t._remplir_figer()
check("une ligne par page, un visuel par ligne, avec son état",
      [a.topLevelItem(i).text(0) for i in range(a.topLevelItemCount())]
      == ["Page p1", "Page p2"]
      and {a.topLevelItem(0).child(k).text(1) for k in range(2)}
      == {"figé, décoché", "paramètre"})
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

print("6. la carte")
CARTE = fm.carte_path(REP)


def cases():
    """Les cases telles qu'un NOUVEL onglet les relit du disque."""
    n = tr.ReportTab()
    n.project = Proj()
    n._remplir_figer()
    return sorted(n._coches_figer())


def fils(i):
    h = a.topLevelItem(i)
    return {h.child(k).data(0, Qt.UserRole): h.child(k) for k in range(h.childCount())}


app.processEvents()
check("une page cochée est gardée telle quelle, avec son nom",
      json.loads(CARTE.read_text(encoding="utf-8"))
      == {"version": 1, "pages": {"p1": {"nom": "Page p1", "figer": True}}, "visuels": {}})
check("… et revient dans un autre onglet", cases() == ["p1/carte", "p1/ligne"])
check("l'état dit ce qui reste à faire", fils(0)["p1/ligne"].text(1) == "paramètre, à figer"
      and fils(0)["p1/carte"].text(1) == "figé")
neuf = VISUELS[("p1", "ligne")]
(REP / "definition/pages/p1/visuals/neuf").mkdir()
ecrire("p1", "neuf", neuf)
check("un visuel ajouté sur la page cochée l'est aussi", "p1/neuf" in cases())
fils(0)["p1/carte"].setCheckState(0, Qt.Unchecked)
app.processEvents()
d = json.loads(CARTE.read_text(encoding="utf-8"))
check("toute la page SAUF un visuel", d["pages"]["p1"]["figer"] is True
      and list(d["visuels"]) == ["p1/carte"] and d["visuels"]["p1/carte"]["figer"] is False
      and cases() == ["p1/ligne", "p1/neuf"])
d["visuels"]["p1/ailleurs"] = {"nom": "autre version", "figer": True}
fm.ecrire_carte(REP, d)
t._remplir_figer()
a.topLevelItem(0).setCheckState(0, Qt.Unchecked)
app.processEvents()
d = json.loads(CARTE.read_text(encoding="utf-8"))
check("décocher la page l'enlève, sans toucher aux visuels d'une autre version",
      d["pages"] == {} and list(d["visuels"]) == ["p1/ailleurs"] and cases() == [])
fils(0)["p1/ligne"].setCheckState(0, Qt.Checked)
app.processEvents()
check("un seul visuel coché : lui seul, pas les suivants",
      cases() == ["p1/ligne"]
      and not json.loads(CARTE.read_text(encoding="utf-8"))["pages"])
avant = CARTE.stat().st_mtime_ns
t._sauver_carte()
check("rien de changé : rien d'écrit", CARTE.stat().st_mtime_ns == avant)
partis.clear()
a.clearSelection()
a.topLevelItem(0).setSelected(True)
t._run_figer(fm.defiger, t._choisis_figer())
check("le clic droit vise les lignes choisies, la carte ne bouge pas",
      set(partis[0][0][1]["portee"]) == {"p1/carte", "p1/ligne", "p1/neuf"}
      and cases() == ["p1/ligne"])
fils(0)["p1/neuf"].setCheckState(0, Qt.Checked)     # pas encore enregistré
t._remplir_figer()
check("recharger aussitôt ne perd pas une case", cases() == ["p1/ligne", "p1/neuf"])
fm.ecrire_carte(REP, {"version": 1, "pages": {}, "visuels": {
    k: {"nom": "", "figer": True} for k in ("p1/carte", "p1/ligne", "p1/neuf")}})
t._remplir_figer()
fils(1)["p2/matrice"].setCheckState(0, Qt.Checked)
app.processEvents()
d = json.loads(CARTE.read_text(encoding="utf-8"))
check("cocher sur une page ne change pas la règle des autres",
      list(d["pages"]) == ["p2"] and len(d["visuels"]) == 3)
for abime in ("{ pas du json", "[]", '{"pages": {"p1": true}}'):
    CARTE.write_text(abime, encoding="utf-8")
    t._remplir_figer()
    fils(0)["p1/carte"].setCheckState(0, Qt.Checked)
    app.processEvents()
    check(f"fichier abîmé ({abime}) : jamais écrasé, et le journal le dit",
          CARTE.read_text(encoding="utf-8") == abime and "ne se lit pas" in t.journal.texte())
check("… les cases à l'écran restent", "p1/ligne" in t._coches_figer())

print("7. deux copies dans le même dossier")
CARTE.unlink()
COPIE = REP.parent / "Copie.Report"
shutil.copytree(REP, COPIE)
fm.ecrire_carte(REP, {"version": 1, "visuels": {}, "pages": {"p1": {"nom": "", "figer": True}}})
check("cocher dans l'une ne coche rien dans l'autre",
      fm.lire_carte(REP)["pages"] and not fm.lire_carte(COPIE)["pages"]
      and not fm.carte_path(COPIE).exists())
shutil.rmtree(COPIE)
shutil.copytree(REP, COPIE)
check("copier le dossier .Report emporte ses cases",
      fm.lire_carte(COPIE) == fm.lire_carte(REP))

TMP.cleanup()
print("\n" + ("TOUT OK" if _ok else "*** DES ECHECS ***"))
sys.exit(0 if _ok else 1)
