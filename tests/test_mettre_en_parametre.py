# -*- coding: utf-8 -*-
"""Mettre en paramètre : un visuel monté sur des mesures (YTD, par exemple)
reçoit le paramètre de champ qui les porte, pour qu'un segment de branche le
fasse basculer.

    py tests\\test_mettre_en_parametre.py

Un petit rapport est fabriqué de toutes pièces dans un dossier jetable :

  1. une carte YTD : le paramètre à sa place, filtré sur Indicateur et
     Calcul, jamais sur la Branche ; ses champs et son formatage restent ;
  2. plusieurs mesures : l'ordre du paramètre, les autres champs gardés ;
  3. refus (rien n'est écrit) : branches mêlées, un filtre qui en montrerait
     trop, plusieurs puits ; rien à faire : figé, déjà en paramètre ;
  4. l'aller-retour avec Figer ;
  5. le rapport : aperçu, sauvegarde, journal, l'inventaire ;
  6. l'onglet Rapport : les lignes surlignées, et le choix de la face maîtresse.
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

reglages_jetables("mettre_en_parametre")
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


def visuel(nom, genre, roles, objets=None, **plus):
    d = {"name": nom, "position": {"x": 0, "y": 0, "width": 10, "height": 10},
         "visual": {"visualType": genre, "query": {"queryState": roles},
                    "objects": objets or {}}}
    d.update(plus)
    return d


FORMAT = {"labels": [{"properties": {"color": {"solid": {"color": "#123456"}}},
                      "selector": {"metadata": "_mesures.Ventes YTD"}}]}
DATE = {"field": col("TD_Date", "Mois"), "queryRef": "TD_Date.Mois"}
VISUELS = {
    ("p1", "carte"): visuel("carte", "cardVisual",
                            {"Data": {"projections": [mesure("Ventes YTD")]}}, FORMAT),
    # l'ordre du visuel n'est pas celui du paramètre
    ("p1", "deux"): visuel("deux", "cardVisual", {"Data": {"projections": [
        mesure("Clients YTD"), mesure("Ventes YTD")]}}),
    # une mesure hors paramètre de chaque côté, un axe de dates
    ("p1", "ligne"): visuel("ligne", "lineChart", {
        "Category": {"projections": [DATE]},
        "Y": {"projections": [mesure("Fixe"), mesure("Ventes YTD"), mesure("Autre")]}},
        filterConfig={"filters": [{"name": "f0", "ordinal": 0, "field": col("TD_Date", "Mois"),
                                   "type": "Categorical"}]}),
    ("p2", "melange"): visuel("melange", "cardVisual", {"Data": {"projections": [
        mesure("Ventes"), mesure("Clients YTD")]}}),
    # Ventes YTD et Clients YTD PY : filtré, le paramètre donnerait aussi
    # Ventes YTD PY et Clients YTD
    ("p2", "croise"): visuel("croise", "cardVisual", {"Data": {"projections": [
        mesure("Ventes YTD"), mesure("Clients YTD PY")]}}),
    ("p2", "deux_puits"): visuel("deux_puits", "comboChart", {
        "Y": {"projections": [mesure("Ventes YTD")]},
        "Y2": {"projections": [mesure("Clients YTD")]}}),
    ("p2", "seule"): visuel("seule", "cardVisual",
                            {"Data": {"projections": [mesure("Fixe")]}}),
}
P_KPI = """table P_KPI

\tcolumn P_KPI
\t\tsourceColumn: [Value1]

\tcolumn 'P_KPI Fields'
\t\tsourceColumn: [Value2]

\t\textendedProperty ParameterMetadata =
\t\t\t\t{ "version": 3, "kind": 2 }

\tcolumn Indicateur
\t\tsourceColumn: [Value4]

\tcolumn Calcul
\t\tsourceColumn: [Value5]

\tcolumn Branche
\t\tsourceColumn: [Value6]

\tpartition P_KPI = calculated
\t\tmode: import
\t\tsource =
\t\t\t\t{
\t\t\t\t    ("Ventes", NAMEOF([Ventes]), 0, "Ventes", "Réel", "Réel"),
\t\t\t\t    ("Ventes", NAMEOF([Ventes YTD]), 1, "Ventes", "Réel", "YTD"),
\t\t\t\t    ("PY", NAMEOF([Ventes PY]), 2, "Ventes", "PY", "Réel"),
\t\t\t\t    ("PY", NAMEOF([Ventes YTD PY]), 3, "Ventes", "PY", "YTD"),
\t\t\t\t    ("Clients", NAMEOF([Clients]), 4, "Clients", "Réel", "Réel"),
\t\t\t\t    ("Clients", NAMEOF([Clients YTD]), 5, "Clients", "Réel", "YTD"),
\t\t\t\t    ("PY", NAMEOF([Clients YTD PY]), 7, "Clients", "PY", "YTD")
\t\t\t\t}
"""
TD = """table TD_Calculs_Branches

\tcolumn Branche
\t\tsourceColumn: [Value1]

\tannotation PBIdouille_Table = branches
"""


def rapport(racine):
    rep, mod = racine / "R.Report", racine / "R.SemanticModel"
    tables = mod / "definition" / "tables"
    tables.mkdir(parents=True)
    (tables / "P_KPI.tmdl").write_text(P_KPI, encoding="utf-8")
    (tables / "TD_Calculs_Branches.tmdl").write_text(TD, encoding="utf-8")
    (tables / "_mesures.tmdl").write_text("table _mesures\n", encoding="utf-8")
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


def noms(d, role):
    return [fm._nom_mesure(p) for p in
            d["visual"]["query"]["queryState"][role]["projections"]]


def filtres_de(d, table="P_KPI") -> dict:
    """{colonne: valeurs} des filtres du visuel sur `table`."""
    out = {}
    for f in (d.get("filterConfig") or {}).get("filters") or ():
        if fm._entite(f.get("field")) == table:
            col_, vals, garde = fm._tri_filtre(f, table)
            out[col_] = (sorted(vals), garde)
    return out


TMP = tempfile.TemporaryDirectory(prefix="pbidouille_param_")
REP, MOD = rapport(Path(TMP.name))
PRM = fm.parametres_du_modele(MOD)

print("1. une carte YTD")
check("la table paramètre est lue, sa colonne de champs aussi",
      [(p["table"], p["champ"], len(p["rangees"])) for p in PRM] == [("P_KPI", "P_KPI", 7)])
d = copy.deepcopy(VISUELS[("p1", "carte")])
b = fm.parametrer_visuel(d, PRM)
fp = d["visual"]["query"]["queryState"]["Data"]["fieldParameters"]
check("le paramètre est posé sur la mesure, à sa place",
      fp == [{"parameterExpr": col("P_KPI", "P_KPI"), "index": 0, "length": 1}]
      and noms(d, "Data") == ["Ventes YTD"])
check("filtré sur Indicateur et Calcul, PAS sur la Branche (le segment la choisit)",
      filtres_de(d) == {"Indicateur": (["Ventes"], True), "Calcul": (["Réel"], True)})
check("le bilan dit la branche montrée et l'autre",
      b["branche"] == "YTD" and b["autres"] == ["Réel"] and b["table"] == "P_KPI")
check("le champ et son formatage restent tels quels",
      d["visual"]["query"]["queryState"]["Data"]["projections"][0]
      == VISUELS[("p1", "carte")]["visual"]["query"]["queryState"]["Data"]["projections"][0]
      and d["visual"]["objects"] == FORMAT)
f0 = d["filterConfig"]["filters"][0]
check("le filtre a la forme de Desktop (nom de 20 caractères, alias, littéral)",
      len(f0["name"]) == 20 and f0["filter"]["From"][0] == {"Name": "p", "Entity": "P_KPI",
                                                            "Type": 0}
      and f0["howCreated"] == "User")

print("2. plusieurs mesures, d'autres champs")
d = copy.deepcopy(VISUELS[("p1", "deux")])
fm.parametrer_visuel(d, PRM)
check("les mesures prennent l'ordre du paramètre",
      noms(d, "Data") == ["Ventes YTD", "Clients YTD"]
      and filtres_de(d)["Indicateur"] == (["Clients", "Ventes"], True))
d = copy.deepcopy(VISUELS[("p1", "ligne")])
b = fm.parametrer_visuel(d, PRM)
q = d["visual"]["query"]["queryState"]
check("les mesures hors paramètre restent autour, le paramètre au milieu",
      noms(d, "Y") == ["Fixe", "Ventes YTD", "Autre"]
      and q["Y"]["fieldParameters"][0]["index"] == 1
      and q["Y"]["fieldParameters"][0]["length"] == 1
      and b["gardees"] == ["Fixe", "Autre"] and "fieldParameters" not in q["Category"])
check("les filtres suivent l'ordinal des autres",
      [f.get("ordinal") for f in d["filterConfig"]["filters"]] == [0, 1, 2])

print("3. refus, et rien à faire")
for v, mot in (("melange", "branches différentes"), ("croise", "montrerait aussi"),
               ("deux_puits", "plusieurs puits")):
    d = copy.deepcopy(VISUELS[("p2", v)])
    try:
        fm.parametrer_visuel(d, PRM)
        raison = ""
    except fm.Refus as e:
        raison = str(e)
    check(f"{v} : refusé ({raison[:60]}…), sans rien changer",
          mot in raison and d == VISUELS[("p2", v)])
check("une mesure qu'aucun paramètre ne porte : rien à faire",
      fm.parametrer_visuel(copy.deepcopy(VISUELS[("p2", "seule")]), PRM) == {})
d = copy.deepcopy(VISUELS[("p1", "carte")])
fm.parametrer_visuel(d, PRM)
check("déjà en paramètre : rien à faire", fm.parametrer_visuel(d, PRM) == {})
fm.figer_visuel(d)
check("figé (« Revenir au paramètre » s'en charge) : rien à faire",
      fm.parametrer_visuel(copy.deepcopy(d), PRM) == {})

print("4. l'aller-retour avec Figer")
d = copy.deepcopy(VISUELS[("p1", "ligne")])
fm.parametrer_visuel(d, PRM)
apres = copy.deepcopy(d)
fm.figer_visuel(d)
check("figer remet les mêmes mesures, sans les filtres ajoutés",
      noms(d, "Y") == ["Fixe", "Ventes YTD", "Autre"] and filtres_de(d) == {})
fm.defiger_visuel(d)
check("revenir redonne le visuel mis en paramètre", d == apres)

print("5. le rapport")
dit: list = []
avant = {v: lire(*v) for v in VISUELS}
r = fm.parametrer(REP, MOD, portee=["p1", "p2"], dry_run=True, log=dit.append)
check(f"aperçu : 3 visuels comptés, rien d'écrit ({r['visuels']})",
      r["visuels"] == 3 and r["refuses"] == 3
      and all(lire(*v) == avant[v] for v in VISUELS))
check("le journal dit le segment à poser, et les refus",
      any("TD_Calculs_Branches[Libellé]" in x for x in dit)
      and sum("Laissé tel quel" in x for x in dit) == 3)
inv = {x["cle"]: x for x in fm.inventaire(REP, PRM)}
check("l'inventaire montre les visuels à mettre en paramètre",
      {k for k, x in inv.items() if x["etat"] == fm.MESURES}
      == {"p1/carte", "p1/deux", "p1/ligne"})
check("… et rien sans tables paramètre (comme avant)", fm.inventaire(REP) == [])
fm.parametrer(REP, MOD, portee=["p1/carte"], log=lambda *_: None)
check("écrit : la carte seule change", "fieldParameters" in lire("p1", "carte")[
    "visual"]["query"]["queryState"]["Data"] and lire("p1", "deux") == avant[("p1", "deux")])
sauv = list((Path(TMP.name) / "_backupsPBIdouille" / "_propagate_backups").glob("*/*.json"))
check("une sauvegarde de la carte avant écriture",
      any(f.name == "p1_carte.json" for f in sauv))
check("relue, la carte est un paramètre",
      {x["cle"]: x["etat"] for x in fm.inventaire(REP, PRM)}["p1/carte"] == fm.PARAMETRE)
fm.ecrire_carte(REP, {"version": 1, "pages": {"p1": {"nom": "Page p1", "figer": True}},
                      "visuels": {}})
dit = []
fm.parametrer(REP, MOD, portee=["p1/deux"], dry_run=True, log=dit.append)
check("une page cochée dans Figer : le journal prévient qu'il la referait",
      any("Le décocher" in x for x in dit))
fm.carte_path(REP).unlink()
try:
    fm.parametrer(REP, None, portee=["p1"], log=lambda *_: None)
    refus = ""
except SystemExit as e:
    refus = str(e)
check("sans modèle : refusé avec un message", "modèle" in refus)

print("6. l'onglet Rapport")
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
etats = {a.topLevelItem(i).child(k).data(0, Qt.UserRole): a.topLevelItem(i).child(k).text(1)
         for i in range(a.topLevelItemCount())
         for k in range(a.topLevelItem(i).childCount())}
check("la liste montre l'état « mesures »",
      etats.get("p1/deux") == "mesures" and etats.get("p1/carte") == "paramètre")
partis: list = []
t._enqueue = partis.append
t._run_parametrer()
check("sans ligne surlignée, rien ne part", partis == [])
a.topLevelItem(0).setSelected(True)
t._run_parametrer()
f, kw, ecrit, titre = partis[0][0]
check("une page surlignée : ses visuels partent, en aperçu",
      f is fm.parametrer and sorted(kw["portee"]) == ["p1/carte", "p1/deux", "p1/ligne"]
      and kw["dry_run"] is True and not ecrit and titre == "Mettre en paramètre")
check("les cases n'ont pas bougé", t._coches_figer() == [])
check("la face maîtresse : le Réel par défaut", t.cmb_maitre.currentData() == ""
      and t.cmb_maitre.currentText() == "Réel")
t.close()

print("\n" + ("TOUT OK" if _ok else "*** DES ECHECS ***"))
sys.exit(0 if _ok else 1)
