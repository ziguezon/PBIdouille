# -*- coding: utf-8 -*-
"""La FACE MAÎTRESSE : propager depuis une branche (YTD) vers le Réel.

    py tests\\test_face_maitresse.py

Un rapport monté sur les mesures YTD, puis mis en paramètre de champ, porte
son formatage sur ses mesures YTD. Avec « YTD » pour face maîtresse, c'est lui
qui descend sur le Réel. Sur une COPIE du projet de démonstration (le vrai
n'est jamais touché) :

  1. vers les branches seulement : le YTD de chaque ICP arrive sur son Réel,
     une variation (PY) comprise, et écrase un Réel différent ;
  2. relancer ne change rien ; changer le YTD met le Réel à jour ;
  3. par défaut (Réel), rien ne change : un YTD seul reste seul ;
  4. avec la grille des sources : le YTD du gabarit va sur le Réel et le YTD
     des autres ICP ;
  5. l'onglet Rapport : la liste des faces, et ce qui part au moteur.
"""

from __future__ import annotations

import json
import os
import shutil
import stat
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
FIT = Path(__file__).resolve().parent.parent
PBI = FIT.parent / "PowerBI_tests"   # copie figée, cf. tests/_fixture.py
if os.environ.get("PBIDOUILLE_PROJETS_TESTS", "").strip():
    PBI = Path(os.environ["PBIDOUILLE_PROJETS_TESTS"].strip())
sys.path.insert(0, str(FIT))
sys.path.insert(0, str(FIT / "bidouille"))
sys.path.insert(0, str(FIT / "bidouille" / "moteurs"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _fixture import exiger_projet, PROJET_DEMO, reglages_jetables   # noqa: E402

exiger_projet(PBI, PROJET_DEMO, "measures_config.json")
reglages_jetables("test_face_maitresse")

import propagate_cf as pc                         # noqa: E402

PROJ = PROJET_DEMO
ENT = "_mesures"
FP = "P_Indicateurs_parCalcul"
MARQUEUR = "maitresseTest"
_ok = True


def check(label, cond):
    global _ok
    _ok = _ok and bool(cond)
    print(("  ok   " if cond else "  ECHEC ") + label)


def rmtree(p):
    if p.exists():
        shutil.rmtree(p, onerror=lambda f, path, e: (os.chmod(path, stat.S_IWRITE), f(path)))


COPIE = Path(tempfile.gettempdir()) / "pbid_face_maitresse"
M0 = PBI / (PROJ + ".SemanticModel")
KPIS = pc.kpis_from_parameter(M0, FP)
X, Y = KPIS[0], KPIS[-1]
R0 = PBI / (PROJ + ".Report")
A = next(vj.relative_to(R0) for vj in sorted(R0.glob("definition/pages/*/visuals/*/visual.json"))
         if "visualGroup" not in json.loads(vj.read_text(encoding="utf-8")))


def marque(valeur, mesure):
    return {"properties": {MARQUEUR: {"expr": {"Literal": {"Value": valeur}}}},
            "selector": {"metadata": f"{ENT}.{mesure}",
                         "data": [{"dataViewWildcard": {"matchingOption": 0}}]}}


def poser(vj, *entrees):
    data = json.loads(vj.read_text(encoding="utf-8"))
    objets = data.setdefault("visual", {}).setdefault("objects", {})
    objets.setdefault("dataPoint", []).extend(entrees)
    vj.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                  encoding="utf-8")


def preparer(*entrees):
    rmtree(COPIE)
    COPIE.mkdir(parents=True)
    for s in (".Report", ".SemanticModel"):
        shutil.copytree(PBI / (PROJ + s), COPIE / (PROJ + s),
                        ignore=shutil.ignore_patterns(".pbi", "cache.abf"))
    for f in (PROJ + ".pbip", "measures_config.json"):
        shutil.copy2(PBI / f, COPIE / f)
    R = COPIE / (PROJ + ".Report")
    poser(R / A, *entrees)
    return R


def marques(vj) -> dict:
    out = {}
    objets = (json.loads(vj.read_text(encoding="utf-8")).get("visual") or {}).get("objects") or {}
    for liste in objets.values():
        for e in liste if isinstance(liste, list) else []:
            props = e.get("properties") if isinstance(e, dict) else None
            if isinstance(props, dict) and MARQUEUR in props:
                out[(pc.entry_metadata(e) or "")[len(ENT) + 1:]] = \
                    props[MARQUEUR]["expr"]["Literal"]["Value"]
    return out


def branches(R, journal=None, **kw):
    kw.setdefault("branches", ["YTD"])
    return pc.propagate_branches(R, field_parameter=FP,
                                 log=(journal.append if journal is not None
                                      else (lambda *_: None)), **kw)


YTD = (marque("'1D'", f"{X} YTD"), marque("'3D'", f"{X} YTD PY"))

# ---------------------------------------------------------------------------
print("1. vers les branches seulement, depuis YTD")
R = preparer(*YTD, marque("'9D'", X))
journal: list = []
n = branches(R, journal, maitre="YTD")
check(f"des entrées écrites ({n})", n > 0)
check(f"{X} : son YTD et son YTD PY descendent sur le Réel, qui perd son ancienne valeur",
      marques(R / A) == {f"{X} YTD": "'1D'", f"{X} YTD PY": "'3D'",
                         X: "'1D'", f"{X} PY": "'3D'"})
check("le journal dit d'où ça part",
      any("la branche YTD de chaque ICP" in l for l in journal))
R = preparer(*YTD)
n = branches(R, maitre="YTD", branches=[])
check("sans branche cochée, la face maîtresse suffit",
      n > 0 and marques(R / A).get(X) == "'1D'")

# ---------------------------------------------------------------------------
print("2. idempotent, et le Réel suit son YTD")
vj = R / A
octets = vj.read_bytes()
check("relancer : rien ne change", branches(R, maitre="YTD") == 0 and vj.read_bytes() == octets)
vj.write_text(vj.read_text(encoding="utf-8").replace("'1D'", "'5D'"), encoding="utf-8")
txt = vj.read_text(encoding="utf-8")
data = json.loads(txt)
for e in data["visual"]["objects"]["dataPoint"]:
    if pc.entry_metadata(e) == f"{ENT}.{X}":
        e["properties"][MARQUEUR]["expr"]["Literal"]["Value"] = "'1D'"
vj.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
branches(R, maitre="YTD")
check("le YTD change : le Réel suit",
      marques(vj).get(X) == "'5D'" and marques(vj).get(f"{X} YTD") == "'5D'")

# ---------------------------------------------------------------------------
print("3. par défaut, le Réel reste maître")
R = preparer(*YTD)
branches(R)
check("un YTD seul reste seul (comme avant)",
      marques(R / A) == {f"{X} YTD": "'1D'", f"{X} YTD PY": "'3D'"})

print("   un visuel qui montre les deux faces")
R = preparer(marque("'9D'", X), marque("'1D'", f"{X} YTD"))
data = json.loads((R / A).read_text(encoding="utf-8"))
data["visual"]["query"] = {"queryState": {"Y": {"projections": [
    {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": ENT}}, "Property": m}},
     "queryRef": f"{ENT}.{m}"} for m in (X, f"{X} YTD")]}}}
(R / A).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
journal = []
branches(R, journal, maitre="YTD")
check("le Réel y reste maître, comme sans face maîtresse : la ligne YTD le suit",
      marques(R / A) == {X: "'9D'", f"{X} YTD": "'9D'"})
check("le journal le dit", any("montrent le Réel et la branche YTD" in l for l in journal))

# ---------------------------------------------------------------------------
print("4. avec la grille des sources")
R = preparer(*YTD)
pc.ecrire_regles(pc.groupes_path(R), {"base": X})
journal = []
pc.propagate_regles(R, branches=["YTD"], field_parameter=FP, maitre="YTD",
                    log=journal.append)
m = marques(R / A)
check(f"{Y} reçoit le YTD du gabarit sur son Réel et son YTD",
      m.get(Y) == "'1D'" and m.get(f"{Y} YTD") == "'1D'")
check(f"{X} : son Réel suit son YTD", m.get(X) == "'1D'" and m.get(f"{X} PY") == "'3D'")
check("le journal dit la face maîtresse", any("Face maîtresse : YTD" in l for l in journal))

# ---------------------------------------------------------------------------
print("5. l'onglet Rapport")
from qtpy.QtWidgets import QApplication              # noqa: E402
from qtpy.QtCore import Qt                           # noqa: E402
qapp = QApplication.instance() or QApplication([])
from core.project import Project                     # noqa: E402
from tabs.tab_report import ReportTab                # noqa: E402

R = preparer()
t = ReportTab()
t.set_project(Project(COPIE / (PROJ + ".pbip")))
qapp.processEvents()
faces = [t.cmb_maitre.itemData(i) for i in range(t.cmb_maitre.count())]
check(f"le Réel, puis les branches du config ({faces})",
      faces[0] == "" and "YTD" in faces and t.cmb_maitre.currentData() == "")
t.cmb_maitre.setCurrentIndex(t.cmb_maitre.findData("YTD"))
_f, kw, _e, _t = t._branches_step()
check("« Vers les branches seulement » part avec la face maîtresse", kw["maitre"] == "YTD")
pc.ecrire_regles(pc.groupes_path(R), {"base": X})
_f, kw, _e, _t = t._propagate_step()
check("« Propager » aussi", kw["maitre"] == "YTD")
t.refresh_model()
check("après une génération, le choix reste", t.cmb_maitre.currentData() == "YTD")
for i in range(t.lst_branches.count()):
    t.lst_branches.item(i).setCheckState(Qt.Unchecked)
lances = []
t._enqueue = lambda steps: lances.append(steps)
t._run_branches()
check("aucune branche cochée mais une face maîtresse : ça part", len(lances) == 1)
t.cmb_maitre.setCurrentIndex(0)
t._run_branches()
check("… et sans elle, rien ne part", len(lances) == 1)
t.set_project(Project(COPIE / (PROJ + ".pbip")))
check("un autre projet repart du Réel", t.cmb_maitre.currentData() == "")
t.close()
rmtree(COPIE)

print()
print("TOUT OK" if _ok else "*** DES ECHECS ***")
sys.exit(0 if _ok else 1)
