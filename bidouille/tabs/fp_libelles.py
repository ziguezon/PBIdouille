# -*- coding: utf-8 -*-
"""Les libellés des calculs : ce que montre un segment posé sur
TD_Calculs[Libellé]. Ceux des branches se règlent avec chaque branche
(⚙ Réglages → Branches, « Nom dans le segment »).

Une rangée par valeur que la génération mettra dans ces tables. Le config ne
garde que les libellés remplis (fieldParameter.tdLabels), par valeur : celui
d'une valeur absente aujourd'hui (une variation décochée) attend son retour.
"""

from __future__ import annotations

from qtpy.QtCore import Qt, Signal
from qtpy.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

ROLES = (("calculs", "Calcul"),)
ROLE_CLE = Qt.UserRole


class EditeurLibelles(QWidget):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._libelles: dict = {}
        self._valeurs: dict = {}
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.note = QLabel()
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Colonne", "Valeur", "Libellé"])
        self.table.verticalHeader().hide()
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        entete = self.table.horizontalHeader()
        entete.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        entete.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        entete.setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setMinimumHeight(220)
        self.table.itemChanged.connect(self._sur_changement)
        lay.addWidget(self.table)
        self._remplir()

    def load(self, libelles) -> None:
        """Les libellés du config. Les valeurs, elles, viennent de l'aperçu."""
        libelles = libelles if isinstance(libelles, dict) else {}
        self._libelles = {role: {str(k): str(v) for k, v in libelles[role].items() if v}
                          for role, _ in ROLES if isinstance(libelles.get(role), dict)}
        self._remplir()

    def set_valeurs(self, valeurs) -> None:
        """Les valeurs des tables. Les mêmes qu'avant : rien ne bouge, pour ne
        pas fermer une case en cours de saisie."""
        valeurs = {role: list((valeurs or {}).get(role) or []) for role, _ in ROLES}
        if valeurs != self._valeurs:
            self._valeurs = valeurs
            self._remplir()

    def libelles(self) -> dict:
        """Ce que le config garde : les libellés remplis seulement."""
        return {role: dict(d) for role, d in self._libelles.items() if d}

    def _remplir(self) -> None:
        rangees = [(role, nom, v) for role, nom in ROLES
                   for v in self._valeurs.get(role) or []]
        self.note.setText(
            "Le texte que montre un segment posé sur TD_Calculs[Libellé]. Vide : la "
            "valeur elle-même. Pour une branche (YTD…) : ⚙ Réglages → Branches, "
            "« Nom dans le segment »." if rangees else
            "Aucune valeur pour l'instant : il faut un modèle ouvert, au moins une table "
            "paramètre, et la case « Créer et relier TD_Calculs » cochée.")
        self.table.setVisible(bool(rangees))
        self.table.blockSignals(True)
        self.table.setRowCount(len(rangees))
        for i, (role, nom, v) in enumerate(rangees):
            for col, texte in enumerate((nom, v, self._libelles.get(role, {}).get(v, ""))):
                it = QTableWidgetItem(texte)
                if col < 2:
                    it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                else:
                    it.setData(ROLE_CLE, role + "\n" + v)
                self.table.setItem(i, col, it)
        self.table.blockSignals(False)

    def _sur_changement(self, it) -> None:
        cle = it.data(ROLE_CLE)
        if not cle:
            return
        role, v = cle.split("\n", 1)
        texte = it.text().strip()
        d = self._libelles.setdefault(role, {})
        if d.get(v, "") == texte:
            return
        if texte:
            d[v] = texte
        else:
            d.pop(v, None)
        self.changed.emit()
