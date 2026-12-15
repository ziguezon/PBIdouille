# -*- coding: utf-8 -*-
"""ChopChop : l'index des références [..] ne change rien au verdict.

    py tests\\test_chopchop_index.py

L'analyse cherchait chaque nom dans chaque bloc DAX (mesures × blocs, puis
colonnes × mesures). Elle lit maintenant une fois les références entre
crochets de chaque bloc et ne teste que les blocs qui citent le nom. Ce test
compare le résultat à une recherche brute, sur un modèle fabriqué avec les cas
qui pourraient différer : des noms qui contiennent « [ » ou « ] », un crochet
dans une chaîne, une colonne citée sans sa table, une référence imbriquée.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

FIT = Path(__file__).resolve().parent.parent
PBI = FIT.parent / "PowerBI_tests"   # copie figée, cf. tests/_fixture.py
if os.environ.get("PBIDOUILLE_PROJETS_TESTS", "").strip():
    PBI = Path(os.environ["PBIDOUILLE_PROJETS_TESTS"].strip())
for p in (FIT / "bidouille" / "moteurs", Path(__file__).resolve().parent):
    sys.path.insert(0, str(p))
from _fixture import exiger_projet, PROJET_DEMO as P   # noqa: E402

exiger_projet(PBI, P)

import unused_measures as um                        # noqa: E402

_ok = True


def check(label, cond):
    global _ok
    _ok = _ok and bool(cond)
    print(("  ok   " if cond else "  ECHEC ") + label)


print("1. les jetons")
check("un jeton par paire de crochets, sans chevauchement",
      um.jetons_crochets("[a] + 'T'[b c] + [[d]") == {"a", "b c", "d"})
check("un nom à crochet garde l'ancienne recherche",
      not um.sans_crochet("a]b") and not um.sans_crochet("x[y") and um.sans_crochet("a b"))

print("2. un modèle fabriqué")
TMP = tempfile.TemporaryDirectory(prefix="pbid_chop_index_")
D = Path(TMP.name)
for s in (".Report", ".SemanticModel"):
    shutil.copytree(PBI / (P + s), D / (P + s))
shutil.copy2(PBI / (P + ".pbip"), D / (P + ".pbip"))
T = D / (P + ".SemanticModel") / "definition" / "tables"
(T / "essai.tmdl").write_text(
    "table essai\n\tlineageTag: e\n\n"
    "\tcolumn 'col a'\n\t\tdataType: double\n\t\tsourceColumn: col a\n\n"
    "\tcolumn 'a]b'\n\t\tdataType: double\n\t\tsourceColumn: a]b\n\n"
    "\tcolumn 'jamais'\n\t\tdataType: double\n\t\tsourceColumn: jamais\n\n"
    "\tmeasure 'drôle]nom' = SUM('essai'[a]]b])\n\n"
    "\tmeasure 'autre[nom' = 1\n\n"
    "\tmeasure 'appelle' = [drôle]]nom] + [autre[nom] + [col a]\n\n"
    "\tmeasure 'chaîne' = \"[appelle]\"\n\n"
    "\tmeasure 'seule' = 2\n\n"
    "\tpartition essai = m\n\t\tmode: import\n\t\tsource = let Source = 1 in Source\n",
    encoding="utf-8")
mt = D / (P + ".SemanticModel") / "definition" / "model.tmdl"
mt.write_text(mt.read_text(encoding="utf-8") + "\nref table essai\n", encoding="utf-8")
um.set_project(D / (P + ".pbip"))
r = um.analyze()
measures, other_blocks, colinfo = um.parse_model()
names = set(measures)
pat = {n: um.bracket_ref(n).lower() for n in names}
brut = {a: sorted(b for b in names if b != a and pat[b] in measures[a]["block"]) for a in names}
brut_ref = {n: sorted(a for a in names if n in brut[a]) for n in names}
check("les références entre mesures : celles de la recherche brute",
      r["referencers"] == brut_ref)
check("… un nom avec « ] » ou « [ » est bien trouvé",
      "appelle" in r["referencers"]["drôle]nom"] and "appelle" in r["referencers"]["autre[nom"])
check("… un crochet dans une chaîne compte, comme avant (prudent)",
      "chaîne" in r["referencers"]["appelle"])
cols = r["column_referencers"]
check("une colonne à crochet est trouvée", cols.get("'essai'[a]b]") == ["drôle]nom"])
check("une colonne citée sans sa table, dans une mesure de sa table",
      cols.get("'essai'[col a]") == ["appelle"])
check("une colonne que rien ne cite n'a aucune référence",
      "'essai'[jamais]" not in cols and "'essai'[jamais]" in r["unused_columns"])
check("une mesure que rien ne cite reste inutilisée", "seule" in r["unused"])

TMP.cleanup()
print("\n" + ("TOUT OK" if _ok else "*** DES ECHECS ***"))
sys.exit(0 if _ok else 1)
