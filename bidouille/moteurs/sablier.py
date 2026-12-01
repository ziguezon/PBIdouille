"""Le sablier et sa pioche de blagues, dessinés dans Qt pour tous les outils."""
from __future__ import annotations

import math
from random import randrange, sample

from qtpy.QtCore import QPointF, QRectF, Qt, QTimer, QVariantAnimation
from qtpy.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF
from qtpy.QtWidgets import QLabel, QVBoxLayout, QWidget

try:
    from core import theme as _theme
except ImportError:  # copie autonome de ChopChop
    _theme = None


BLAGUES_ATTENTE = (
    "J’avais une blague sur le DAX. Ça dépend du contexte.",
    "J’ai invité DISTINCT au souper. Personne n’est venu deux fois.",
    "Les doublons vous saluent. Les doublons vous saluent.",
    "Au resto, mes deux tables ont demandé une jointure.",
    "Ma table de faits refuse de commenter les rumeurs.",
    "Depuis qu’il est en étoile, mon modèle signe des autographes.",
    "Pourquoi les KPI jouent-ils si bien du tambour ? Ils ont le sens de la mesure.",
    "Le café du bureau ? Je le préfère avec un filtre.",
    "Mon graphique en cascade a encore oublié sa serviette.",
    "Le segment entre dans un bar. Il ne garde que les habitués.",
    "Pour dessert, un graphique en secteurs. Qui veut une pointe ?",
    "Rentrez les parenthèses, ça va passer.",
    "Ma table calendrier est célibataire. Pourtant, elle a plein de dates.",
    "Power Query fait du yoga. Sa posture préférée ? La table pivotée.",
    "J’ai demandé à deux tables si elles sortaient ensemble. « La relation est inactive. »",
    "MIN prend un petit café. MAX demande si ça se vend en chaudière.",
    "Ma moyenne est influençable. Une valeur extrême et elle change d’avis.",
    "Au cinéma, la médiane prend toujours le siège du milieu.",
    "J’ai appelé ma plante KPI. Enfin un indicateur au vert.",
    "Mon histogramme fait de la muscu. Il soulève des barres.",
    "Deux axes se donnent rendez-vous. « On se retrouve à l’origine ? »",
    "La légende a promis de faire court. Trois couleurs, puis elle se tait.",
    "Le nuage de points annonce des averses très localisées.",
    "BLANK m’a laissé un message vocal. Je te laisse deviner lequel.",
    "J’ai demandé de l’aide à RELATED. Il connaît quelqu’un dans l’autre table.",
    "SELECTEDVALUE hésitait entre deux desserts. Finalement, il n’a rien pris.",
    "COALESCE ouvre le frigo. Il prend le premier pot qui n’est pas vide.",
    "On a perdu la clé primaire. As-tu regardé sous la table ?",
    "Mon rapport adore le camping. Surtout les tables pliantes.",
    "J’ai demandé la taille du modèle. « Dans quelle dimension ? »",
    "J’ai offert des fleurs à Excel. En retour, il m’a donné une feuille.",
    "Ma colonne Texte avait un faible pour un nombre. Ce n’était pas son type.",
    "L’axe des ordonnées range même ses chaussettes par ordre croissant.",
    "Le total est parti marcher. On l’a retrouvé au pied de la colonne.",
    "Mon graphique en anneau apporte les beignes. Il garde les trous.",
    "J’ai mis le sablier à l’horizontale pour gagner du temps. Mauvais calcul.",
    "Chop Chop a sorti son ruban à mesurer. On lui a mal expliqué le mandat.",
    "J’ai changé le thème du rapport. Depuis, il ne parle plus que de ça.",
    "Mon rapport s’est mis au jazz. Il improvise sur quatre mesures.",
    "Ma requête avait froid. Je lui ai tricoté un cache.",
)


class BlagueAttente(QLabel):
    def __init__(self):
        super().__init__()
        self.setAlignment(Qt.AlignCenter)
        self.setWordWrap(True)
        self.setTextFormat(Qt.PlainText)
        police = self.font()
        police.setItalic(True)
        self.setFont(police)
        # La pioche continue d'une analyse à l'autre, même pour les attentes courtes.
        self._pioche = []
        self._minuterie = QTimer(self)
        self._minuterie.setInterval(5000)
        self._minuterie.timeout.connect(self._suivante)

    def _suivante(self):
        if not self._pioche:
            self._pioche = sample(BLAGUES_ATTENTE, len(BLAGUES_ATTENTE))
            if self._pioche[-1] == self.text():
                # Deux tours se touchent : tirer une autre première blague.
                i = randrange(len(self._pioche) - 1)
                self._pioche[i], self._pioche[-1] = self._pioche[-1], self._pioche[i]
        self.setText(self._pioche.pop())

    def showEvent(self, event):
        super().showEvent(event)
        self._suivante()
        self._minuterie.start()

    def hideEvent(self, event):
        self._minuterie.stop()
        super().hideEvent(event)


class Sablier(QWidget):
    """Deux équipiers retournent le grand sablier en actionnant son volant."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(208, 124)
        self.setAccessibleName("Analyse en cours")
        self.cycle = QVariantAnimation(self)
        self.cycle.setStartValue(0.0)
        self.cycle.setEndValue(1.0)
        self.cycle.setDuration(5000)
        self.cycle.setLoopCount(-1)
        self.cycle.valueChanged.connect(lambda _valeur: self.update())

    def showEvent(self, event):
        super().showEvent(event)
        self.cycle.start()

    def hideEvent(self, event):
        self.cycle.stop()
        super().hideEvent(event)

    @staticmethod
    def _dessiner_equipier(p, cote, prise, retrait, couleur):
        """Les pieds restent sur la passerelle. Les bras suivent la poignée du volant."""
        p.save()
        p.scale(cote, 1)
        main = QPointF(prise.x() + retrait, prise.y())
        flexion = (main.y() / 21 + 1) / 2
        epaule = QPointF(52 + 2 * flexion, -5 + 12 * flexion)
        bassin = QPointF(58 + 5 * flexion, 8 + 7 * flexion)
        tete = epaule + QPointF(-1, -6)
        peau = QColor("#FFD0A1") if cote < 0 else QColor("#D89F78")
        pantalon = QColor("#7791AA")

        def trait(points, teinte, largeur):
            p.setPen(QPen(teinte, largeur, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            p.drawPolyline(QPolygonF(points))

        # Une jambe en appui devant, l'autre tendue derrière.
        for genou, pied in ((QPointF(54 - 3 * flexion, 17), QPointF(53, 25)),
                            (QPointF(65, 17 + 3 * flexion), QPointF(71, 25))):
            trait([bassin, genou, pied], pantalon, 3.2)
            trait([pied, pied + QPointF(-4, 0)], QColor("#B9C9D4"), 2.6)
        trait([bassin, epaule], couleur, 6)
        # Le coude s'écarte à la reprise ; la main retombe sur la poignée suivante.
        coude = (epaule + main) * 0.5 + QPointF(1 + retrait * 0.5, 3)
        trait([epaule, coude], couleur, 4)
        trait([coude, main], peau, 2.7)

        p.setPen(Qt.NoPen)
        p.setBrush(peau)
        p.drawEllipse(tete, 4, 4.4)
        p.drawEllipse(tete + QPointF(-3.5, 0.5), 1.5, 1.1)
        # Les deux casques se lisent de profil, même à la taille de l'onglet.
        casque = QColor("#F5BD57") if cote < 0 else QColor("#E98968")
        p.setBrush(casque)
        p.drawPie(QRectF(tete.x() - 4.5, tete.y() - 5, 9, 8), 0, 180 * 16)
        trait([tete + QPointF(-5.8, -1.5), tete + QPointF(4, -1.5)], casque, 1.6)
        p.restore()

    def paintEvent(self, event):
        phase = self.cycle.currentValue() or 0.0
        ecoule = min(phase / 0.40, 1.0)
        # Trois prises de 60 degrés font un demi-tour. Pendant que les mains
        # reviennent, le volant reste en place et la poignée suivante les attend.
        gestes = min(3.0, max(0.0, (phase - 0.40) / 0.60 * 3))
        numero = min(2, int(gestes))
        temps = gestes - numero
        poussee = min(temps / 0.69, 1.0)
        retour = max(0.0, (temps - 0.69) / 0.31)
        poussee = poussee * poussee * (3 - 2 * poussee)
        retour = retour * retour * (3 - 2 * retour)
        angle = 60 * (numero + poussee)
        inclinaison = math.radians(angle)
        rayon = 42

        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(self.width() / 2, self.height() / 2 - 2)
        p.scale(1.15, 1.15)
        cadre = QColor(_theme.ACCENT if _theme else "#72C9B2")
        sable = QColor(_theme.YELLOW if _theme else "#E4BA56")
        structure = QColor("#536A79")
        p.setPen(QPen(structure, 1.7, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(-77, 45, 77, 45)
        for cote in (-1, 1):
            p.drawLine(44 * cote, 27, 77 * cote, 27)
            p.drawLine(48 * cote, 28, 48 * cote, 45)
            p.drawLine(74 * cote, 28, 74 * cote, 45)
            p.drawLine(48 * cote, 44, 73 * cote, 28)

        p.save()
        p.rotate(angle)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(cadre.darker(145), 1.8))
        p.drawEllipse(QPointF(0, 0), rayon, rayon)
        for x in (-16, 16):
            p.drawLine(x, -33, x, -39)
            p.drawLine(x, 33, x, 39)
        verre = QPainterPath(QPointF(-20, -30))
        verre.lineTo(20, -30)
        verre.cubicTo(20, -13, 2, -5, 2, 0)
        verre.cubicTo(2, 5, 20, 13, 20, 30)
        verre.lineTo(-20, 30)
        verre.cubicTo(-20, 13, -2, 5, -2, 0)
        verre.cubicTo(-2, -5, -20, -13, -20, -30)
        verre.closeSubpath()
        reflet = QColor(cadre)
        reflet.setAlpha(20)
        p.fillPath(verre, reflet)

        p.save()
        p.setClipPath(verre)
        haut = 24 * math.sqrt(1 - ecoule)
        p.fillRect(QRectF(-22, -haut, 44, haut), sable)
        if 0 < ecoule < 1:
            p.setPen(Qt.NoPen)
            p.setBrush(sable)
            for grain in range(3):
                y = 1 + ((phase * 13 + grain / 3) % 1) * 27
                p.drawEllipse(QPointF(0, y), 0.9, 1.2)
        # La surface du sable reste horizontale pendant la rotation.
        p.setClipRect(QRectF(-22, 0, 44, 31), Qt.IntersectClip)
        p.rotate(-angle)
        niveau = 30 * math.sqrt(1 - 0.64 * ecoule) if ecoule < 1 else 21 * math.cos(inclinaison) - 3
        p.fillRect(QRectF(-48, niveau, 96, 50 - niveau), sable)
        p.restore()
        p.setPen(QPen(cadre, 2))
        p.setBrush(Qt.NoBrush)
        p.drawPath(verre)
        p.setPen(QPen(cadre, 3.3, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(-22, -33, 22, -33)
        p.drawLine(-22, 33, 22, 33)
        p.setPen(Qt.NoPen)
        p.setBrush(cadre.lighter(115))
        for degres in range(-30, 330, 60):
            rad = math.radians(degres)
            p.drawEllipse(QPointF(rayon * math.cos(rad), rayon * math.sin(rad)), 1.8, 1.8)
        p.restore()

        bras = math.radians(-30 + 60 * (poussee - retour))
        retrait = 4 * math.sin(math.pi * retour)
        for cote, couleur in ((-1, QColor("#78B7DA")), (1, QColor("#E58C74"))):
            prise = QPointF(rayon * math.cos(bras), cote * rayon * math.sin(bras))
            self._dessiner_equipier(p, cote, prise, retrait, couleur)
        p.end()


class PanneauAttente(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        centre = QVBoxLayout(self)
        centre.addStretch()
        centre.addWidget(Sablier(), 0, Qt.AlignCenter)
        self.etape = QLabel()
        self.etape.setAlignment(Qt.AlignCenter)
        self.etape.setTextFormat(Qt.PlainText)
        self.etape.setWordWrap(True)
        centre.addWidget(self.etape)
        centre.addWidget(BlagueAttente())
        centre.addStretch()
