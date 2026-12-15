# -*- coding: utf-8 -*-
"""Éditer TD_Indicateurs.xlsx sans ouvrir Excel.

Toute la première feuille, comme une grille : les cellules, les lignes et les
colonnes (ajouter, renommer, retirer). « Ajouter les mesures manquantes »
pose une ligne pour chaque mesure de base du modèle que la colonne clé ne
connaît pas encore : c'est ce qui remplace la devinette d'autrefois, à la
création d'un classeur vide.

L'Excel reste la source de vérité, et Power BI le lit à l'actualisation :
enregistrer ici, puis actualiser TD_Indicateurs dans Power BI Desktop.
L'écriture passe par xlsx_lecture.ecrire_tableau : le classeur est sauvegardé
avant (_indicateurs_backups), écrit à côté puis substitué d'un coup, et un
Excel ouvert dessus fait échouer l'écriture sans rien abîmer.
"""

from __future__ import annotations

from pathlib import Path

from qtpy.QtCore import Qt
from qtpy.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

import backup_restore as br
import xlsx_lecture as xl
from core.theme import TEXT_DIM


def texte_cellule(v) -> str:
    """Ce que la grille montre d'une valeur de l'Excel."""
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


class IndicateursDialog(QDialog):
    """La grille de TD_Indicateurs, écrite dans l'Excel à l'enregistrement."""

    def __init__(self, xlsx, key_col: str = "mesure", model_kpis=None,
                 project_root=None, parent=None):
        super().__init__(parent)
        self.xlsx = Path(xlsx)
        self.key_col = key_col or "mesure"
        self.model_kpis = list(model_kpis or [])
        self.project_root = Path(project_root) if project_root else self.xlsx.parent
        self.setWindowTitle("Indicateurs · " + self.xlsx.name)
        self.resize(980, 560)
        self._sale = False
        self._mtime = None
        self._chargement = False

        lay = QVBoxLayout(self)
        self.lbl_info = QLabel("")
        self.lbl_info.setWordWrap(True)
        self.lbl_info.setStyleSheet(f"color:{TEXT_DIM};")
        lay.addWidget(self.lbl_info)

        self.table = QTableWidget(0, 0)
        self.table.setSelectionBehavior(QAbstractItemView.SelectItems)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.horizontalHeader().setSectionsClickable(True)
        self.table.horizontalHeader().sectionDoubleClicked.connect(self._renommer_colonne)
        self.table.itemChanged.connect(self._modifie)
        lay.addWidget(self.table, 1)

        rang = QHBoxLayout()
        for texte, action, tip in (
                ("+ Ligne", self._ajouter_ligne, "Ajouter une ligne vide à la fin."),
                ("Retirer les lignes", self._retirer_lignes,
                 "Retirer les lignes des cellules sélectionnées."),
                ("+ Colonne…", self._ajouter_colonne, "Ajouter une colonne à droite."),
                ("Renommer la colonne…", self._renommer_colonne,
                 "Renommer la colonne de la cellule sélectionnée "
                 "(ou double-cliquer sur son en-tête)."),
                ("Retirer la colonne", self._retirer_colonne,
                 "Retirer la colonne de la cellule sélectionnée.")):
            b = QPushButton(texte)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, f=action: f())
            rang.addWidget(b)
        self.btn_manquantes = QPushButton("")
        self.btn_manquantes.setToolTip(
            "Une ligne pour chaque mesure de base du modèle que la colonne clé\n"
            "ne connaît pas encore. Seule la clé est remplie : le reste se saisit ici.")
        self.btn_manquantes.clicked.connect(self._ajouter_manquantes)
        rang.addWidget(self.btn_manquantes)
        rang.addStretch()
        self.btn_save = QPushButton("Enregistrer dans l'Excel")
        self.btn_save.clicked.connect(self.enregistrer)
        b_fermer = QPushButton("Fermer")
        b_fermer.clicked.connect(self.close)
        rang.addWidget(self.btn_save)
        rang.addWidget(b_fermer)
        lay.addLayout(rang)

        self.charger()

    # ---- lecture -------------------------------------------------------------

    def charger(self) -> bool:
        try:
            entetes, lignes = xl.lire_tableau(self.xlsx)
            self._mtime = self.xlsx.stat().st_mtime
        except ImportError:
            self.lbl_info.setText("openpyxl introuvable : impossible de lire l'Excel.")
            self.btn_save.setEnabled(False)
            return False
        except (OSError, KeyError, ValueError) as e:
            self.lbl_info.setText(f"Lecture impossible : {e}")
            self.btn_save.setEnabled(False)
            return False
        self._chargement = True
        self.table.clear()
        self.table.setColumnCount(len(entetes))
        self.table.setRowCount(len(lignes))
        self.table.setHorizontalHeaderLabels(entetes)
        for r, ligne in enumerate(lignes):
            for c, v in enumerate(ligne):
                self.table.setItem(r, c, QTableWidgetItem(texte_cellule(v)))
        self.table.resizeColumnsToContents()
        self._chargement = False
        self._sale = False
        self._maj_info()
        return True

    # ---- état ----------------------------------------------------------------

    def entetes(self) -> list:
        return [self.table.horizontalHeaderItem(c).text()
                if self.table.horizontalHeaderItem(c) else ""
                for c in range(self.table.columnCount())]

    def lignes(self) -> list:
        """Les lignes de la grille, en valeurs d'Excel ; les vides sont omises."""
        out = []
        for r in range(self.table.rowCount()):
            ligne = []
            for c in range(self.table.columnCount()):
                it = self.table.item(r, c)
                ligne.append(xl.valeur_cellule(it.text() if it else ""))
            if any(v is not None for v in ligne):
                out.append(ligne)
        return out

    def _col_cle(self):
        for c, h in enumerate(self.entetes()):
            if h.strip().casefold() == self.key_col.casefold():
                return c
        return None

    def cles(self) -> list:
        c = self._col_cle()
        if c is None:
            return []
        out = []
        for r in range(self.table.rowCount()):
            it = self.table.item(r, c)
            if it and it.text().strip():
                out.append(it.text().strip())
        return out

    def manquantes(self) -> list:
        connues = {k.casefold() for k in self.cles()}
        return [k for k in self.model_kpis if k.casefold() not in connues]

    def _maj_info(self) -> None:
        n = len(self.manquantes()) if self._col_cle() is not None else 0
        self.btn_manquantes.setText(f"Ajouter les mesures manquantes ({n})")
        self.btn_manquantes.setEnabled(n > 0)
        cle = ("" if self._col_cle() is not None else
               f"  ⚠ Aucune colonne « {self.key_col} » : c'est la clé que lit l'outil.")
        self.lbl_info.setText(
            f"{self.xlsx}  ·  {self.table.rowCount()} ligne(s), "
            f"{self.table.columnCount()} colonne(s)"
            + ("  ·  modifié, pas encore enregistré" if self._sale else "")
            + cle + "\nPower BI lit ce classeur à l'actualisation : enregistrer ici, "
            "puis actualiser TD_Indicateurs dans Power BI Desktop.")

    def _modifie(self, *_):
        if self._chargement:
            return
        self._sale = True
        self._maj_info()

    # ---- lignes et colonnes ------------------------------------------------

    def _ajouter_ligne(self, valeurs=None) -> int:
        r = self.table.rowCount()
        self.table.insertRow(r)
        for c in range(self.table.columnCount()):
            v = (valeurs or {}).get(c, "")
            self.table.setItem(r, c, QTableWidgetItem(v))
        self._modifie()
        return r

    def _retirer_lignes(self) -> None:
        rangs = sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True)
        for r in rangs:
            self.table.removeRow(r)
        if rangs:
            self._modifie()

    def _demander_nom(self, titre, defaut="") -> str:
        nom, ok = QInputDialog.getText(self, titre, "Nom de la colonne :", text=defaut)
        nom = (nom or "").strip()
        if not ok or not nom:
            return ""
        autres = [h.casefold() for h in self.entetes() if h != defaut]
        if nom.casefold() in autres:
            QMessageBox.warning(self, titre, f"La colonne « {nom} » existe déjà.")
            return ""
        return nom

    def _ajouter_colonne(self, nom=None) -> int:
        nom = nom or self._demander_nom("Ajouter une colonne")
        if not nom:
            return -1
        c = self.table.columnCount()
        self.table.insertColumn(c)
        self.table.setHorizontalHeaderItem(c, QTableWidgetItem(nom))
        for r in range(self.table.rowCount()):
            self.table.setItem(r, c, QTableWidgetItem(""))
        self._modifie()
        return c

    def _colonne_choisie(self):
        c = self.table.currentColumn()
        return c if 0 <= c < self.table.columnCount() else None

    def _renommer_colonne(self, c=None, nom=None) -> None:
        c = self._colonne_choisie() if not isinstance(c, int) else c
        if c is None:
            return
        ancien = self.entetes()[c]
        nom = nom or self._demander_nom("Renommer la colonne", ancien)
        if not nom or nom == ancien:
            return
        if ancien.casefold() == self.key_col.casefold() and QMessageBox.question(
                self, "Renommer la clé",
                f"« {ancien} » est la colonne clé que lit l'outil. La renommer "
                "oblige à changer aussi ⚙ Réglages → Excel des indicateurs. "
                "Continuer ?") != QMessageBox.Yes:
            return
        self.table.setHorizontalHeaderItem(c, QTableWidgetItem(nom))
        self._modifie()

    def _retirer_colonne(self, c=None) -> None:
        c = self._colonne_choisie() if c is None else c
        if c is None:
            return
        nom = self.entetes()[c]
        cle = nom.casefold() == self.key_col.casefold()
        if QMessageBox.question(
                self, "Retirer la colonne",
                f"Retirer la colonne « {nom} » et son contenu ?"
                + ("\n\nC'est la colonne clé que lit l'outil." if cle else "")
                + "\n\nRien n'est écrit avant « Enregistrer », et l'Excel est "
                  "sauvegardé avant.") != QMessageBox.Yes:
            return
        self.table.removeColumn(c)
        self._modifie()

    def _ajouter_manquantes(self) -> int:
        c = self._col_cle()
        if c is None:
            return 0
        n = 0
        for k in self.manquantes():
            self._ajouter_ligne({c: k})
            n += 1
        return n

    # ---- écriture ------------------------------------------------------------

    def enregistrer(self) -> bool:
        entetes, lignes = self.entetes(), self.lignes()
        c = self._col_cle()
        if c is not None:
            vues, doublons = set(), []
            for ligne in lignes:
                k = "" if ligne[c] is None else str(ligne[c]).strip()
                if k and k.casefold() in vues:
                    doublons.append(k)
                vues.add(k.casefold())
            if doublons:
                QMessageBox.critical(
                    self, "Clé en double",
                    "Ces valeurs de « " + entetes[c] + " » apparaissent plus d'une "
                    "fois : " + ", ".join(sorted(set(doublons)))
                    + ".\nUne ligne par mesure : rien n'a été écrit.")
                return False
        try:
            if self.xlsx.stat().st_mtime != self._mtime and QMessageBox.question(
                    self, "L'Excel a changé",
                    f"{self.xlsx.name} a été modifié ailleurs depuis l'ouverture de "
                    "l'éditeur. L'écraser avec la grille ?") != QMessageBox.Yes:
                return False
        except OSError:
            pass
        session = br.BackupSession(br.backup_root(self.project_root, "_indicateurs_backups"),
                                   "Excel des indicateurs", self.project_root)
        try:
            xl.ecrire_tableau(self.xlsx, entetes, lignes, session.save)
        except PermissionError:
            br.abandonner(session)
            QMessageBox.critical(self, "Excel verrouillé",
                                 f"{self.xlsx.name} est ouvert dans Excel : le fermer "
                                 "et réessayer.")
            return False
        except (OSError, ValueError, ImportError) as e:
            br.abandonner(session)
            QMessageBox.critical(self, "Écriture impossible", str(e))
            return False
        session.close(f"{len(lignes)} ligne(s), {len(entetes)} colonne(s)")
        self._mtime = self.xlsx.stat().st_mtime
        self._sale = False
        self._maj_info()
        return True

    def closeEvent(self, event):
        if self._sale:
            r = QMessageBox.question(
                self, "Modifications non enregistrées",
                "Enregistrer les modifications dans l'Excel avant de fermer ?",
                QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
            if r == QMessageBox.Cancel or (r == QMessageBox.Save and not self.enregistrer()):
                event.ignore()
                return
        event.accept()

    def keyPressEvent(self, event):
        # Échap ferme par close(), qui demande avant de perdre des modifications
        if event.key() == Qt.Key_Escape:
            self.close()
            return
        super().keyPressEvent(event)
