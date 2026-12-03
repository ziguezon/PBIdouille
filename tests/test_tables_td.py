"""TD_Calculs et TD_Calculs_Branches : créées, reliées et tenues à jour par la
génération, sans jamais toucher à ce qui a été fait à la main."""
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
racine = Path(__file__).resolve().parents[1] / "bidouille"
sys.path[:0] = [str(racine), str(racine / "moteurs")]

import generate_measures as gm

VENTES = ("table Ventes\n\n\tmeasure Total = 12\n\t\tdisplayFolder: Base\n"
          "\n\tmeasure Marge = 5\n\t\tdisplayFolder: Base\n")


class TablesTD(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.modele = Path(tmp.name) / "R.SemanticModel"
        self.tables = self.modele / "definition/tables"
        self.tables.mkdir(parents=True)
        (self.modele / "definition/model.tmdl").write_text(
            "model Model\n\nref table Ventes\n", encoding="utf-8")
        (self.tables / "Ventes.tmdl").write_text(VENTES, encoding="utf-8")
        self.config = {
            "settings": {"sourceTable": "Ventes", "sourceFolder": "Base"},
            "variations": {
                "Zeta": {"namePattern": "{base} Zeta", "dax": "{baseRef} * 2",
                         "inFieldParameter": True},
                "Alpha": {"namePattern": "{base} Alpha", "dax": "{baseRef} * 3",
                          "inFieldParameter": True},
                "YTD": {"namePattern": "{base} YTD", "dax": "CALCULATE({baseRef})",
                        "inFieldParameter": True}},
            "branches": {"YTD": {}},
            "fieldParameter": {"tables": [{"name": "P1"}, {"name": "P2"}],
                               "baseLabel": "Réel", "noBranchLabel": "Réel"}}

    def generer(self, dry=False):
        return gm.generate(self.modele, json.loads(json.dumps(self.config)), dry_run=dry,
                           remove_orphans=True, log=lambda *_: None)["fp_statuses"]

    def texte(self, nom):
        return (self.tables / (nom + ".tmdl")).read_text(encoding="utf-8")

    def valeurs(self, nom):
        return re.findall(r'\("([^"]*)", \d+\)', self.texte(nom))

    def relations(self):
        f = self.modele / "definition/relationships.tmdl"
        t = f.read_text(encoding="utf-8") if f.exists() else ""
        return sorted(re.findall(r"fromColumn: (\S+)\n\ttoColumn: (\S+)", t))

    def test_creees_et_reliees(self):
        self.generer()
        # l'ordre du config, pas l'alphabet
        self.assertEqual(self.valeurs("TD_Calculs"), ["Réel", "Zeta", "Alpha"])
        self.assertEqual(self.valeurs("TD_Calculs_Branches"), ["Réel", "YTD"])
        self.assertEqual(self.relations(), [
            ("P1.Branche", "TD_Calculs_Branches.Branche"), ("P1.Calcul", "TD_Calculs.Calcul"),
            ("P2.Branche", "TD_Calculs_Branches.Branche"), ("P2.Calcul", "TD_Calculs.Calcul")])
        modele = (self.modele / "definition/model.tmdl").read_text(encoding="utf-8")
        for n in ("TD_Calculs", "TD_Calculs_Branches"):
            self.assertEqual(modele.count("ref table " + n + "\n"), 1)
        self.assertIn("sortByColumn: Ordre", self.texte("TD_Calculs"))
        # chaque valeur des tables paramètre a sa rangée
        for p in ("P1", "P2"):
            for calc, br in re.findall(r'"([^"]*)", "([^"]*)"\)', self.texte(p)):
                self.assertIn(calc, self.valeurs("TD_Calculs"))
                self.assertIn(br, self.valeurs("TD_Calculs_Branches"))

    def test_relancer_ne_change_rien(self):
        self.generer()
        avant = {f: f.read_bytes() for f in (self.modele / "definition").rglob("*.tmdl")}
        self.generer()
        self.assertEqual(avant, {f: f.read_bytes()
                                 for f in (self.modele / "definition").rglob("*.tmdl")})

    def test_apercu_n_ecrit_rien(self):
        self.assertTrue(any("TD_Calculs : CRÉÉE" in s for s in self.generer(dry=True)))
        self.assertFalse((self.tables / "TD_Calculs.tmdl").exists())

    def test_mise_a_jour(self):
        self.generer()
        tag = re.search(r"lineageTag: (\S+)", self.texte("TD_Calculs")).group(1)
        self.config["variations"]["Neuf"] = {"namePattern": "{base} Neuf", "dax": "1",
                                             "inFieldParameter": True}
        del self.config["variations"]["Zeta"]
        self.generer()
        self.assertEqual(self.valeurs("TD_Calculs"), ["Réel", "Alpha", "Neuf"])
        self.assertIn(tag, self.texte("TD_Calculs"))
        self.assertEqual(len(self.relations()), 4)

    def test_une_seule_branche(self):
        self.config["branches"] = {}
        self.generer()
        self.assertTrue((self.tables / "TD_Calculs.tmdl").exists())
        self.assertFalse((self.tables / "TD_Calculs_Branches.tmdl").exists())

    def test_branche_exclue_de_toutes_les_tables(self):
        for s in self.config["fieldParameter"]["tables"]:
            s["excludeBranches"] = ["YTD"]
        self.generer()
        self.assertFalse((self.tables / "TD_Calculs_Branches.tmdl").exists())

    def test_relation_a_la_main_gardee(self):
        rel = self.modele / "definition/relationships.tmdl"
        rel.write_text("relationship a\n\tfromColumn: P1.Calcul\n\ttoColumn: Moi.Nom\n\n"
                       "relationship b\n\tfromColumn: P2.Calcul\n\ttoColumn: Moi.Nom\n\n",
                       encoding="utf-8")
        self.generer()
        self.assertFalse((self.tables / "TD_Calculs.tmdl").exists())
        self.assertIn(("P1.Calcul", "Moi.Nom"), self.relations())
        self.assertIn(("P1.Branche", "TD_Calculs_Branches.Branche"), self.relations())

    def test_table_a_la_main_jamais_touchee(self):
        main = "table TD_Calculs\n\n\tcolumn Calcul\n\t\tsourceColumn: Calcul\n"
        (self.tables / "TD_Calculs.tmdl").write_text(main, encoding="utf-8")
        etats = self.generer()
        self.assertEqual(self.texte("TD_Calculs"), main)
        self.assertTrue(any("faite à la main" in s for s in etats))
        self.assertFalse([r for r in self.relations() if r[0].endswith(".Calcul")])

    def test_renommee_dans_desktop(self):
        self.generer()
        rel = self.modele / "definition/relationships.tmdl"
        rel.write_text(rel.read_text(encoding="utf-8").replace(
            "TD_Calculs.Calcul", "Choix.Nom"), encoding="utf-8")
        (self.tables / "Choix.tmdl").write_text(
            self.texte("TD_Calculs").replace("table TD_Calculs", "table Choix")
            .replace("column Calcul\n", "column Nom\n"), encoding="utf-8")
        (self.tables / "TD_Calculs.tmdl").unlink()
        self.config["fieldParameter"]["tables"].append({"name": "P3"})
        del self.config["variations"]["Zeta"]
        self.generer()
        self.assertFalse((self.tables / "TD_Calculs.tmdl").exists())
        self.assertEqual(self.valeurs("Choix"), ["Réel", "Alpha"])
        self.assertIn(("P3.Calcul", "Choix.Nom"), self.relations())

    def test_decoche(self):
        self.config["fieldParameter"]["calcTables"] = False
        self.generer()
        self.assertFalse((self.tables / "TD_Calculs.tmdl").exists())
        self.assertEqual(self.relations(), [])

    def test_sans_doublon_pour_power_bi(self):
        self.assertEqual(gm.valeurs_distinctes(["PY", "py ", "Réel", ""]), ["PY", "Réel"])

    def test_case_des_reglages(self):
        from qtpy.QtWidgets import QApplication
        self.app = QApplication.instance() or QApplication([])
        import tabs.tab_config as tc
        ct = tc.ConfigTab()
        self.addCleanup(ct.deleteLater)
        ct._config = json.loads(json.dumps(self.config))
        ct._load_fp()
        self.assertTrue(ct.g_fp_td.isChecked())
        ct.g_fp_td.setChecked(False)
        ct._fp_vers(ct._config)
        self.assertIs(ct._config["fieldParameter"]["calcTables"], False)
        ct._load_fp()
        self.assertFalse(ct.g_fp_td.isChecked())
        ct.g_fp_td.setChecked(True)
        ct._fp_vers(ct._config)
        self.assertNotIn("calcTables", ct._config["fieldParameter"])


if __name__ == "__main__":
    unittest.main()
