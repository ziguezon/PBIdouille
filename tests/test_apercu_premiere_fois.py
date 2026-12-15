"""L'aperçu des noms avant la toute première génération : aucune table
paramètre de champ n'existe, les vraies mesures de base sont quand même là."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
racine = Path(__file__).resolve().parents[1] / "bidouille"
sys.path[:0] = [str(racine), str(racine / "moteurs")]

from qtpy.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
from core.project import Project
import generate_measures as gm
import tabs.tab_config as tc

VENTES = ("table Ventes\n\n\tmeasure Total = 12\n\t\tformatString: #,0\n\t\tdisplayFolder: Base\n"
          "\n\tmeasure Marge = 0.5\n\t\tformatString: 0.0 %\n\t\tdisplayFolder: Base\n"
          "\n\tmeasure Autre = 1\n\t\tdisplayFolder: Ailleurs\n")


class Apercu(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.projet = Path(tmp.name)
        self.ventes = self.projet / "R.SemanticModel/definition/tables/Ventes.tmdl"
        self.ventes.parent.mkdir(parents=True)
        (self.projet / "R.Report").mkdir()
        (self.ventes.parent.parent / "model.tmdl").write_text(
            "model Model\n\nref table Ventes\n", encoding="utf-8")
        self.ventes.write_text(VENTES, encoding="utf-8")
        (self.projet / "R.pbip").write_text("{}", encoding="utf-8")
        self.config = {
            "settings": {"sourceTable": "Ventes", "sourceFolder": "Base"},
            "variations": {"double": {"namePattern": "{base} double", "dax": "{baseRef} * 2",
                                      "inFieldParameter": True},
                           "YTD": {"namePattern": "{base} YTD", "dax": "CALCULATE({baseRef})"}},
            "branches": {"YTD": {}},
            "fieldParameter": {"tables": ["PasEncoreLa"]}}
        self.onglet = tc.ConfigTab()
        self.addCleanup(self.onglet.deleteLater)
        self.ouvrir()

    def ouvrir(self):
        (self.projet / "measures_config.json").write_text(json.dumps(self.config), encoding="utf-8")
        self.onglet.set_project(Project(self.projet / "R.pbip"))
        self.onglet._populate_list(select="double")

    def noms(self):
        a = self.onglet.arbre_apercu
        return [a.topLevelItem(i).data(0, tc.Qt.UserRole) for i in range(a.topLevelItemCount())
                if a.topLevelItem(i).data(0, tc.Qt.UserRole)]

    def test_vraies_mesures(self):
        self.assertFalse((self.ventes.parent / "PasEncoreLa.tmdl").exists())
        self.assertEqual(self.noms(), ["Marge double", "Total double",
                                       "Marge YTD double", "Total YTD double"])
        # exactement ce que la génération produira, et le DAX se déplie
        plan = gm.generate(self.projet / "R.SemanticModel", json.loads(json.dumps(self.config)),
                           dry_run=True, log=lambda *_: None)
        self.assertLessEqual(set(self.noms()), set(plan["created"]))
        self.onglet._details_apercu()
        a = self.onglet.arbre_apercu

        def textes(it):
            yield it.text(0)
            for i in range(it.childCount()):
                yield from textes(it.child(i))
        self.assertIn("[Marge] * 2", "\n".join(textes(a.topLevelItem(0))))

    def test_pareil_apres_la_generation(self):
        avant = self.noms()
        gm.generate(self.projet / "R.SemanticModel", json.loads(json.dumps(self.config)),
                    dry_run=False, log=lambda *_: None)
        self.ouvrir()
        self.assertEqual(self.noms(), avant)

    def test_filtre_de_type(self):
        self.config["variations"]["double"]["appliesToFormats"] = [
            gm.format_kind("0.0 %")]
        self.ouvrir()
        self.assertEqual(self.noms(), ["Marge double", "Marge YTD double"])

    def test_mesure_ajoutee_dans_desktop(self):
        self.ventes.write_text(VENTES.replace("measure Autre = 1\n\t\tdisplayFolder: Ailleurs",
                                              "measure Autre = 1\n\t\tdisplayFolder: Base"),
                               encoding="utf-8")
        self.onglet._refresh_lint_preview()
        self.assertIn("Autre double", self.noms())

    def test_aucune_mesure_de_base(self):
        self.config["settings"]["sourceFolder"] = "Vide"
        self.ouvrir()
        self.assertEqual(self.noms(), [])
        texte = self.onglet.texte_apercu()
        self.assertIn("dossier « Vide »", texte)
        self.assertNotIn("Portée vide", texte)


if __name__ == "__main__":
    unittest.main()
