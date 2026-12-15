# -*- coding: utf-8 -*-
"""Onglet « Rapport » : lance la propagation du formatage conditionnel et la
coloration des matrices par KPI, avec plus d'options que les scripts en CLI.
Chaque outil tourne dans un thread (core.runner) ; le journal est commun."""

from __future__ import annotations

import html
import json
from pathlib import Path

from qtpy.QtCore import Qt, QTimer, Signal
from qtpy.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core import model_reader, report_reader
from core.journal import Journal
from core.runner import ToolRunner
from tabs.dialog_guide import bouton_schema
from core.theme import (curseur_attente, TEXT, TEXT_DIM, TEXT_MUTED, YELLOW,
                        checkable_list_stylesheet)

import propagate_cf
import color_matrix_by_kpi
import figer_mesures
import generate_measures


# cocher une page coche ses visuels (le drapeau a changé de nom avec Qt 5.6)
AUTO_COCHE = getattr(Qt, "ItemIsAutoTristate", None) or Qt.ItemIsTristate


class ReportTab(QWidget):
    # le lien « Se règle dans ⚙ Réglages » de la fiche Excel : la fenêtre
    # ouvre les réglages (l'onglet ne connaît pas les autres onglets)
    ouvrir_reglages = Signal()

    def __init__(self, journal=None):
        super().__init__()
        # le journal est celui de l'app (colonne de droite). Un onglet
        # construit seul — un test — s'en fait un pour lui : aucun appelant
        # n'a donc à vérifier qu'il existe.
        self.journal = journal or Journal()
        self.project = None
        self._kpis = []          # KPI du modèle (paramètre de champ)
        self._runner = None
        self._queue = []
        self._failed = False

        root = QVBoxLayout(self)
        root.addWidget(self._build_propagation_group())
        root.addWidget(self._build_colors_group())

        chain_bar = QHBoxLayout()
        self.btn_chain = QPushButton("Propager puis colorer")
        self.btn_chain.clicked.connect(self._run_chain)
        chain_bar.addStretch()
        chain_bar.addWidget(self.btn_chain)
        root.addLayout(chain_bar)
        root.addWidget(self._build_figer_group())
        root.addStretch(1)      # le journal a sa colonne : rien à étirer ici

        self._action_buttons = [self.btn_propagate, self.btn_branches,
                                self.btn_colorize, self.btn_chain,
                                self.btn_figer, self.btn_defiger,
                                self.btn_parametrer]
        self._set_enabled(False)

    # ---- construction de l'UI -------------------------------------------------

    def _build_propagation_group(self) -> QGroupBox:
        box = QGroupBox("Propagation des attributs (formatage conditionnel)")
        grid = QGridLayout(box)

        # --- d'où vient le formatage : la GRILLE DES SOURCES ---
        # Le gabarit de base et ses exceptions vivent dans propagation.json,
        # partagé par les versions du rapport (cf. propagate_cf.Sources) :
        # ici, un résumé et le bouton qui ouvre la grille. Plus de gabarit ni
        # de cibles à choisir dans l'onglet — deux endroits pour dire la même
        # chose finissaient par se contredire.
        grid.addWidget(QLabel("Sources :"), 0, 0, Qt.AlignTop)
        self.lbl_sources = QLabel("")
        self.lbl_sources.setWordWrap(True)
        grid.addWidget(self.lbl_sources, 0, 1)
        ligne = QHBoxLayout()
        self.btn_sources = QPushButton("Grille des sources…")
        self.btn_sources.setToolTip(
            "De quel ICP chaque ICP copie le formatage de chaque variation :\n"
            "le gabarit de base pour tout le monde, un gabarit par groupe\n"
            "d'ICP, un gabarit par variation, et des règles case par case.")
        self.btn_sources.clicked.connect(self._open_sources_dialog)
        ligne.addWidget(self.btn_sources)
        ligne.addWidget(bouton_schema(self, "propagation"))
        ligne.addStretch()
        grid.addLayout(ligne, 1, 1)

        grid.addWidget(QLabel("Branches :"), 2, 0, Qt.AlignTop)
        self.lst_branches = QListWidget()
        self.lst_branches.setStyleSheet(checkable_list_stylesheet())
        self.lst_branches.setMaximumHeight(70)
        grid.addWidget(self.lst_branches, 2, 1)

        # --- d'où partent les branches : le Réel, ou une branche ---
        grid.addWidget(QLabel("Face maîtresse :"), 3, 0)
        maitre = QHBoxLayout()
        self.cmb_maitre = QComboBox()
        self.cmb_maitre.setToolTip(
            "La face dont le formatage est recopié sur les autres.\n\n"
            "Réel (par défaut) : le formatage du Réel descend sur les branches\n"
            "cochées (YTD...).\n"
            "Une branche : son formatage est recopié sur le Réel et les autres\n"
            "branches. Pour un rapport monté sur les mesures YTD, puis mis en\n"
            "paramètre de champ.\n\n"
            "Ce qui n'existe que sur une autre face y reste.\n"
            "Vaut pour « Propager » et « Vers les branches seulement ».")
        self.cmb_maitre.addItem("Réel", "")
        maitre.addWidget(self.cmb_maitre)
        maitre.addStretch()
        grid.addLayout(maitre, 3, 1)

        # --- où propager : tout le rapport, une page, ou un visuel ---
        grid.addWidget(QLabel("Portée :"), 4, 0)
        portee = QHBoxLayout()
        self.cmb_page = QComboBox()
        self.cmb_page.setToolTip(
            "Par défaut, la propagation passe sur tous les visuels du rapport.\n"
            "Choisir une page pour ne propager que sur elle.")
        self.cmb_page.setMinimumContentsLength(18)
        self.cmb_visuel = QComboBox()
        self.cmb_visuel.setToolTip(
            "Sur la page choisie : tous ses visuels, ou un seul.\n"
            "Les autres visuels ne sont ni lus, ni modifiés, ni nettoyés.")
        self.cmb_visuel.setMinimumContentsLength(24)
        self.cmb_page.currentIndexChanged.connect(self._on_page_portee)
        portee.addWidget(self.cmb_page, 1)
        portee.addWidget(self.cmb_visuel, 2)
        grid.addLayout(portee, 4, 1)
        self._remplir_pages()

        opts = QHBoxLayout()
        self.chk_prop_dry = QCheckBox("Aperçu (dry-run)")
        self.chk_prop_dry.setChecked(True)
        self.chk_prop_verbose = QCheckBox("Verbeux")
        opts.addWidget(self.chk_prop_dry)
        opts.addWidget(self.chk_prop_verbose)
        opts.addStretch()
        # sans gabarit : chaque ICP vers SES branches (visuels montés un par
        # ICP, déjà formatés à la main sur le Réel)
        self.btn_branches = QPushButton("Vers les branches seulement")
        self.btn_branches.setToolTip(
            "Sans gabarit ni grille des sources : le formatage du Réel de\n"
            "chaque ICP est recopié sur SES branches cochées (YTD...).\n"
            "Rien ne passe d'un ICP à un autre.\n\n"
            "Pour des visuels montés un par ICP, réglés à la main sur le Réel.\n"
            "Même portée, même aperçu, même sauvegarde que « Propager ».")
        self.btn_branches.clicked.connect(self._run_branches)
        opts.addWidget(self.btn_branches)
        self.btn_propagate = QPushButton("Propager")
        self.btn_propagate.setToolTip(
            "Aligne chaque case de la grille sur sa source : ce que la source "
            "porte est recopié, ce qu'elle ne porte PLUS est retiré.\n"
            "Chaque visuel modifié est copié dans _backupsPBIdouille\\_propagate_backups\\ avant "
            "écriture. Laisser « Aperçu » coché pour voir le détail sans rien "
            "changer.")
        self.btn_propagate.clicked.connect(self._run_propagate)
        opts.addWidget(self.btn_propagate)
        grid.addLayout(opts, 5, 0, 1, 2)
        grid.setColumnStretch(1, 1)
        return box

    ETATS_FIGER = {figer_mesures.PARAMETRE: "paramètre",
                   figer_mesures.FIGE: "figé",
                   figer_mesures.MIXTE: "figé en partie",
                   figer_mesures.MESURES: "mesures"}

    def _build_figer_group(self) -> QGroupBox:
        box = QGroupBox("Figer les mesures des visuels")
        v = QVBoxLayout(box)
        note = QLabel("Remplace un paramètre de champ par ses vraies mesures. Un clic "
                      "dans le visuel ne change alors plus l'ICP des autres. "
                      "Les cases cochées sont gardées avec cette copie du rapport. "
                      "« Mettre en paramètre » fait l'inverse pour un visuel monté "
                      "sur des mesures (état « mesures ») : un segment de branche "
                      "le fait ensuite basculer, YTD ou Réel.")
        note.setWordWrap(True)
        note.setStyleSheet(f"color:{TEXT_DIM};")
        v.addWidget(note)
        # cocher une page coche ses visuels
        self.arbre_figer = QTreeWidget()
        self.arbre_figer.setToolTip(
            "Cocher : ce que « Figer les mesures » fige à chaque fois.\n"
            "Une page cochée couvre aussi les visuels qu'on y ajoutera.\n"
            "Clic droit sur des lignes : agir sur elles sans changer les cases.\n"
            "« mesures » : un visuel sans paramètre, que « Mettre en paramètre »\n"
            "peut convertir.")
        self.arbre_figer.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.arbre_figer.setContextMenuPolicy(Qt.CustomContextMenu)
        self.arbre_figer.customContextMenuRequested.connect(self._menu_figer)
        self.arbre_figer.itemChanged.connect(self._on_case_figer)
        # cocher une page change plusieurs cases : un seul enregistrement, et
        # seulement pour les pages touchées
        self._pages_touchees = set()
        self._carte_en_attente = QTimer(self)
        self._carte_en_attente.setSingleShot(True)
        self._carte_en_attente.setInterval(0)
        self._carte_en_attente.timeout.connect(self._sauver_carte)
        self._carte_partagee_dite = None     # l'ancien figer.json déjà signalé
        self.arbre_figer.setHeaderLabels(["Page / visuel", "État", "Paramètre"])
        self.arbre_figer.setColumnWidth(0, 300)
        self.arbre_figer.setColumnWidth(1, 150)
        self.arbre_figer.setMinimumHeight(110)
        self.arbre_figer.setMaximumHeight(190)
        v.addWidget(self.arbre_figer)
        bas = QHBoxLayout()
        self.chk_figer_dry = QCheckBox("Aperçu (dry-run)")
        self.chk_figer_dry.setChecked(True)
        bas.addWidget(self.chk_figer_dry)
        bas.addStretch()
        self.btn_parametrer = QPushButton("Mettre en paramètre")
        self.btn_parametrer.setToolTip(
            "Pour les lignes SURLIGNÉES (pas les cases) : les mesures d'un visuel\n"
            "qui sont dans une table paramètre laissent la place à ce paramètre,\n"
            "filtré sur leurs Indicateur et Calcul, pas sur leur Branche.\n"
            "Un segment à sélection unique sur TD_Calculs_Branches fait alors\n"
            "basculer le visuel d'une branche à l'autre.\n\n"
            "Le formatage reste sur les mesures montrées : « Face maîtresse »,\n"
            "plus haut, le recopie ensuite sur les autres branches.")
        self.btn_parametrer.clicked.connect(self._run_parametrer)
        bas.addWidget(self.btn_parametrer)
        self.btn_defiger = QPushButton("Revenir au paramètre")
        self.btn_defiger.setToolTip(
            "Remet le paramètre de champ et ses filtres, comme avant « Figer ».\n"
            "Le formatage fait depuis reste en place.")
        self.btn_defiger.clicked.connect(lambda: self._run_figer(figer_mesures.defiger))
        bas.addWidget(self.btn_defiger)
        self.btn_figer = QPushButton("Figer les mesures")
        self.btn_figer.setToolTip(
            "Garde les mesures affichées au dernier enregistrement du rapport,\n"
            "et retire le paramètre de champ et ses filtres.\n"
            "Le retour est gardé dans le visuel.")
        self.btn_figer.clicked.connect(lambda: self._run_figer(figer_mesures.figer))
        bas.addWidget(self.btn_figer)
        v.addLayout(bas)
        return box

    def _remplir_figer(self):
        """Les visuels à paramètre de mesures et les visuels figés, par page.
        Les cases viennent de la carte (figer.json, dans le .Report)."""
        self._sauver_carte_si_besoin()
        self.arbre_figer.blockSignals(True)
        try:
            self._remplir_figer_cases()
        finally:
            self.arbre_figer.blockSignals(False)

    def _remplir_figer_cases(self):
        avant = set(self._coches_figer())
        self.arbre_figer.clear()
        if not (self.project and self.project.valid):
            return
        try:
            carte = figer_mesures.lire_carte(self.project.report_dir)
        except figer_mesures.CarteIllisible as e:
            carte = None            # les cases restent, rien ne sera écrit
            self.journal.info(f"⚠ {e}. Les cases ne seront pas gardées tant que le "
                              "fichier n'est pas corrigé ou supprimé.")
        vieux = figer_mesures.ancienne_carte(self.project.report_dir)
        if vieux is not None and self._carte_partagee_dite != vieux:
            self._carte_partagee_dite = vieux
            self.journal.info(
                f"⚠ Le figer.json à côté du .pbip ({vieux.parent.name}) n'est plus lu : "
                "chaque copie du rapport garde maintenant ses cases dans son dossier "
                ".Report. Ici, les visuels déjà figés sont cochés ; cocher les autres "
                "au besoin.")
        par_page: dict = {}
        for x in figer_mesures.inventaire(self.project.report_dir, self._parametres()):
            par_page.setdefault(x["page"], []).append(x)
        try:
            pages = report_reader.pages(self.project.report_dir)
        except OSError:
            pages = []
        for pg in pages:
            if pg["id"] not in par_page:
                continue
            haut = QTreeWidgetItem([pg["display"]])
            haut.setData(0, Qt.UserRole, pg["id"])
            haut.setFlags(haut.flags() | Qt.ItemIsUserCheckable | AUTO_COCHE)
            self.arbre_figer.addTopLevelItem(haut)
            for x in par_page[pg["id"]]:
                coche = (figer_mesures.dans_carte(carte, x["cle"]) if carte
                         else x["cle"] in avant)
                it = QTreeWidgetItem([x["nom"], "", ", ".join(x["tables"])])
                it.setData(0, Qt.UserRole, x["cle"])
                it.setData(1, Qt.UserRole, x["etat"])
                it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
                it.setCheckState(0, Qt.Checked if coche else Qt.Unchecked)
                it.setToolTip(0, f"{len(x['mesures'])} mesure(s) :\n"
                              + "\n".join(x["mesures"]))
                haut.addChild(it)
                self._dire_etat_figer(it)
            haut.setExpanded(True)

    def _dire_etat_figer(self, it):
        """L'état du visuel, et ce qu'il lui manque pour suivre sa case."""
        etat, coche = it.data(1, Qt.UserRole), it.checkState(0) == Qt.Checked
        texte = self.ETATS_FIGER[etat]
        if etat == figer_mesures.MESURES:
            pass                    # déjà sur ses mesures, cochée ou non
        elif coche and etat != figer_mesures.FIGE:
            texte += ", à figer"
        elif not coche and etat != figer_mesures.PARAMETRE:
            texte += ", décoché"
        it.setText(1, texte)

    def _lignes_figer(self) -> list:
        """[(page, visuels)] de la liste."""
        hauts = [self.arbre_figer.topLevelItem(i)
                 for i in range(self.arbre_figer.topLevelItemCount())]
        return [(h, [h.child(k) for k in range(h.childCount())]) for h in hauts]

    def _coches_figer(self) -> list:
        return [it.data(0, Qt.UserRole) for _h, enfants in self._lignes_figer()
                for it in enfants if it.checkState(0) == Qt.Checked]

    def _on_case_figer(self, item, colonne):
        if colonne == 0:
            self._pages_touchees.add((item.parent() or item).data(0, Qt.UserRole))
            self._carte_en_attente.start()

    def _sauver_carte_si_besoin(self):
        if self._carte_en_attente.isActive():
            self._carte_en_attente.stop()
            self._sauver_carte()

    def _sauver_carte(self):
        """Écrit dans figer.json les cases des pages touchées, si elles y
        changent quelque chose."""
        touchees, self._pages_touchees = self._pages_touchees, set()
        if not self.project:
            return
        rep = self.project.report_dir
        self.arbre_figer.blockSignals(True)
        for _h, enfants in self._lignes_figer():
            for it in enfants:
                self._dire_etat_figer(it)
        self.arbre_figer.blockSignals(False)
        self.arbre_figer.viewport().update()
        try:
            carte = figer_mesures.lire_carte(rep)     # relue du disque
            avant = json.dumps(carte)
            for haut, enfants in self._lignes_figer():
                if haut.data(0, Qt.UserRole) not in touchees:
                    continue
                figer_mesures.noter_carte(
                    carte, haut.data(0, Qt.UserRole), haut.text(0),
                    {it.data(0, Qt.UserRole): (it.text(0), it.checkState(0) == Qt.Checked)
                     for it in enfants})
            if json.dumps(carte) != avant:
                figer_mesures.ecrire_carte(rep, carte)
        except (figer_mesures.CarteIllisible, OSError) as e:
            self.journal.info(f"⚠ Cases non gardées : {e}.")

    def _menu_figer(self, pos):
        """Clic droit : agir sur les lignes choisies, sans toucher à la carte."""
        cles = self._choisis_figer()
        if not cles or self._runner is not None:
            return
        menu = QMenu(self)
        a_figer = menu.addAction(f"Figer {len(cles)} visuel(s)")
        a_revenir = menu.addAction(f"Revenir au paramètre, {len(cles)} visuel(s)")
        a_mettre = menu.addAction(f"Mettre en paramètre, {len(cles)} visuel(s)")
        point = self.arbre_figer.viewport().mapToGlobal(pos)
        choix = menu.exec_(point) if hasattr(menu, "exec_") else menu.exec(point)
        if choix is a_figer:
            self._run_figer(figer_mesures.figer, cles)
        elif choix is a_revenir:
            self._run_figer(figer_mesures.defiger, cles)
        elif choix is a_mettre:
            self._run_figer(figer_mesures.parametrer, cles)

    def _choisis_figer(self) -> list:
        """Les visuels des lignes en surbrillance ; une page vaut ses visuels."""
        cles = []
        for it in self.arbre_figer.selectedItems():
            if it.parent() is None:
                cles += [it.child(k).data(0, Qt.UserRole) for k in range(it.childCount())]
            else:
                cles.append(it.data(0, Qt.UserRole))
        return list(dict.fromkeys(cles))

    def _run_figer(self, func, cles=None):
        self._sauver_carte_si_besoin()
        cles = self._coches_figer() if cles is None else cles
        if not cles:
            # une portée vide vaudrait TOUT le rapport : on ne la lance jamais
            self.journal.info("⚠ Aucun visuel coché : cocher une page ou des visuels.")
            return
        dry = self.chk_figer_dry.isChecked()
        kwargs = dict(
            report_dir=str(self.project.report_dir),
            model_dir=str(self.project.model_dir) if self.project.model_dir else None,
            portee=cles, dry_run=dry)
        if func is figer_mesures.parametrer:
            kwargs.update(self._tables_et_colonnes())
        self._enqueue([(func, kwargs, not dry, {
            figer_mesures.figer: "Figer les mesures",
            figer_mesures.defiger: "Revenir au paramètre",
            figer_mesures.parametrer: "Mettre en paramètre"}[func])])

    def _run_parametrer(self):
        """Sur les lignes surlignées : les cases disent ce qui reste figé, et
        un visuel mis en paramètre ne doit pas l'être."""
        cles = self._choisis_figer()
        if not cles:
            self.journal.info("⚠ Aucune ligne surlignée : cliquer sur les visuels "
                              "(ou une page) à mettre en paramètre, puis relancer.")
            return
        self._run_figer(figer_mesures.parametrer, cles)

    def _tables_et_colonnes(self) -> dict:
        """Les tables paramètre du config, la principale d'abord, et les noms
        de leurs colonnes Indicateur, Calcul et Branche."""
        try:
            config = model_reader.read_config(self.project)
            tables = model_reader.candidate_parameters(self.project)
            principale = model_reader.field_parameter(self.project)
        except AttributeError:         # un projet sans config (les tests)
            return {"tables": None, "colonnes": None}
        fp = config.get("fieldParameter") or {}
        return {"tables": list(dict.fromkeys([principale] + list(tables))) or None,
                "colonnes": (fp.get("kpiColumn") or "Indicateur",
                             fp.get("calcColumn") or "Calcul",
                             fp.get("branchColumn") or "Branche")}

    def _parametres(self):
        """Les tables paramètre lues, pour l'état « mesures » de la liste."""
        if not getattr(self.project, "model_dir", None):
            return None
        try:
            return figer_mesures.parametres_du_modele(
                self.project.model_dir, **self._tables_et_colonnes()) or None
        except OSError:
            return None

    def _build_colors_group(self) -> QGroupBox:
        box = QGroupBox("Couleurs des matrices par ICP")
        grid = QGridLayout(box)

        # L'Excel des indicateurs est défini UNE fois, dans le config
        # (⚙ Réglages). Cet onglet ne fait que le lire :
        # deux champs séparés finissaient par diverger.
        # Présenté en FICHE — libellés grisés, valeurs en clair — plutôt
        # qu'en paragraphe : trois lignes de texte de même couleur se
        # lisaient comme un bloc. Le chemin complet est en infobulle.
        fiche = QGridLayout()
        fiche.setHorizontalSpacing(12)
        fiche.setVerticalSpacing(4)
        self.lbl_td = QLabel("")                  # le fichier
        self.lbl_td_colonnes = QLabel("")         # les colonnes lues
        for r, (cle, valeur) in enumerate((("Excel", self.lbl_td),
                                           ("Colonnes", self.lbl_td_colonnes))):
            k = QLabel(cle)
            k.setStyleSheet(f"color:{TEXT_MUTED};")
            fiche.addWidget(k, r, 0)
            fiche.addWidget(valeur, r, 1)
        self.lbl_td_reglage = QLabel(
            f"<a href='reglages' style='color:{TEXT_MUTED};'>"
            "Se règle dans ⚙ Réglages</a>")
        self.lbl_td_reglage.setTextInteractionFlags(Qt.LinksAccessibleByMouse)
        self.lbl_td_reglage.setToolTip(
            "L'Excel est défini UNE fois, dans le config, cet onglet ne fait\n"
            "que le lire. Cliquer pour aller le régler.")
        self.lbl_td_reglage.linkActivated.connect(
            lambda _lien: self.ouvrir_reglages.emit())
        fiche.addWidget(self.lbl_td_reglage, 2, 1)
        fiche.setColumnStretch(1, 1)
        grid.addLayout(fiche, 0, 0, 1, 3)

        opts = QHBoxLayout()
        self.chk_col_dry = QCheckBox("Aperçu (dry-run)")
        self.chk_col_dry.setChecked(True)
        opts.addWidget(self.chk_col_dry)
        btn_palette = QPushButton("Aperçu && édition des couleurs…")
        btn_palette.setToolTip("Voir chaque ICP avec ses couleurs fond/texte, les\n"
                               "éditer au sélecteur de couleurs, et réécrire l'Excel\n"
                               "(les colonnes manquantes sont créées).")
        btn_palette.clicked.connect(self._open_colors_dialog)
        opts.addWidget(btn_palette)
        btn_td = QPushButton("Éditer les indicateurs…")
        btn_td.setToolTip("Éditer TD_Indicateurs sans ouvrir Excel : cellules,\n"
                          "lignes et colonnes.")
        btn_td.clicked.connect(self._open_indicateurs_dialog)
        opts.addWidget(btn_td)
        opts.addStretch()
        self.btn_colorize = QPushButton("Colorer")
        self.btn_colorize.setToolTip(
            "Donne à chaque colonne d'ICP d'une matrice la couleur de son ICP, "
            "lue dans l'Excel. Une couleur posée à la main sur une autre colonne "
            "reste.\n"
            "Chaque matrice modifiée est copiée dans _backupsPBIdouille\\_propagate_backups\\ "
            "avant écriture. Laisser « Aperçu » coché pour voir le détail sans rien "
            "changer.")
        self.btn_colorize.clicked.connect(self._run_colorize)
        opts.addWidget(self.btn_colorize)
        grid.addLayout(opts, 2, 0, 1, 3)
        return box

    def _td_spec(self) -> dict:
        """Définition de l'Excel des indicateurs, lue dans le config du
        projet — même source que le générateur. Relue à chaque usage :
        une modification enregistrée dans l'onglet Mesures est donc prise
        en compte sans relancer l'app."""
        cfg = {}
        if self.project:
            try:
                cfg = json.loads(
                    self.project.config_json.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                cfg = {}
        return generate_measures.indicateurs_xlsx(
            cfg, self.project.folder if self.project else None)

    def _cible_folders(self) -> list:
        """Dossiers des mesures CIBLES, lus dans le config (kpiMeasureFolders).

        Sert à la propagation pour savoir ce qui est PROPRE à un KPI : une
        mesure de ce dossier ne part pas sur un KPI qui n'a pas la sienne. Le
        dossier est la déclaration la plus fiable — les cibles ne figurent pas
        toujours dans le paramètre de champ."""
        cfg = {}
        if self.project:
            try:
                cfg = json.loads(
                    self.project.config_json.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                cfg = {}
        return [str(s.get("folder")).strip()
                for s in (cfg.get("kpiMeasureFolders") or [])
                if isinstance(s, dict) and str(s.get("folder") or "").strip()]

    # ---- la grille des sources --------------------------------------------

    def _sources_path(self) -> Path:
        """Le fichier LU pour ce rapport : propagation.json, partagé par les
        rapports du dossier (ou, faute de lui, l'ancien fichier propre à ce
        rapport — cf. propagate_cf.groupes_a_lire)."""
        return propagate_cf.groupes_a_lire(self.project.report_dir)

    def _variations_config(self) -> list:
        """[(id, suffixe)] des variations du config : c'est ce qui range une
        mesure hors paramètre de champ (sparkline, CF…) dans sa colonne."""
        return propagate_cf.variations_du_config(
            model_reader.read_config(self.project))

    def _refresh_sources_label(self):
        if not self.project:
            self.lbl_sources.setText("")
            return
        chemin = self._sources_path()
        regles = propagate_cf.lire_regles(chemin)
        self.lbl_sources.setToolTip(str(chemin))
        if not regles:
            self.lbl_sources.setText(
                "Aucune : " + chemin.name + " absent. Ouvrir la grille pour "
                "choisir le gabarit de base : c'est lui qui formate tout le "
                "monde.")
            self.lbl_sources.setStyleSheet(f"color:{YELLOW};")
            return
        grille = propagate_cf.Sources.depuis_regles(regles, self._kpis)
        erreurs, _avert = grille.problemes()
        texte = grille.resume_court()
        texte = texte[:1].upper() + texte[1:] + "."
        # d'où viennent ces règles : le fichier partagé, ou un ancien fichier
        # propre à ce rapport (plusieurs dans le dossier : pas de partage
        # deviné, cf. propagate_cf.migrer_groupes)
        if chemin.name == propagate_cf.GROUPES_FICHIER:
            texte += "\nFichier : propagation.json, partagé par les rapports du dossier."
        else:
            texte += (f"\nFichier : « {chemin.name} », propre à ce rapport, "
                      "enregistrer la grille pour la partager via "
                      "propagation.json.")
        if erreurs:
            texte = "Problème : " + erreurs[0] + "\n" + texte
        self.lbl_sources.setText(texte)
        self.lbl_sources.setStyleSheet(
            f"color:{YELLOW if erreurs else TEXT_DIM};")

    def _analyse(self) -> dict:
        """Ce que la grille doit savoir du modèle et du rapport (colonnes,
        mesures existantes, formatage en place). Un modèle illisible ne ferme
        pas la porte : la grille s'ouvre avec ce qu'elle a."""
        try:
            return propagate_cf.analyser(
                self.project.report_dir,
                entity=model_reader.entity(self.project),
                field_parameter=model_reader.field_parameter(self.project),
                branches=model_reader.branches(self.project),
                variations=self._variations_config(),
                cible_folders=self._cible_folders(),
                kpis=self._kpis or None)
        except (SystemExit, Exception) as e:     # noqa: BLE001 — on informe
            self.journal.info("⚠ Analyse du rapport incomplète : " + str(e))
            return {}

    def _open_sources_dialog(self):
        if not self.project:
            return
        from tabs.dialog_sources import SourcesDialog
        # lu là où il est (partagé, ou ancien fichier de ce rapport), ÉCRIT
        # toujours dans le fichier partagé : enregistrer la grille d'une
        # version la donne à toutes. L'analyse lit le modèle et le rapport :
        # au premier passage, ça peut prendre un moment — on le montre.
        with curseur_attente("Analyse des sources du rapport…"):
            dlg = SourcesDialog(
                propagate_cf.groupes_path(self.project.report_dir),
                self._kpis, self, source=self._sources_path(),
                analyse=self._analyse())
        dlg.exec_() if hasattr(dlg, "exec_") else dlg.exec()
        if dlg.enregistre:
            self.journal.info("Grille des sources enregistrée dans "
                              + propagate_cf.GROUPES_FICHIER + ".")
        self._refresh_sources_label()

    def _refresh_td_label(self):
        """Rappelle, dans l'onglet Rapport, ce que le config a décidé."""
        td = self._td_spec()
        chemin = Path(td["path"])
        existe = chemin.exists()
        self.lbl_td.setText(chemin.name + ("" if existe
                                           else "   ⚠ introuvable"))
        self.lbl_td.setStyleSheet(f"color:{TEXT if existe else YELLOW};")
        self.lbl_td.setToolTip(str(chemin))
        gris = f"color:{TEXT_MUTED};"
        self.lbl_td_colonnes.setText(
            f"<span style='{gris}'>&nbsp;&nbsp;·&nbsp;&nbsp;</span>".join(
                f"<span style='{gris}'>{cle}</span>&nbsp;"
                f"<span style='color:{TEXT};'>{html.escape(str(valeur))}</span>"
                for cle, valeur in (("clé", td["keyColumn"]),
                                    ("fond", td["fillColumn"]),
                                    ("texte", td["textColumn"]))))

    def _open_indicateurs_dialog(self):
        from tabs.dialog_indicateurs import IndicateursDialog
        if not self.project:
            return
        td = self._td_spec()
        if not Path(td["path"]).exists():
            QMessageBox.information(
                self, "Excel des indicateurs",
                f"{Path(td['path']).name} n'existe pas encore : le créer depuis "
                "l'onglet Mesures (⚙ Réglages → Excel des indicateurs → Créer…).")
            return
        try:
            kpis = model_reader.kpis(self.project)
        except Exception:
            kpis = []
        dlg = IndicateursDialog(td["path"], key_col=td["keyColumn"], model_kpis=kpis,
                                project_root=self.project.folder, parent=self)
        dlg.exec_() if hasattr(dlg, "exec_") else dlg.exec()
        self._refresh_td_label()

    def _open_colors_dialog(self):
        from tabs.dialog_couleurs import CouleursDialog
        if not self.project:
            return
        try:
            kpis = model_reader.kpis(self.project)
        except Exception:
            kpis = []
        td = self._td_spec()
        dlg = CouleursDialog(
            td["path"],
            key_col=td["keyColumn"],
            fill_col=td["fillColumn"],
            text_col=td["textColumn"],
            model_kpis=kpis,
            project_root=self.project.folder,
            parent=self,
        )
        dlg.exec_() if hasattr(dlg, "exec_") else dlg.exec()
        self._refresh_td_label()

    # ---- projet ---------------------------------------------------------------

    def set_project(self, project):
        """Repeuple l'onglet pour un nouveau projet (appelé par app.py)."""
        self._sauver_carte_si_besoin()        # les cases de l'ANCIEN projet
        self.project = project
        self._refresh_td_label()

        self._kpis = self._lire_kpis()
        self._fill_checklist(self.lst_branches, model_reader.branches(project), checked=True)
        self._remplir_maitre(garder=False)    # un autre rapport repart du Réel
        self._remplir_pages(garder=False)     # un autre projet : tout le rapport
        self.arbre_figer.clear()              # … et aucune case de l'ancien
        self._remplir_figer()
        # un ancien fichier <rapport>.propagation.json SEUL dans le dossier
        # devient propagation.json, partagé par toutes les versions du rapport
        propagate_cf.migrer_groupes(project.folder, log=self.journal.info)
        self._refresh_sources_label()

        self._set_enabled(project.valid)
        if not project.valid:
            self.journal.info("⚠ Projet invalide : dossiers .Report/.SemanticModel introuvables.")
        self.prechauffer()

    # La grille des sources lit TOUT le modèle et TOUS les visuels. Dans un
    # dossier synchronisé sous antivirus, ouvrir un fichier coûte cher : c'était l'attente
    # à l'ouverture de la grille. propagate_cf.lire_texte garde chaque texte
    # tant que son fichier ne change pas ; on le remplit ici, par bouchées de
    # quelques fichiers, quand l'app n'a rien d'autre à faire — dans le fil
    # principal, entre deux événements : rien ne bloque longtemps, et rien ne
    # lit pendant qu'une écriture se fait.
    PRECHAUFFAGE_DELAI = 400        # ms avant la 1re bouchée
    PRECHAUFFAGE_BOUCHEE = 6        # fichiers par bouchée

    def prechauffer(self):
        """Lance (ou relance) le préchauffage du projet courant ; un
        changement de projet abandonne le précédent."""
        self._prechauffage = getattr(self, "_prechauffage", 0) + 1
        self.prechauffage_fini = False
        p = self.project
        if p is None or not p.valid:
            return
        jeton = self._prechauffage
        try:
            fichiers = (sorted((p.model_dir / "definition" / "tables").glob("*.tmdl"))
                        + sorted(p.report_dir.glob(
                            "definition/pages/*/visuals/*/visual.json")))
        except OSError:
            return
        lus = [0]

        def bouchee():
            if jeton != self._prechauffage:
                return                  # un autre projet depuis : abandon
            debut = lus[0]
            for f in fichiers[debut:debut + self.PRECHAUFFAGE_BOUCHEE]:
                try:
                    propagate_cf.lire_texte(f)
                except OSError:
                    pass                # disparu entre-temps : tant pis
            lus[0] = debut + self.PRECHAUFFAGE_BOUCHEE
            if lus[0] < len(fichiers):
                QTimer.singleShot(10, bouchee)
            else:
                self.prechauffage_fini = True

        QTimer.singleShot(self.PRECHAUFFAGE_DELAI, bouchee)

    def _lire_kpis(self) -> list:
        try:
            return model_reader.kpis(self.project)
        except Exception as e:      # RuntimeError (tmdl absent) ou autre
            self.journal.info("⚠ ICP illisibles : " + str(e))
            return []

    def reload(self):
        """« ↻ Tout recharger » : relit le modèle (KPI, branches), l'Excel des
        indicateurs et la grille des sources, sans défaire les choix en cours
        (cf. refresh_model)."""
        if not self.project:
            return
        self.refresh_model()
        self._refresh_td_label()
        self._refresh_sources_label()
        self._remplir_pages()                 # le choix reste, s'il existe encore
        self._remplir_figer()

    # ---- la portée ------------------------------------------------------------

    TOUT_LE_RAPPORT = "Tout le rapport"
    TOUTE_LA_PAGE = "Toute la page"

    def _remplir_pages(self, garder=True):
        """Les pages du rapport, dans son ordre. `garder` : la page et le
        visuel choisis le restent s'ils existent encore."""
        page_avant = self.cmb_page.currentData() if garder else None
        visuel_avant = self.cmb_visuel.currentData() if garder else None
        self.cmb_page.blockSignals(True)
        self.cmb_page.clear()
        self.cmb_page.addItem(self.TOUT_LE_RAPPORT, None)
        if self.project and self.project.valid:
            try:
                for pg in report_reader.pages(self.project.report_dir):
                    self.cmb_page.addItem(pg["display"], pg["id"])
            except OSError:
                pass
        i = self.cmb_page.findData(page_avant) if page_avant else 0
        self.cmb_page.setCurrentIndex(max(i, 0))
        self.cmb_page.blockSignals(False)
        self._on_page_portee()
        if visuel_avant:
            j = self.cmb_visuel.findData(visuel_avant)
            if j >= 0:
                self.cmb_visuel.setCurrentIndex(j)

    @staticmethod
    def libelle_visuel(v) -> str:
        """Son titre s'il en a un, sinon son type et le premier champ qu'il
        utilise (un segment sans titre se reconnaît à son champ) ; « masqué »
        se voit."""
        genre = v.get("type") or "visuel"
        if v.get("title"):
            nom = f"{v['title']}  ({genre})"
        else:
            champs = v.get("fields") or []
            champ = champs[0].split(".", 1)[-1] if champs else ""
            nom = f"{genre} : {champ}" if champ else genre
        return nom + ("  [masqué]" if v.get("hidden") else "")

    def _on_page_portee(self, *_):
        """La page choisie donne la liste de ses visuels, dans l'ordre de
        lecture (de haut en bas, puis de gauche à droite)."""
        page = self.cmb_page.currentData()
        self.cmb_visuel.clear()
        self.cmb_visuel.addItem(self.TOUTE_LA_PAGE, None)
        if page and self.project:
            try:
                vis = report_reader.visuals(self.project.report_dir, page)
            except OSError:
                vis = []
            vis = sorted((v for v in vis if not v.get("is_group")),
                         key=lambda v: (round(v.get("y", 0)), round(v.get("x", 0))))
            # deux visuels de même nom (deux cartes sans titre) : le
            # dossier les départage
            libelles = [self.libelle_visuel(v) for v in vis]
            for v, lib in zip(vis, libelles):
                if libelles.count(lib) > 1:
                    lib += f"  · {v['id'][:8]}"
                self.cmb_visuel.addItem(lib, v["id"])
        self.cmb_visuel.setEnabled(bool(page))

    def portee(self):
        """Ce que la propagation doit traiter : None (tout le rapport), une
        page, ou un visuel « page/visuel » (cf. propagate_cf.dans_portee)."""
        page = self.cmb_page.currentData()
        if not page:
            return None
        visuel = self.cmb_visuel.currentData()
        return [f"{page}/{visuel}" if visuel else page]

    def portee_en_mots(self) -> str:
        page = self.cmb_page.currentData()
        if not page:
            return "tout le rapport"
        if self.cmb_visuel.currentData():
            return (f"le visuel {self.cmb_visuel.currentText()} de la page "
                    f"« {self.cmb_page.currentText()} »")
        return f"la page « {self.cmb_page.currentText()} »"

    def refresh_model(self):
        """Relit KPI et branches APRÈS une génération, sans défaire les choix
        en cours : les branches déjà décochées le restent, les nouvelles
        arrivent cochées. Un KPI tout neuf suit la base de la grille — rien à
        faire pour qu'il reçoive le formatage.

        Sans ça, il fallait recharger le rapport à la main pour qu'un KPI
        fraîchement généré soit connu de l'onglet."""
        if not self.project:
            return
        kpis = self._lire_kpis()
        nouveaux = [k for k in kpis if k not in self._kpis]
        self._kpis = kpis

        branches = model_reader.branches(self.project)
        b_avant = set(self._checked(self.lst_branches))
        b_connus = {self.lst_branches.item(i).text()
                    for i in range(self.lst_branches.count())}
        self._fill_checklist(self.lst_branches, branches, checked=True)
        for i in range(self.lst_branches.count()):
            it = self.lst_branches.item(i)
            if it.text() in b_connus and it.text() not in b_avant:
                it.setCheckState(Qt.Unchecked)
        self._remplir_maitre()

        if nouveaux:
            self.journal.info(
                "Liste des ICP rafraîchie, nouveau(x) : " + ", ".join(nouveaux)
                + " (ils suivent la base de la grille des sources).")
        self._refresh_sources_label()

    def _remplir_maitre(self, garder=True):
        """Le Réel, puis les branches du config. Le choix en cours reste s'il
        existe encore."""
        avant = self.cmb_maitre.currentData() if garder else ""
        self.cmb_maitre.blockSignals(True)
        self.cmb_maitre.clear()
        self.cmb_maitre.addItem("Réel", "")
        for b in model_reader.branches(self.project) if self.project else ():
            self.cmb_maitre.addItem(b, b)
        i = self.cmb_maitre.findData(avant or "")
        self.cmb_maitre.setCurrentIndex(max(i, 0))
        self.cmb_maitre.blockSignals(False)

    # ---- helpers listes cochables --------------------------------------------

    @staticmethod
    def _fill_checklist(widget, items, checked=True):
        widget.clear()
        for it in items:
            item = QListWidgetItem(it)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if checked else Qt.Unchecked)
            widget.addItem(item)

    @staticmethod
    def _checked(widget):
        return [widget.item(i).text() for i in range(widget.count())
                if widget.item(i).checkState() == Qt.Checked]

    def _propagate_step(self):
        # UN seul step, quelle que soit la grille : la file lance chaque step
        # dans son propre ToolRunner, donc N steps ne pourraient pas partager
        # une sauvegarde — et une erreur à la 2e source laisserait la 1re
        # écrite. Un seul appel = une confirmation, une sauvegarde, tout ou
        # rien à la validation.
        dry = self.chk_prop_dry.isChecked()
        kwargs = dict(
            report_dir=str(self.project.report_dir),
            regles_json=str(self._sources_path()),
            branches=self._checked(self.lst_branches),
            toutes_branches=model_reader.branches(self.project),
            variations=self._variations_config(),
            entity=model_reader.entity(self.project),
            field_parameter=model_reader.field_parameter(self.project),
            dry_run=dry,
            verbose=self.chk_prop_verbose.isChecked(),
            cible_folders=self._cible_folders(),
            portee=self.portee(),
            kpis=self._lire_kpis() or None,      # relus : le modèle a pu changer
            maitre=self.cmb_maitre.currentData() or "",
        )
        return (propagate_cf.propagate_regles, kwargs, not dry,
                "Propagation des attributs")

    def _branches_step(self):
        dry = self.chk_prop_dry.isChecked()
        kwargs = dict(
            report_dir=str(self.project.report_dir),
            branches=self._checked(self.lst_branches),
            entity=model_reader.entity(self.project),
            field_parameter=model_reader.field_parameter(self.project),
            dry_run=dry,
            verbose=self.chk_prop_verbose.isChecked(),
            cible_folders=self._cible_folders(),
            portee=self.portee(),
            kpis=self._lire_kpis() or None,      # relus : le modèle a pu changer
            maitre=self.cmb_maitre.currentData() or "",
        )
        return (propagate_cf.propagate_branches, kwargs, not dry,
                "Propagation vers les branches")

    def _colorize_step(self):
        dry = self.chk_col_dry.isChecked()
        td = self._td_spec()          # relu au moment de l'exécution
        kwargs = dict(
            report_dir=str(self.project.report_dir),
            model_dir=str(self.project.model_dir),
            xlsx=td["path"],
            key_col=td["keyColumn"],
            fill_col=td["fillColumn"],
            text_col=td["textColumn"],
            entity=model_reader.entity(self.project),
            dry_run=dry,
        )
        return (color_matrix_by_kpi.colorize, kwargs, not dry, "Couleurs des matrices")

    # ---- lancement (file d'attente d'étapes) ---------------------------------

    def _sources_pretes(self) -> bool:
        """La grille dit-elle quelque chose ? Sinon, pas de propagation : on
        ne choisit pas de gabarit à la place de l'usager."""
        if propagate_cf.lire_regles(self._sources_path()):
            return True
        self.journal.info("⚠ Aucune source de formatage : ouvrir « Grille des "
                          "sources… » et choisir au moins le gabarit de base.")
        return False

    def _run_propagate(self):
        if self._sources_pretes():
            self._enqueue([self._propagate_step()])

    def _run_branches(self):
        if not self._checked(self.lst_branches) and not self.cmb_maitre.currentData():
            self.journal.info("⚠ Aucune branche cochée : cocher au moins une "
                              "branche (YTD, par exemple) à remplir.")
            return
        self._enqueue([self._branches_step()])

    def _run_colorize(self):
        self._enqueue([self._colorize_step()])

    def _run_chain(self):
        if self._sources_pretes():
            self._enqueue([self._propagate_step(), self._colorize_step()])

    def _enqueue(self, steps):
        if self._runner is not None:
            return  # un run à la fois
        writes = any(w for _, _, w, _ in steps)
        propage = any(f in (propagate_cf.propagate_regles,
                            propagate_cf.propagate_branches) and w
                      for f, _, w, _ in steps)
        if writes and not self._confirm_write(bool(propage and self.portee())):
            return
        self._queue = list(steps)
        self._failed = False
        self._set_busy(True)
        self._start_next()

    def _start_next(self):
        if self._failed or not self._queue:
            self._queue = []
            self._runner = None
            self._set_busy(False)
            return
        func, kwargs, writes, title = self._queue.pop(0)
        self.journal.lancement(title, apercu=not writes)
        r = ToolRunner(func, titre_attente=title, **kwargs)
        r.line.connect(self._log)
        r.fail.connect(self._on_fail)
        r.finished.connect(self._on_step_finished)
        self._runner = r
        r.start()

    def _confirm_write(self, bornee=False) -> bool:
        portee = (f"La propagation ne touchera que {self.portee_en_mots()}.\n\n"
                  if bornee else "")
        return QMessageBox.question(
            self, "Confirmer l'écriture",
            "Des fichiers du rapport vont être modifiés.\n\n" + portee
            + "Continuer ?",
            QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel,
        ) == QMessageBox.Yes

    def _log(self, line):
        self.journal.ligne(line)

    def _on_fail(self, msg):
        self._failed = True
        self.journal.erreur(msg)

    def _on_step_finished(self):
        # une étape = un run : sa durée est ce qui dit si elle a travaillé, et
        # dans une chaîne « propager puis colorer » on veut les deux séparément
        self._runner = None
        self.journal.fin(echec=self._failed)
        self._remplir_figer()         # figer change l'état des visuels
        if self._failed or not self._queue:
            self._queue = []
            self._set_busy(False)
        else:
            self._start_next()

    # ---- état des boutons -----------------------------------------------------

    def _set_busy(self, busy):
        self._busy = busy
        for b in self._action_buttons:
            b.setEnabled(not busy and bool(self.project and self.project.valid))

    def _set_enabled(self, enabled):
        for b in self._action_buttons:
            b.setEnabled(enabled)
