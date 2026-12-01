"""Affiche l'attente même si une lecture ou un calcul occupe le fil graphique.

La fenêtre envoie un signe de vie et ses tâches de fond par le tube privé de
QProcess. Le sablier a sa propre boucle Qt, sans accès aux fichiers du rapport.
"""
from __future__ import annotations

from contextlib import contextmanager
import json
import sys
import threading
import time
from pathlib import Path

from qtpy.QtCore import QEventLoop, QObject, QPoint, QProcess, Qt, QTimer, Signal
from qtpy.QtGui import QWindow
from qtpy.QtWidgets import (QApplication, QColorDialog, QFileDialog, QInputDialog,
                            QMessageBox)

DELAI = 0.30
QUESTIONS = (QFileDialog, QColorDialog, QInputDialog, QMessageBox)


def gestion_attente():
    app = QApplication.instance()
    return getattr(app, "_attente_pbidouille", None)


class AttenteGlobale(QObject):
    def __init__(self, fenetre):
        super().__init__(fenetre)
        self.fenetre = fenetre
        self.travaux = {}
        self.libelles = {}
        self._fermee = False
        self.processus = QProcess(self)
        self.processus.setProcessChannelMode(QProcess.ForwardedErrorChannel)
        self.pouls = QTimer(self)
        self.pouls.setInterval(90)
        self.pouls.timeout.connect(self.actualiser)
        app = QApplication.instance()
        app._attente_pbidouille = self
        app.aboutToQuit.connect(self.fermer)
        app.focusWindowChanged.connect(self._transmettre)
        app.applicationStateChanged.connect(self._transmettre)
        self.processus.finished.connect(self.pouls.stop)
        self.processus.errorOccurred.connect(self._erreur)
        # Si le premier projet est long à ouvrir, le processus a déjà de quoi
        # situer son panneau avant même la première livraison par le tube.
        self.processus.start(sys.executable, ["-X", "utf8", "-B", str(Path(__file__).resolve()),
                                              json.dumps(self._etat())])
        self.pouls.start()

    def _erreur(self, *_):
        if self.processus.state() == QProcess.NotRunning:
            self.pouls.stop()

    def commencer(self, cle, titre, zone=None):
        debut = self.travaux[cle][0] if cle in self.travaux else time.monotonic()
        self.travaux[cle] = (debut, titre, zone)
        self.actualiser()

    def terminer(self, cle):
        if self.travaux.pop(cle, None) is not None:
            self.actualiser()

    @contextmanager
    def operation(self, titre):
        cle = object()
        self.libelles[cle] = titre
        try:
            self._transmettre()
            yield
        finally:
            del self.libelles[cle]
            self.actualiser()

    def _etat(self):
        app = QApplication.instance()
        modal = app.activeModalWidget()
        if modal is not None and not modal.isVisible():
            modal = None
        cible = modal or app.activeWindow()
        if cible is None or not cible.isVisible():
            cible = self.fenetre
        etat = {"pouls": time.monotonic()}
        if (not self.fenetre.isVisible() or self.fenetre.isMinimized()
                or not cible.isVisible() or isinstance(cible, QUESTIONS)
                or app.activePopupWidget() is not None
                or (app.platformName() != "windows" and app.applicationState() != Qt.ApplicationActive)):
            return etat
        zone = cible
        titre = ""
        debut = None
        centre = False
        if self.travaux and modal is None:
            debut, titre, emplacement = next(reversed(self.travaux.values()))
            if emplacement is not None and emplacement.window() is cible and emplacement.isVisible():
                zone, centre = emplacement, True
        origine = cible.mapToGlobal(QPoint(0, 0))
        coin = zone.mapTo(cible, QPoint(0, 0)) if zone is not cible else QPoint(0, 0)
        etat.update(fenetre=int(cible.winId()), origine=[origine.x(), origine.y()],
                    cadre=[coin.x(), coin.y(), zone.width(), zone.height()],
                    titre=titre, debut=debut, centre=centre,
                    operation=next(reversed(self.libelles.values()), None))
        return etat

    def actualiser(self, *_):
        if (not self._fermee and self.processus.state() != QProcess.NotRunning
                and self.processus.bytesToWrite() < 8192):
            donnees = json.dumps(self._etat(), ensure_ascii=True).encode("ascii") + b"\n"
            self.processus.write(donnees)

    def _transmettre(self, *_):
        # Une lecture peut commencer dès la sortie d'un dialogue, avant que
        # la boucle Qt ait eu le temps de transmettre la nouvelle fenêtre.
        self.actualiser()
        if not self._fermee and self.processus.bytesToWrite():
            self.processus.waitForBytesWritten(20)

    def fermer(self):
        if self._fermee:
            return
        self._fermee = True
        self.pouls.stop()
        app = QApplication.instance()
        if getattr(app, "_attente_pbidouille", None) is self:
            app._attente_pbidouille = None
        if self.processus.state() == QProcess.NotRunning:
            return
        # Le détachement d'une fenêtre enfant Windows peut solliciter son
        # propriétaire. Traiter ces messages pendant la fermeture du tube.
        boucle = QEventLoop()
        limite = QTimer(boucle)
        limite.setSingleShot(True)
        limite.timeout.connect(boucle.quit)
        self.processus.finished.connect(boucle.quit)
        self.processus.closeWriteChannel()
        if self.processus.state() != QProcess.NotRunning:
            limite.start(1500)
            if hasattr(boucle, "exec_"):
                boucle.exec_(QEventLoop.ExcludeUserInputEvents)
            else:
                boucle.exec(QEventLoop.ExcludeUserInputEvents)
        if self.processus.state() != QProcess.NotRunning:
            self.processus.kill()
            self.processus.waitForFinished(750)


def attente_a_montrer(etat, maintenant):
    """Retourne le libellé et le placement, ou None si la fenêtre est disponible."""
    if not etat.get("fenetre"):
        return None
    bloque = maintenant - etat["pouls"] >= DELAI
    if bloque and etat.get("operation"):
        return etat["operation"], True
    debut = etat["debut"]
    if debut is not None and maintenant - debut >= DELAI:
        return etat["titre"], etat["centre"] or bloque
    if bloque:
        return "Traitement en cours…", True
    return None


class _Commandes(QObject):
    recues = Signal(object)
    fin = Signal()

    def lire(self):
        try:
            for ligne in sys.stdin.buffer:
                self.recues.emit(json.loads(ligne))
        finally:
            self.fin.emit()


def _fenetre_disponible(identifiant):
    # Les sélecteurs natifs Windows suspendent les timers Qt et désactivent
    # leur propriétaire. Le panneau enfant suit déjà son ordre d'empilement.
    import ctypes
    from ctypes.wintypes import HWND
    user = ctypes.windll.user32
    fenetre = HWND(identifiant)
    return user.IsWindowEnabled(fenetre) and user.IsWindowVisible(fenetre) and not user.IsIconic(fenetre)


def _afficher(etat_initial):
    # Dans le processus graphique indépendant, le .py est lancé directement.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from sablier import PanneauAttente

    app = QApplication(sys.argv[:1])
    app.setQuitOnLastWindowClosed(False)
    panneau = PanneauAttente()
    panneau.setObjectName("attenteGlobale")
    panneau.setWindowTitle("PBIdouille — traitement en cours")
    panneau.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint
                           | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput)
    panneau.setAttribute(Qt.WA_ShowWithoutActivating)
    panneau.setAttribute(Qt.WA_TransparentForMouseEvents)
    panneau.setStyleSheet("""
        QWidget#attenteGlobale { background: #162032; border: 1px solid #3D8F6D; }
        QLabel { background: transparent; color: #E2E8F0; font-family: "Segoe UI"; font-size: 9pt; }
    """)
    panneau.winId()
    plateforme = app.platformName()
    etat = etat_initial
    proprietaire = None
    ancien_id = None

    def verifier():
        nonlocal proprietaire, ancien_id
        attente = attente_a_montrer(etat, time.monotonic())
        if not attente or (plateforme == "windows" and not _fenetre_disponible(etat["fenetre"])):
            if panneau.isVisible():
                panneau.hide()
            return
        identifiant = etat["fenetre"]
        if identifiant != ancien_id and plateforme in ("windows", "xcb"):
            panneau.hide()
            if ancien_id is not None:
                # La fermeture du dialogue peut avoir déjà détruit son enfant
                # natif. Le QWidget (et sa pioche) reste le même.
                panneau.destroy()
                panneau.winId()
            nouveau = QWindow.fromWinId(identifiant)
            panneau.windowHandle().setParent(nouveau)
            if proprietaire is not None:
                proprietaire.deleteLater()
            proprietaire = nouveau
            ancien_id = identifiant
        titre, centre = attente
        x, y, largeur, hauteur = etat["cadre"]
        if proprietaire is None:
            x += etat["origine"][0]
            y += etat["origine"][1]
        w, h = min(460, largeur), min(210, hauteur)
        if centre:
            x += (largeur - w) // 2
            y += (hauteur - h) // 2
        else:
            x += max(0, largeur - w - 10)
            y += max(0, hauteur - h - 10)
        panneau.setGeometry(x, y, w, h)
        if panneau.etape.text() != titre:
            panneau.etape.setText(titre)
        if not panneau.isVisible():
            panneau.show()

    def recevoir(nouvel_etat):
        nonlocal etat
        etat = nouvel_etat

    def fermer():
        minuterie.stop()
        panneau.hide()
        if proprietaire is not None:
            panneau.windowHandle().setParent(None)
        app.quit()

    commandes = _Commandes()
    commandes.recues.connect(recevoir, Qt.QueuedConnection)
    commandes.fin.connect(fermer, Qt.QueuedConnection)
    threading.Thread(target=commandes.lire, daemon=True).start()
    minuterie = QTimer()
    minuterie.timeout.connect(verifier)
    minuterie.start(60)
    return app.exec_() if hasattr(app, "exec_") else app.exec()


if __name__ == "__main__":
    sys.exit(_afficher(json.loads(sys.argv[1])))
