"""Le sablier global dans un second processus Qt, y compris si la fenêtre est bloquée."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
racine = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(racine), str(racine / "bidouille"), str(racine / "bidouille/moteurs")]

from qtpy.QtCore import QTimer
from qtpy.QtTest import QTest
from qtpy.QtWidgets import QApplication, QDialog, QInputDialog

import attente_globale
import sablier


def observer(etat):
    # La sonde observe les vrais widgets dans le processus d'affichage. Le fil
    # principal peut rester arrêté pendant qu'on vérifie deux images du sablier.
    class Sonde(sablier.PanneauAttente):
        def __init__(self):
            super().__init__()
            print("PRET", flush=True)

        def showEvent(self, ev):
            super().showEvent(ev)
            print("VISIBLE " + self.etape.text(), flush=True)
            if QApplication.platformName() == "windows":
                import ctypes
                from ctypes.wintypes import HWND
                user = ctypes.windll.user32
                user.GetParent.restype = HWND
                hwnd = HWND(int(self.winId()))
                if user.GetWindowLongW(hwnd, -16) & 0x40000000:  # WS_CHILD
                    print("ANCRE " + str(user.GetParent(hwnd)), flush=True)
            dessin = self.findChild(sablier.Sablier)
            image = dessin.grab().toImage()

            def comparer():
                if self.isVisible() and dessin.grab().toImage() != image:
                    print("ANIME " + self.etape.text(), flush=True)
            QTimer.singleShot(210, comparer)

        def hideEvent(self, ev):
            super().hideEvent(ev)
            print("MASQUE", flush=True)

    with patch.object(sablier, "PanneauAttente", Sonde):
        return attente_globale._afficher(etat)


class Attentes(unittest.TestCase):
    def setUp(self):
        from _fixture import reglages_jetables
        from app import BidouilleWindow
        self.app = QApplication.instance() or QApplication([])
        reglages_jetables("attente_globale_" + str(os.getpid()))
        self.fen = BidouilleWindow(charger_projet=False)
        self.addCleanup(self.fen.close)
        self.fen.show()
        self.fen.activateWindow()
        self.app.processEvents()
        with patch.object(attente_globale, "__file__", __file__):
            self.gestion = attente_globale.AttenteGlobale(self.fen)
        self.addCleanup(self.fermer)
        self.sortie = ""
        self.attendre("PRET")

    def fermer(self):
        self.gestion.fermer()
        self.assertEqual(self.gestion.processus.exitCode(), 0)

    def lire(self):
        self.sortie += bytes(self.gestion.processus.readAllStandardOutput()).decode("utf-8")

    def attendre(self, texte):
        fin = time.monotonic() + 6
        while texte not in self.sortie.splitlines() and time.monotonic() < fin:
            QTest.qWait(15)
            self.lire()
        self.assertIn(texte, self.sortie.splitlines(), self.sortie)

    def test_ouverture_bloquante_et_autre_action_lente(self):
        from projet_minimal import creer
        with tempfile.TemporaryDirectory() as tmp:
            pbip = creer(Path(tmp) / "Atelier")
            # Distinguer la construction de la fixture de l'ouverture du rapport.
            QTest.qWait(250)
            self.lire()
            self.sortie = ""
            with patch.object(self.fen.tab_config, "set_project", side_effect=lambda projet: time.sleep(1)):
                self.fen._set_project(pbip)
            self.attendre("ANIME Ouverture du rapport…")
            if self.app.platformName() == "windows":
                self.attendre("ANCRE " + str(int(self.fen.winId())))
            self.attendre("MASQUE")
            self.sortie = ""
            time.sleep(1)  # action sans aucun curseur ni signal spécifique
            self.attendre("ANIME Traitement en cours…")
            self.attendre("MASQUE")

    def test_dialogue_puis_retour_au_rapport(self):
        dlg = QDialog(self.fen)
        dlg.setModal(True)
        dlg.resize(620, 350)
        dlg.show()
        dlg.activateWindow()
        QTest.qWait(200)
        time.sleep(1)
        self.attendre("ANIME Traitement en cours…")
        if self.app.platformName() == "windows":
            self.attendre("ANCRE " + str(int(dlg.winId())))
        dlg.accept()
        dlg.deleteLater()
        self.fen.activateWindow()
        self.attendre("MASQUE")
        self.sortie = ""
        QTest.qWait(200)
        time.sleep(1)
        self.attendre("ANIME Traitement en cours…")
        if self.app.platformName() == "windows":
            self.attendre("ANCRE " + str(int(self.fen.winId())))

    def test_tache_de_fond_confirmation_et_repos(self):
        from core.runner import ToolRunner
        QTest.qWait(500)
        self.lire()
        self.assertNotIn("VISIBLE", self.sortie)
        fin = threading.Event()
        def calcul(log):
            fin.wait(6)

        fil = ToolRunner(calcul, titre_attente="Propagation des attributs")
        fil.start()
        try:
            self.attendre("ANIME Propagation des attributs")
            boite = QInputDialog(self.fen)
            boite.setLabelText("Nom du groupe ?")
            boite.setModal(True)
            boite.show()
            try:
                self.attendre("MASQUE")
                self.sortie = ""
                QTest.qWait(450)
                self.lire()
                self.assertNotIn("VISIBLE", self.sortie)
            finally:
                boite.reject()
            self.fen.activateWindow()
            self.attendre("VISIBLE Propagation des attributs")
        finally:
            fin.set()
            fil.wait(4000)
        self.attendre("MASQUE")
        self.assertFalse(self.gestion.travaux)


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1].startswith("{"):
        sys.exit(observer(json.loads(sys.argv[1])))
    unittest.main()
