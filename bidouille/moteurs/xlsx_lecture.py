# -*- coding: utf-8 -*-
"""Lecture d'un classeur Excel qui RELÂCHE toujours le fichier.

openpyxl en mode `read_only` ne charge pas le classeur en mémoire : il garde
le .xlsx OUVERT et y lit à la demande. Tant que `close()` n'a pas été appelé,
le fichier reste tenu par le processus — et sous Windows, enregistrer depuis
Excel revient à écrire un temporaire puis à le SUBSTITUER au fichier, ce qu'un
handle ouvert fait échouer. D'où le « je ne peux plus enregistrer
TD_Indicateurs ».

Le symptôme était intermittent, et c'est le plus traître : les objets openpyxl
se référencent en cycle (classeur ↔ feuille), donc le compteur de références
ne les libère pas. Il faut attendre un passage du ramasse-miettes, qui arrive
quand il arrive — parfois tout de suite, parfois bien après. Le verrou
semblait donc aléatoire alors qu'il était systématique.

Une seule porte d'entrée ici, avec un `finally` : on ne peut plus oublier de
refermer, ni sur le chemin normal ni sur une erreur en cours de lecture.

Et comme la lecture se fait sur un INSTANTANÉ copié dans le temporaire, le
temps pendant lequel on touche au classeur de l'usager tombe à une copie
d'octets : on peut garder Excel ouvert dessus et l'enregistrer sans se cogner
à l'outil. Les appelants, eux, ne gardent RIEN en cache ici — c'est à la
couche UI de décider quand relire (au démarrage, puis à chaque exécution).
"""

from __future__ import annotations

import os
import re
import shutil
import tempfile
from copy import copy
from pathlib import Path


def lire_lignes(xlsx, sheet=None, max_rows=None) -> list:
    """Lignes d'une feuille (tuples de valeurs), fichier RENDU au retour.

    `sheet` : nom de la feuille, None pour la première.
    `max_rows` : s'arrêter après N lignes (l'en-tête seul, par exemple) —
    inutile de streamer tout un classeur pour lire sa première ligne.

    On lit un INSTANTANÉ : le classeur est copié dans le dossier temporaire,
    puis c'est la copie qu'openpyxl analyse. La fenêtre pendant laquelle on
    touche au fichier de l'usager se réduit ainsi à une copie d'octets
    (quelques millisecondes) au lieu de toute la durée de l'analyse XML — et
    Excel peut enregistrer par-dessus sans se heurter à nous. Le classeur fait
    quelques dizaines de Ko : la copie ne coûte rien.

    Lève ImportError si openpyxl manque : les appelants retombent alors sur
    pandas, qui, lui, referme tout seul."""
    import openpyxl

    source = Path(xlsx)
    dossier = tempfile.mkdtemp(prefix="pbidouille_xlsx_",
                               dir=os.environ.get("PBIDOUILLE_TEMP_EXCEL") or None)
    copie = Path(dossier) / source.name
    try:
        shutil.copy2(source, copie)          # seul moment où l'on tient l'original
        wb = openpyxl.load_workbook(copie, read_only=True, data_only=True)
        try:
            ws = wb[sheet] if sheet else wb.worksheets[0]
            return list(ws.iter_rows(max_row=max_rows, values_only=True))
        finally:
            wb.close()
    finally:
        shutil.rmtree(dossier, ignore_errors=True)


def valeur_cellule(texte: str):
    """Ce qu'on écrit dans une cellule : un nombre s'il en a la forme, sinon le
    texte tel quel (du DAX, par exemple). Vide : rien."""
    t = (texte or "").strip()
    if not t:
        return None
    if re.fullmatch(r"[+-]?\d+", t):
        return int(t)
    if re.fullmatch(r"[+-]?\d+\.\d+", t):
        return float(t)
    return t


def _entetes(ws) -> dict:
    """{en-tête en minuscules : numéro de colonne} de la 1re ligne."""
    out = {}
    for c in range(1, ws.max_column + 1):
        h = ws.cell(row=1, column=c).value
        if h is not None and str(h).strip():
            out[str(h).strip().lower()] = c
    return out


def substituer(wb, source, avant_ecriture) -> None:
    """Écrit le classeur à côté, puis le substitue d'un coup : un Excel ouvert
    fait échouer la substitution (PermissionError) sans rien abîmer.
    `avant_ecriture(chemin)` est appelé entre les deux, pour la sauvegarde.
    Pour qui modifie un classeur déjà ouvert avec openpyxl (l'éditeur des
    couleurs) ; ajouter_colonne et ecrire_cellule s'en servent aussi."""
    with tempfile.NamedTemporaryFile(dir=source.parent, prefix="~pbidouille_",
                                     suffix=source.suffix, delete=False) as fichier:
        temp = Path(fichier.name)
    try:
        wb.save(temp)
        if avant_ecriture:
            avant_ecriture(source)
        os.replace(temp, source)
    finally:
        if temp.exists():
            temp.unlink()


def ajouter_colonne(xlsx, cle, nom, valeurs=None, avant_ecriture=None) -> int:
    """Ajoute la colonne `nom` à la 1re feuille ; `valeurs` : {clé : valeur}.
    Rend le nombre de cellules remplies.

    Un tableau Excel qui finit juste avant la colonne est agrandi : sans cela
    la colonne resterait à côté du tableau, invisible pour ce qui le lit.
    `avant_ecriture(chemin)` est appelé juste avant, pour la sauvegarde."""
    import openpyxl
    from openpyxl.utils import get_column_letter as lettre, range_boundaries
    from openpyxl.worksheet.table import TableColumn

    source = Path(xlsx)
    valeurs = valeurs or {}
    wb = openpyxl.load_workbook(source)       # sans data_only : garde les formules
    try:
        ws = wb.worksheets[0]
        entetes = _entetes(ws)
        if cle.lower() not in entetes:
            raise ValueError(f"Colonne clé « {cle} » absente de {source.name}.")
        if nom.lower() in entetes:
            raise ValueError(f"La colonne « {nom} » existe déjà dans {source.name}.")
        derniere = max(entetes.values())
        col, col_cle = derniere + 1, entetes[cle.lower()]

        def poser(ligne, valeur):
            cellule = ws.cell(row=ligne, column=col, value=valeur)
            cellule._style = copy(ws.cell(row=ligne, column=derniere)._style)

        poser(1, nom)
        n = 0
        for r in range(2, ws.max_row + 1):
            k = ws.cell(row=r, column=col_cle).value
            v = valeurs.get(str(k).strip()) if k is not None else None
            if v is not None:
                poser(r, v)
                n += 1

        for t in ws.tables.values():
            c1, l1, c2, l2 = range_boundaries(t.ref)
            if l1 == 1 and c2 == derniere:
                t.ref = f"{lettre(c1)}{l1}:{lettre(col)}{l2}"
                if t.autoFilter is not None:
                    t.autoFilter.ref = t.ref
                t.tableColumns.append(
                    TableColumn(id=max(x.id for x in t.tableColumns) + 1, name=nom))
        substituer(wb, source, avant_ecriture)
    finally:
        wb.close()
    return n


def ecrire_cellule(xlsx, cle, kpi, colonne, valeur, avant_ecriture=None) -> None:
    """Écrit la valeur d'un KPI dans une colonne existante."""
    import openpyxl

    source = Path(xlsx)
    wb = openpyxl.load_workbook(source)
    try:
        ws = wb.worksheets[0]
        entetes = _entetes(ws)
        for nom in (cle, colonne):
            if nom.lower() not in entetes:
                raise ValueError(f"Colonne « {nom} » absente de {source.name}.")
        col_cle, col = entetes[cle.lower()], entetes[colonne.lower()]
        for r in range(2, ws.max_row + 1):
            k = ws.cell(row=r, column=col_cle).value
            if k is not None and str(k).strip() == kpi:
                # pas value= : openpyxl y ignore None, et la cellule resterait pleine
                ws.cell(row=r, column=col).value = valeur
                break
        else:
            raise ValueError(f"« {kpi} » n'a pas de ligne dans {source.name}.")
        substituer(wb, source, avant_ecriture)
    finally:
        wb.close()


# ---- le tableau entier : l'éditeur de TD_Indicateurs ------------------------

def _rempli(v) -> bool:
    return v is not None and str(v).strip() != ""


def _zone(ws):
    """(tableau Excel ou None, dernière colonne, dernière ligne) de la zone
    qu'occupe le tableau de la 1re feuille : celui qui part de A1, sinon
    toute la partie utilisée de la feuille.

    La zone d'un tableau s'étend aux colonnes COLLÉES à sa droite qui ont un
    en-tête, et aux lignes collées sous lui qui ont une valeur : l'éditeur des
    couleurs, comme openpyxl en général, ajoute ses colonnes à la suite de la
    feuille sans agrandir le tableau, et le reste de l'outil lit la feuille
    entière. Ce qui est séparé du tableau par une colonne ou une ligne vide
    reste dehors, et ecrire_tableau ne l'écrase jamais."""
    from openpyxl.utils import range_boundaries

    for t in ws.tables.values():
        c1, l1, c2, l2 = range_boundaries(t.ref)
        if (c1, l1) == (1, 1):
            while _rempli(ws.cell(1, c2 + 1).value):
                c2 += 1
            while any(_rempli(ws.cell(l2 + 1, c).value) for c in range(1, c2 + 1)):
                l2 += 1
            return t, c2, l2
    return None, ws.max_column, ws.max_row


def lire_tableau(xlsx) -> tuple:
    """(en-têtes, lignes) de la 1re feuille, lus sur un instantané : les
    formules restent des formules (« =A2*2 »), pour être réécrites telles
    quelles. Les lignes entièrement vides sont omises."""
    import openpyxl

    source = Path(xlsx)
    dossier = tempfile.mkdtemp(prefix="pbidouille_xlsx_",
                               dir=os.environ.get("PBIDOUILLE_TEMP_EXCEL") or None)
    copie = Path(dossier) / source.name
    try:
        shutil.copy2(source, copie)
        wb = openpyxl.load_workbook(copie)
        try:
            ws = wb.worksheets[0]
            _t, nc, nl = _zone(ws)
            entetes = ["" if ws.cell(1, c).value is None else str(ws.cell(1, c).value)
                       for c in range(1, nc + 1)]
            while entetes and not entetes[-1].strip():
                entetes.pop()
            lignes = []
            for r in range(2, nl + 1):
                ligne = [ws.cell(r, c).value for c in range(1, len(entetes) + 1)]
                if any(v is not None and str(v).strip() for v in ligne):
                    lignes.append(ligne)
            return entetes, lignes
        finally:
            wb.close()
    finally:
        shutil.rmtree(dossier, ignore_errors=True)


def ecrire_tableau(xlsx, entetes, lignes, avant_ecriture=None) -> None:
    """Remplace le contenu du tableau de la 1re feuille par `entetes` et
    `lignes` (listes de valeurs, None = vide), et ajuste le tableau Excel
    (zone, colonnes, filtre) pour que Power BI lise exactement ça.

    Chaque colonne garde le style de sa cellule d'en-tête et de sa 1re ligne ;
    une colonne neuve prend celui de la dernière. Ce qui est hors du tableau
    n'est pas touché, et une zone qui grandirait par-dessus des cellules
    remplies hors du tableau est refusée (ValueError) plutôt que de les
    écraser. Les en-têtes doivent être uniques et non vides : un tableau Excel
    l'exige."""
    import openpyxl
    from openpyxl.utils import get_column_letter as lettre
    from openpyxl.worksheet.table import TableColumn

    entetes = [str(h).strip() for h in entetes]
    if not entetes or any(not h for h in entetes):
        raise ValueError("Chaque colonne doit avoir un nom.")
    vus = set()
    for h in entetes:
        if h.casefold() in vus:
            raise ValueError(f"La colonne « {h} » apparaît deux fois.")
        vus.add(h.casefold())

    source = Path(xlsx)
    wb = openpyxl.load_workbook(source)       # sans data_only : garde les formules
    try:
        ws = wb.worksheets[0]
        table, nc, nl = _zone(ws)
        nc_neuf, nl_neuf = len(entetes), 1 + max(len(lignes), 1)
        if table is not None:
            for r in range(1, max(nl, nl_neuf) + 1):
                for c in range(1, max(nc, nc_neuf) + 1):
                    hors = r > nl or c > nc
                    dedans = r <= nl_neuf and c <= nc_neuf
                    if hors and dedans and ws.cell(r, c).value not in (None, ""):
                        raise ValueError(
                            f"La cellule {lettre(c)}{r}, hors du tableau, serait "
                            f"écrasée : la déplacer dans {source.name} d'abord.")
        styles = {}
        for c in range(1, nc_neuf + 1):
            modele = min(c, max(nc, 1))
            styles[c] = (copy(ws.cell(1, modele)._style), copy(ws.cell(2, modele)._style))
        largeurs = {c: ws.column_dimensions[lettre(min(c, max(nc, 1)))].width
                    for c in range(nc + 1, nc_neuf + 1)}
        for r in range(1, max(nl, nl_neuf) + 1):
            for c in range(1, max(nc, nc_neuf) + 1):
                ws.cell(r, c).value = None
        for c, h in enumerate(entetes, 1):
            cellule = ws.cell(1, c)
            cellule.value = h
            cellule._style = copy(styles[c][0])
        for r, ligne in enumerate(lignes, 2):
            for c in range(1, nc_neuf + 1):
                cellule = ws.cell(r, c)
                cellule.value = ligne[c - 1] if c - 1 < len(ligne) else None
                if r > nl or c > nc:
                    cellule._style = copy(styles[c][1])
        for c, w in largeurs.items():
            if w:
                ws.column_dimensions[lettre(c)].width = w
        if table is not None:
            table.ref = f"A1:{lettre(nc_neuf)}{nl_neuf}"
            if table.autoFilter is not None:
                table.autoFilter.ref = table.ref
            table.tableColumns = [TableColumn(id=i, name=h) for i, h in enumerate(entetes, 1)]
        substituer(wb, source, avant_ecriture)
    finally:
        wb.close()
