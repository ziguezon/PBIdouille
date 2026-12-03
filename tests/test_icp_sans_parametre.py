"""Un rapport sans paramètre de champ a quand même ses ICP : l'onglet Rapport
les lit dans les mesures de base, et la propagation travaille avec."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
racine = Path(__file__).resolve().parents[1] / "bidouille"
sys.path[:0] = [str(racine), str(racine / "moteurs")]

from core import model_reader
from core.project import Project
import generate_measures as gm
import propagate_cf as pc

VENTES = ("table Ventes\n\n\tmeasure Total = 12\n\t\tdisplayFolder: Base\n"
          "\n\tmeasure Marge = 5\n\t\tdisplayFolder: Base\n"
          "\n\tmeasure 'Total cible' = 1\n\t\tdisplayFolder: Cibles\n")


def entree(mesure, couleur):
    return {"properties": {"fontColor": {"solid": {"color": {"expr": {
                "Literal": {"Value": couleur}}}}}},
            "selector": {"metadata": mesure}}


class SansParametre(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)
        self.tables = self.d / "R.SemanticModel/definition/tables"
        self.tables.mkdir(parents=True)
        self.rapport = self.d / "R.Report"
        self.rapport.mkdir()
        (self.rapport / "definition.pbir").write_text(json.dumps(
            {"datasetReference": {"byPath": {"path": "../R.SemanticModel"}}}), encoding="utf-8")
        (self.tables.parent / "model.tmdl").write_text(
            "model Model\n\nref table Ventes\n", encoding="utf-8")
        (self.tables / "Ventes.tmdl").write_text(VENTES, encoding="utf-8")
        (self.d / "R.pbip").write_text("{}", encoding="utf-8")
        self.config = {
            "settings": {"sourceTable": "Ventes", "sourceFolder": "Base"},
            "variations": {"YTD": {"namePattern": "{base} YTD", "dax": "CALCULATE({baseRef})"}},
            "branches": {"YTD": {}},
            "kpiMeasureFolders": [{"folder": "Cibles"}],
            "fieldParameter": {"enabled": False}}
        self.ecrire()

    def ecrire(self):
        (self.d / "measures_config.json").write_text(json.dumps(self.config), encoding="utf-8")

    def generer(self):
        gm.generate(self.tables.parents[1], json.loads(json.dumps(self.config)),
                    dry_run=False, log=lambda *_: None)

    def kpis(self):
        return model_reader.kpis(Project(self.d / "R.pbip"))

    def test_apres_generation(self):
        self.generer()
        self.assertIn("Total YTD", (self.tables / "Ventes.tmdl").read_text(encoding="utf-8"))
        self.assertEqual(self.kpis(), ["Marge", "Total"])

    def test_tables_activees_mais_pas_encore_generees(self):
        self.config["fieldParameter"] = {"tables": [{"name": "PasEncoreLa"}]}
        self.ecrire()
        self.assertEqual(self.kpis(), ["Marge", "Total"])

    def test_sans_dossier_les_cibles_ne_sont_pas_des_icp(self):
        del self.config["settings"]["sourceFolder"]
        self.ecrire()
        self.assertEqual(self.kpis(), ["Marge", "Total"])

    def test_le_parametre_garde_le_dernier_mot(self):
        self.config["fieldParameter"] = {"tables": [{"name": "P"}]}
        self.ecrire()
        (self.tables / "P.tmdl").write_text(
            'table P\n\tsource = { ("Total", NAMEOF([Total]), 0, "Total", "Réel", "") }\n',
            encoding="utf-8")
        self.assertEqual(self.kpis(), ["Total"])
        ctx = pc.contexte_modele(self.rapport, "P", (), ["Marge", "Total"])
        self.assertEqual(ctx["kpis_connus"], ["Total"])

    def test_config_absent_ou_autre_rapport(self):
        (self.d / "measures_config.json").unlink()
        with self.assertRaisesRegex(RuntimeError, "AUCUN config"):
            self.kpis()
        self.config["settings"]["sourceTable"] = "Ailleurs"
        self.ecrire()
        with self.assertRaisesRegex(RuntimeError, "ni mesure de base dans la table « Ailleurs »"):
            self.kpis()

    def visuel(self):
        self.generer()
        v = self.rapport / "definition/pages/p/visuals/v/visual.json"
        v.parent.mkdir(parents=True)
        v.write_text(json.dumps({"name": "v", "visual": {"visualType": "tableEx", "objects": {
            "values": [entree("Ventes.Total", "'#111111'")]}}}), encoding="utf-8")
        return v

    def poses(self, v):
        return {e["selector"]["metadata"]
                for e in json.loads(v.read_text(encoding="utf-8"))["visual"]["objects"]["values"]}

    def test_vers_les_branches(self):
        v = self.visuel()
        n = pc.propagate_branches(self.rapport, branches=["YTD"], entity="Ventes",
                                  kpis=self.kpis(), log=lambda *_: None)
        self.assertEqual(n, 1)
        self.assertEqual(self.poses(v), {"Ventes.Total", "Ventes.Total YTD"})

    def test_grille_des_sources(self):
        v = self.visuel()
        (self.d / "propagation.json").write_text(json.dumps(
            {"version": 2, "base": "Total"}), encoding="utf-8")
        with self.assertRaises(SystemExit):           # sans les ICP : refus
            pc.propagate_regles(self.rapport, branches=["YTD"], entity="Ventes",
                                variations=[], log=lambda *_: None)
        pc.propagate_regles(self.rapport, branches=["YTD"], entity="Ventes", variations=[],
                            kpis=self.kpis(), log=lambda *_: None)
        self.assertEqual(self.poses(v), {"Ventes.Total", "Ventes.Total YTD",
                                         "Ventes.Marge", "Ventes.Marge YTD"})


    def test_onglet_rapport(self):
        from qtpy.QtWidgets import QApplication
        self.app = QApplication.instance() or QApplication([])
        from unittest import mock
        from tabs.tab_report import ReportTab
        self.generer()
        lignes = []
        onglet = mock.Mock(project=Project(self.d / "R.pbip"))
        onglet.journal.info = lignes.append
        self.assertEqual(ReportTab._lire_kpis(onglet), ["Marge", "Total"])
        self.assertEqual(lignes, [])


if __name__ == "__main__":
    unittest.main()
