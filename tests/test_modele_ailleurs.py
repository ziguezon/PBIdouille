"""Un modèle partagé, rangé dans un autre dossier que le .pbip : l'Excel des
indicateurs se lit à côté du .pbip, et les sauvegardes du modèle se voient."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
racine = Path(__file__).resolve().parents[1] / "bidouille"
sys.path[:0] = [str(racine), str(racine / "moteurs")]

from openpyxl import Workbook

import backup_restore as br
import demarrage
import generate_measures as gm


def classeur(chemin, unite):
    wb = Workbook()
    wb.active.append(["mesure", "unite"])
    wb.active.append(["Total", unite])
    wb.save(chemin)
    wb.close()


class ModeleAilleurs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.commun = Path(tmp.name) / "Commun"
        self.projet = Path(tmp.name) / "Rapport"
        self.rapport = self.projet / "R.Report"
        self.rapport.mkdir(parents=True)
        self.modele = self.creer_modele("Partage")
        (self.projet / "R.pbip").write_text(json.dumps(
            {"artifacts": [{"report": {"path": "R.Report"}}]}), encoding="utf-8")
        (self.rapport / "definition.pbir").write_text(json.dumps({"datasetReference": {
            "byPath": {"path": "../../Commun/Partage.SemanticModel"}}}), encoding="utf-8")
        self.config = {
            "settings": {"sourceTable": "Ventes", "sourceFolder": "Base"},
            "hardcodedAttributes": {"tokens": {"unite": "unite"}},
            "variations": {"u": {"namePattern": "{base} u", "dax": "\"<<unite>>\""}}}
        # les deux existent : c'est celui du rapport qui compte
        classeur(self.projet / "TD_Indicateurs.xlsx", "du rapport")
        classeur(self.commun / "TD_Indicateurs.xlsx", "du modele")

    def creer_modele(self, nom):
        modele = self.commun / (nom + ".SemanticModel")
        tables = modele / "definition/tables"
        tables.mkdir(parents=True)
        (tables.parent / "model.tmdl").write_text("model Model\n\nref table Ventes\n", encoding="utf-8")
        (tables / "Ventes.tmdl").write_text(
            "table Ventes\n\n\tmeasure Total = 12\n\t\tdisplayFolder: Base\n", encoding="utf-8")
        return modele

    def generer(self, modele=None):
        return gm.generate(modele or self.modele, self.config, dry_run=False,
                           log=lambda *_: None, project_dir=self.projet)

    def test_excel_a_cote_du_pbip(self):
        self.generer()
        texte = (self.modele / "definition/tables/Ventes.tmdl").read_text(encoding="utf-8")
        self.assertIn("du rapport", texte)
        self.assertNotIn("du modele", texte)
        jetons = gm.apercu_jetons(self.modele, self.config, "u", project_dir=self.projet)
        self.assertIn("unite", jetons["colonnes"])
        self.assertIn("du rapport", json.dumps(jetons, ensure_ascii=False))
        self.assertEqual(demarrage.td_pour_config(self.config, self.modele, self.projet)[0],
                         self.projet / "TD_Indicateurs.xlsx")

    def test_les_fenetres_donnent_le_dossier_du_pbip(self):
        """L'arbre des mesures de l'app passe bien par le dossier du .pbip."""
        from qtpy.QtWidgets import QApplication
        _app = QApplication.instance() or QApplication([])
        from core.project import Project
        import tabs.tab_config as tc
        (self.projet / "measures_config.json").write_text(json.dumps(self.config), encoding="utf-8")
        onglet = tc.ConfigTab()
        onglet.set_project(Project(self.projet / "R.pbip"))
        vus = []
        vrai = gm.generate
        gm.generate = lambda *a, **k: vus.append(k.get("project_dir")) or vrai(*a, **k)
        try:
            onglet._rafraichir_arbre()
            onglet._rafraichir_parametres()
            onglet._rafraichir_jetons() if hasattr(onglet, "_rafraichir_jetons") else None
        finally:
            gm.generate = vrai
        self.assertGreaterEqual(len(vus), 2)
        self.assertEqual(set(map(str, vus)), {str(self.projet)})
        onglet.deleteLater()

    def test_sauvegardes_visibles_et_restaurables(self):
        fichier = self.modele / "definition/tables/Ventes.tmdl"
        avant = fichier.read_bytes()
        self.generer()
        self.assertEqual(br.list_sessions(self.projet), [])
        session, = br.sessions_du_projet(self.projet, self.modele)
        self.assertTrue(session["partage"])
        # un autre modèle du même dossier ne se mélange pas
        self.generer(self.creer_modele("Autre"))
        self.assertEqual(len(br.sessions_du_projet(self.projet, self.modele)), 1)
        br.restore_session(session["dossier"], session["racine"])
        self.assertEqual(fichier.read_bytes(), avant)
        # l'annulation se voit aussi
        self.assertEqual({s["outil"] for s in br.sessions_du_projet(self.projet, self.modele)},
                         {"Mesures générées", "Restauration"})

    def test_meme_dossier_pas_de_doublon(self):
        self.generer()
        self.assertEqual(len(br.sessions_du_projet(self.commun, self.modele)), 1)
        self.assertEqual(br.sessions_du_projet(self.projet, None), [])

    def test_la_fenetre_les_restaure(self):
        from qtpy.QtWidgets import QApplication, QMessageBox
        _app = QApplication.instance() or QApplication([])
        import tabs.dialog_backups as db
        fichier = self.modele / "definition/tables/Ventes.tmdl"
        avant = fichier.read_bytes()
        self.generer()
        dlg = db.BackupsDialog(self.projet, model_dir=self.modele)
        self.assertIn("[modèle partagé]", dlg.tree.topLevelItem(0).text(0))
        messages = []
        anciens = QMessageBox.question, QMessageBox.information
        QMessageBox.question = staticmethod(lambda *a, **k: messages.append(a[2]) or QMessageBox.Yes)
        QMessageBox.information = staticmethod(lambda *a, **k: None)
        try:
            dlg._restore()
        finally:
            QMessageBox.question, QMessageBox.information = anciens
        self.assertIn(str(self.commun.resolve()), messages[0])
        self.assertEqual(fichier.read_bytes(), avant)
        dlg.deleteLater()

    def test_colonne_citee_par_le_rapport_d_un_autre_dossier(self):
        (self.rapport / "visual.json").write_text('{"queryRef": "Choix.Value4"}', encoding="utf-8")
        self.assertFalse(gm.colonne_citee(self.modele, "Choix", "Value4"))
        self.assertTrue(gm.colonne_citee(self.modele, "Choix", "Value4", self.projet))


if __name__ == "__main__":
    unittest.main()
