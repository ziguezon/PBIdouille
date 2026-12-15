"""Vérifie le chargement de Chop Chop via un onglet Qt et des PBIP temporaires."""
from pathlib import Path
import os
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
racine = Path(__file__).resolve().parents[1] / "bidouille"
sys.path[:0] = [str(racine), str(racine / "moteurs")]

from qtpy.QtTest import QTest
from qtpy.QtWidgets import QApplication, QPushButton, QTabWidget, QWidget
from core.project import Project
from tabs.tab_chopchop import ChopChopTab
from sablier import BLAGUES_ATTENTE, BlagueAttente


def creer_rapport(dossier, nom, nombre):
    pbip = dossier / (nom + ".pbip")
    pbip.write_text("{}", encoding="utf-8")
    rapport = pbip.with_suffix(".Report")
    rapport.mkdir()
    (rapport / "report.json").write_text("{}", encoding="utf-8")
    tables = pbip.with_suffix(".SemanticModel") / "definition" / "tables"
    tables.mkdir(parents=True)
    (tables / "Ventes.tmdl").write_text("table Ventes\n" + "".join(
        f"\n\tmeasure '{nom} {i}' = {i}\n" for i in range(nombre)), encoding="utf-8")
    return pbip


class Chargement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def attendre(self, condition):
        fin = time.monotonic() + 30
        while not condition() and time.monotonic() < fin:
            QTest.qWait(10)
        self.assertTrue(condition(), "Le chargement ne s'est pas terminé comme prévu.")

    def test_blague_visible_et_rotation_sans_doublon(self):
        chop = ChopChopTab()
        self.addCleanup(chop.close)
        chop.show()
        panneau = chop.panel
        blague = panneau.attente.findChild(BlagueAttente)
        self.assertFalse(blague._minuterie.isActive())
        self.assertEqual(blague._minuterie.interval(), 5000)
        blague._minuterie.setInterval(50)
        panneau.etape.setText("Analyse des mesures…")
        panneau._montrer_attente()
        premiere = blague.text()
        self.attendre(lambda: blague.text() != premiere)
        vues = [premiere, blague.text()]
        panneau._fin_attente()
        self.assertFalse(blague._minuterie.isActive())
        panneau._montrer_attente()
        vues.append(blague.text())
        for _ in range(len(BLAGUES_ATTENTE) - len(vues)):
            blague._minuterie.timeout.emit()
            vues.append(blague.text())
        self.assertEqual(len(set(vues)), 40)
        self.assertCountEqual(vues, BLAGUES_ATTENTE)

        # Forcer le cas où le nouveau mélange ferait immédiatement une répétition.
        nouveau_tour = [message for message in vues if message != vues[-1]] + [vues[-1]]
        with patch("sablier.sample", return_value=nouveau_tour) as melanger:
            deuxieme = []
            for _ in BLAGUES_ATTENTE:
                blague._minuterie.timeout.emit()
                deuxieme.append(blague.text())
            melanger.assert_called_once_with(BLAGUES_ATTENTE, 40)
        self.assertNotEqual(deuxieme[0], vues[-1])
        self.assertCountEqual(deuxieme, vues)
        self.assertEqual(panneau.etape.text(), "Analyse des mesures…")

    def test_animation_reanalyse_changement_et_erreur(self):
        with tempfile.TemporaryDirectory() as tmp:
            gros = creer_rapport(Path(tmp), "Entrepôt", 2500)
            petit = creer_rapport(Path(tmp), "Été", 2)
            onglets = QTabWidget()
            self.addCleanup(onglets.close)
            onglets.addTab(QWidget(), "Mesures")
            chop = ChopChopTab()
            onglets.addTab(chop, "Chop Chop")
            onglets.show()
            panneau = chop.panel
            chop.set_project(Project(gros))
            self.assertIsNone(panneau._processus)
            onglets.setCurrentWidget(chop)
            self.attendre(panneau.attente.isVisible)
            debut = panneau.attente.grab().toImage()
            QTest.qWait(150)
            self.assertNotEqual(debut, panneau.attente.grab().toImage())
            self.assertFalse(panneau.btn_delete.isEnabled())
            self.attendre(panneau.vue.isEnabled)
            self.assertFalse(panneau.attente.isVisible())
            self.assertEqual(len(panneau.result["measures"]), 2500)
            self.assertEqual(panneau._unused_groups[0].childCount(), 2500)

            next(b for b in panneau.findChildren(QPushButton) if b.text() == "Réanalyser").click()
            self.assertFalse(panneau.vue.isEnabled())
            onglets.setCurrentIndex(0)
            chop.set_project(Project(petit))
            onglets.setCurrentWidget(chop)
            self.attendre(panneau.vue.isEnabled)
            self.assertEqual(set(panneau.result["measures"]), {"Été 0", "Été 1"})
            self.assertIn("Été.Report", panneau.result["report_path"])

            (petit.with_suffix(".Report") / "report.json").unlink()
            chop.reload()
            self.attendre(panneau.vue.isEnabled)
            self.assertIsNone(panneau.result)
            self.assertIn("Aucun fichier JSON", panneau.info.text())
            self.assertEqual(panneau.tree.topLevelItemCount(), 0)
            self.assertFalse(panneau.btn_delete.isEnabled())
            (petit.with_suffix(".Report") / "report.json").write_text("{}")
            chop.reload()
            self.attendre(panneau.vue.isEnabled)
            self.assertEqual(panneau._unused_groups[0].childCount(), 2)


if __name__ == "__main__":
    unittest.main()
