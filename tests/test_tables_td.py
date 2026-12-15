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
        return re.findall(r'\("([^"]*)", \d+[,)]', self.texte(nom))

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

    def libelles(self, nom):
        return re.findall(r', \d+, "([^"]*)"\)', self.texte(nom))

    def test_libelles(self):
        self.config["fieldParameter"]["tdLabels"] = {"calculs": {"Alpha": 'Le "bon" calcul'}}
        self.config["branches"]["YTD"]["label"] = "Cumul annuel"
        self.generer()
        self.assertEqual(self.valeurs("TD_Calculs_Branches"), ["Réel", "YTD"])
        self.assertEqual(self.libelles("TD_Calculs_Branches"), ["Réel", "Cumul annuel"])
        self.assertIn('("Alpha", 2, "Le ""bon"" calcul")', self.texte("TD_Calculs"))
        t = self.texte("TD_Calculs_Branches")
        self.assertIn("column 'Libellé'", t)
        self.assertIn("sourceColumn: [Value3]\n\t\tsortByColumn: Ordre\n", t)
        # les mesures et les paramètres ne changent pas de nom
        self.assertIn('"YTD")', self.texte("P1"))
        self.assertIn("[Total YTD]", self.texte("P1"))
        self.assertNotIn("Cumul", self.texte("P1") + self.texte("Ventes")
                         + self.texte("TD_Calculs"))
        # changer un libellé seul met la table à jour
        self.config["branches"]["YTD"]["label"] = "Depuis janvier"
        self.generer()
        self.assertEqual(self.libelles("TD_Calculs_Branches"), ["Réel", "Depuis janvier"])

    def test_table_d_avant_les_libelles(self):
        self.generer()
        f = self.tables / "TD_Calculs.tmdl"
        t = self.texte("TD_Calculs")
        a, z = t.index("\tcolumn 'Libellé'"), t.index("\tcolumn Ordre")
        vieux = re.sub(r', "[^"]*"\)', ")", t[:a] + t[z:])
        self.assertNotIn("Value3", vieux)
        f.write_text(vieux, encoding="utf-8")
        self.config["fieldParameter"]["tdLabels"] = {"calculs": {"Alpha": "A"}}
        self.generer()
        self.assertEqual(self.libelles("TD_Calculs"), ["Réel", "Zeta", "A"])
        t = self.texte("TD_Calculs")
        self.assertEqual(t.count("column 'Libellé'"), 1)
        self.assertLess(t.index("column 'Libellé'"), t.index("\tpartition"))
        self.assertEqual(len(self.relations()), 4)
        self.generer()
        self.assertEqual(self.texte("TD_Calculs"), t)
        # une colonne Libellé faite à la main : gardée, et c'est dit
        f.write_text(vieux.replace("\tpartition", "\tcolumn 'Libellé' = 1\n\n\tpartition"),
                     encoding="utf-8")
        avant = self.texte("TD_Calculs")
        self.assertTrue(any("faite à la main" in s for s in self.generer()))
        self.assertEqual(self.texte("TD_Calculs"), avant)

    def test_libelle_en_double(self):
        self.config["fieldParameter"]["tdLabels"] = {
            "calculs": {"Alpha": "Pareil", "Zeta": "pareil"}}
        etats = self.generer()
        self.assertEqual(self.libelles("TD_Calculs"), ["Réel", "Zeta", "Alpha"])
        self.assertTrue(any("sert deux fois" in s for s in etats))
        # le libellé d'une valeur ne peut pas être une AUTRE valeur
        self.assertEqual(gm.libelles_td(["A", "B", "C"], {"A": "b", "C": "x"})[0],
                         ["A", "B", "x"])
        # ni après un premier retour en arrière
        self.assertEqual(gm.libelles_td(["A", "B", "C"], {"A": "z", "B": "Z", "C": "a"})[0],
                         ["A", "B", "C"])
        # échanger deux noms reste possible
        self.assertEqual(gm.libelles_td(["A", "B"], {"A": "B", "B": "A"})[0], ["B", "A"])

    def test_editeur_des_libelles(self):
        from qtpy.QtCore import Qt
        from qtpy.QtWidgets import QApplication
        self.app = QApplication.instance() or QApplication([])
        import tabs.tab_config as tc
        from core.project import Project
        (self.modele.parent / "R.Report").mkdir()
        (self.modele.parent / "R.pbip").write_text("{}", encoding="utf-8")
        self.config["fieldParameter"]["tdLabels"] = {"calculs": {"Zeta": "Z"}}
        (self.modele.parent / "measures_config.json").write_text(
            json.dumps(self.config), encoding="utf-8")
        ct = tc.ConfigTab()
        self.addCleanup(ct.deleteLater)
        ct.set_project(Project(self.modele.parent / "R.pbip"))
        ct._load_fp()
        ct._rafraichir_parametres()
        tb = ct.g_fp_libelles.table
        lignes = [[tb.item(i, k).text() for k in range(3)] for i in range(tb.rowCount())]
        self.assertEqual(lignes, [["Calcul", "Réel", ""], ["Calcul", "Zeta", "Z"],
                                  ["Calcul", "Alpha", ""]])
        self.assertFalse(tb.item(0, 1).flags() & Qt.ItemIsEditable)
        ct._set_dirty(False)
        tb.item(2, 2).setText("  Le premier ")
        self.assertTrue(ct._dirty)
        tb.item(1, 2).setText("")
        ct._fp_vers(ct._config)
        self.assertEqual(ct._config["fieldParameter"]["tdLabels"],
                         {"calculs": {"Alpha": "Le premier"}})
        # l'aperçu qui se recalcule ne ferme pas une saisie
        it = tb.item(0, 2)
        ct._rafraichir_parametres()
        self.assertIs(tb.item(0, 2), it)
        tb.item(2, 2).setText("")
        ct._fp_vers(ct._config)
        self.assertNotIn("tdLabels", ct._config["fieldParameter"])

    def test_nom_dans_le_segment_de_la_branche(self):
        from qtpy.QtWidgets import QApplication
        self.app = QApplication.instance() or QApplication([])
        import tabs.tab_config as tc
        self.config["variations"]["MTD"] = {"namePattern": "{base} MTD",
                                            "dax": "CALCULATE({baseRef})"}
        self.config["branches"] = {"YTD": {"label": "Cumulatif"}, "MTD": {}}
        ct = tc.ConfigTab()
        self.addCleanup(ct.deleteLater)
        ct._config = json.loads(json.dumps(self.config))
        ct._load_global()
        self.assertEqual(ct.g_branch_pick.currentText(), "YTD")
        self.assertEqual(ct.g_branch_label.text(), "Cumulatif")
        ct.g_branch_pick.setCurrentIndex(ct.g_branch_pick.findText("MTD"))
        self.assertEqual(ct.g_branch_label.text(), "")
        self.assertEqual(ct.g_branch_label.placeholderText(), "vide = MTD")
        ct._set_dirty(False)
        ct.g_branch_label.setText("Mois en cours ")
        self.assertTrue(ct._dirty)
        ct.g_branch_pick.setCurrentIndex(ct.g_branch_pick.findText("YTD"))
        ct.g_branch_label.setText("")
        ct._commit_global()
        self.assertEqual(ct._config["branches"]["MTD"].get("label"), "Mois en cours")
        self.assertNotIn("label", ct._config["branches"]["YTD"])
        # la génération le lit là
        self.config = ct._config
        self.generer()
        self.assertEqual(self.libelles("TD_Calculs_Branches"), ["Réel", "YTD", "Mois en cours"])

    def test_nom_dans_le_segment_du_hors_branche(self):
        from qtpy.QtWidgets import QApplication
        self.app = QApplication.instance() or QApplication([])
        import tabs.tab_config as tc
        ct = tc.ConfigTab()
        self.addCleanup(ct.deleteLater)
        ct._config = json.loads(json.dumps(self.config))
        ct._load_global()
        self.assertEqual(ct.g_nobranch_label.placeholderText(), "vide = Réel")
        ct._set_dirty(False)
        ct.g_nobranch_label.setText(" Période ")
        self.assertTrue(ct._dirty)
        ct._commit_global()
        self.assertEqual(ct._config["noBranch"], {"label": "Période"})
        self.config = json.loads(json.dumps(ct._config))
        self.generer()
        self.assertEqual(self.valeurs("TD_Calculs_Branches"), ["Réel", "YTD"])
        self.assertEqual(self.libelles("TD_Calculs_Branches"), ["Période", "YTD"])
        # seulement la branche : le calcul « Réel » de TD_Calculs reste « Réel »
        self.assertEqual(self.libelles("TD_Calculs")[0], "Réel")
        self.assertIn('"Réel", "Réel")', self.texte("P1"))
        ct._load_global()
        self.assertEqual(ct.g_nobranch_label.text(), "Période")
        ct.g_nobranch_label.setText("")
        ct._commit_global()
        self.assertNotIn("noBranch", ct._config)

    def test_hors_branche_sans_tables_parametre(self):
        # le réglage seul n'active pas les tables paramètre d'un config sans elles
        from qtpy.QtWidgets import QApplication
        self.app = QApplication.instance() or QApplication([])
        import tabs.tab_config as tc
        del self.config["fieldParameter"]
        ct = tc.ConfigTab()
        self.addCleanup(ct.deleteLater)
        ct._config = json.loads(json.dumps(self.config))
        ct._load_global()
        self.assertEqual(ct.g_nobranch_label.placeholderText(), "vide = Base")
        ct.g_nobranch_label.setText("Période")
        ct._commit_global()
        self.assertNotIn("fieldParameter", ct._config)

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
