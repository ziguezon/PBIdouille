# -*- coding: utf-8 -*-
"""Figer les mesures d'un visuel : remplacer un paramètre de champ par les
mesures qu'il montre, et revenir en arrière.

Monter un visuel avec un paramètre de champ va vite. Mais un clic dans ce visuel
filtre le PARAMÈTRE, donc la liste des mesures de tous les visuels qui s'en
servent : il ne reste plus qu'un ICP partout. Un visuel qui porte les vraies
mesures, lui, filtre les autres normalement.

Dans le fichier d'un visuel (PBIR), un puits de champs porte la liste des champs
affichés (`projections`) et, s'il y a lieu, les paramètres qui la remplissent
(`fieldParameters` : quel paramètre, à partir de quel rang, sur combien de
champs). Les mesures affichées y sont donc DÉJÀ, telles que Desktop les a
enregistrées. Figer, c'est :

  · retirer le paramètre, en gardant ses mesures, dans le même ordre et sous
    les mêmes noms (le formatage par mesure reste donc en place) ;
  · retirer les filtres du visuel sur la table de ce paramètre, devenus inutiles ;
  · garder ce qui a été retiré dans une ANNOTATION du visuel. Le format PBIR la
    prévoit pour cet usage : elle suit le visuel (copie, autre page) et le
    retour n'a besoin d'aucun autre fichier.

Revenir au paramètre remet ce que l'annotation a gardé. Le formatage fait entre
les deux reste, et les champs ajoutés à la main aussi.

Un paramètre qui choisit des COLONNES (un axe de dates, par exemple) n'est pas
touché : seuls les paramètres de mesures sont figés.
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import backup_restore as br
import generate_measures as gm
import propagate_cf as pc

ANNOTATION = "PBIdouille.figer"
PARAMETRE, FIGE, MIXTE = "parametre", "fige", "mixte"


# ---- lecture d'un visuel -----------------------------------------------------

def _roles(data) -> dict:
    etat = ((data.get("visual") or {}).get("query") or {}).get("queryState")
    return etat if isinstance(etat, dict) else {}


def _entite(expr):
    """La table d'un champ {Column|Measure: …}, ou None."""
    for genre in ("Column", "Measure"):
        c = (expr or {}).get(genre)
        if isinstance(c, dict):
            return ((c.get("Expression") or {}).get("SourceRef") or {}).get("Entity")
    return None


def _table_parametre(fp):
    return _entite(fp.get("parameterExpr"))


def _tranche(role, fp) -> list:
    """Les champs que ce paramètre remplit dans ce puits."""
    i, n = fp.get("index"), fp.get("length")
    if not isinstance(i, (int, float)) or not isinstance(n, (int, float)):
        return []
    return list(role.get("projections") or [])[int(i):int(i) + int(n)]


def _de_mesures(role, fp) -> bool:
    champs = _tranche(role, fp)
    return bool(champs) and all("Measure" in (p.get("field") or {}) for p in champs)


def _nom_mesure(projection) -> str:
    return ((projection.get("field") or {}).get("Measure") or {}).get("Property") or ""


def _lire_annotation(data):
    for a in data.get("annotations") or ():
        if a.get("name") == ANNOTATION:
            try:
                v = json.loads(a.get("value") or "")
            except ValueError:
                return None
            return v if isinstance(v, dict) and isinstance(v.get("roles"), dict) else None
    return None


def _ecrire_annotation(data, valeur) -> None:
    reste = [a for a in data.get("annotations") or () if a.get("name") != ANNOTATION]
    if valeur:
        reste.append({"name": ANNOTATION,
                      "value": json.dumps(valeur, ensure_ascii=False)})
    if reste:
        data["annotations"] = reste
    else:
        data.pop("annotations", None)


def inventaire(report_dir) -> list:
    """Les visuels concernés, page par page : ceux qui portent un paramètre de
    mesures, et ceux qui sont figés.
    [{cle, page, nom, etat, tables, mesures}]"""
    out = []
    for vj in pc.visuels_de_la_portee(report_dir, None):
        try:
            data = json.loads(pc.lire_texte(vj))
        except (OSError, ValueError):
            continue
        tables, mesures = [], []
        for role in _roles(data).values():
            for fp in role.get("fieldParameters") or ():
                if _de_mesures(role, fp):
                    tables.append(_table_parametre(fp))
                    mesures += [_nom_mesure(p) for p in _tranche(role, fp)]
        memo = _lire_annotation(data)
        figees = [_table_parametre(s["parametre"])
                  for segs in (memo or {}).get("roles", {}).values() for s in segs]
        if not tables and not figees:
            continue
        if figees:
            mesures += [p for segs in memo["roles"].values()
                        for s in segs for p in map(_nom_mesure, s["projections"])]
        page = vj.parents[2].name
        out.append({
            "cle": pc.cle_visuel(vj), "page": page,
            "nom": pc._nom_visuel(report_dir, page, vj.parent.name),
            "etat": MIXTE if tables and figees else FIGE if figees else PARAMETRE,
            "tables": list(dict.fromkeys(t for t in tables + figees if t)),
            "mesures": list(dict.fromkeys(mesures))})
    return out


# ---- la CARTE : ce qu'on veut figer ---------------------------------------------
#
# figer.json, à côté des .pbip, partagé par les versions d'un même rapport
# (comme propagation.json, mais à part : la grille des sources réécrit le sien
# en entier).
#
#   {"version": 1,
#    "pages":   {"<page>":          {"nom": "Sommaire", "figer": true}},
#    "visuels": {"<page>/<visuel>": {"nom": "…",        "figer": false}}}
#
# Le visuel l'emporte sur sa page. Une page cochée couvre donc aussi les
# visuels qu'on y ajoutera. Les noms ne servent qu'à relire le fichier.

CARTE_FICHIER = "figer.json"


class CarteIllisible(Exception):
    """figer.json existe mais ne se lit pas : ne pas l'écraser."""


def carte_path(report_dir) -> Path:
    return Path(report_dir).parent / CARTE_FICHIER


def lire_carte(report_dir) -> dict:
    """La carte du dossier ; vide si le fichier n'existe pas. Lève
    CarteIllisible s'il est abîmé."""
    vide = {"version": 1, "pages": {}, "visuels": {}}
    chemin = carte_path(report_dir)
    if not chemin.exists():
        return vide
    try:
        d = json.loads(chemin.read_text(encoding="utf-8-sig"))
        blocs = {k: d.get(k, {}) for k in ("pages", "visuels")}
        if not all(isinstance(x, dict) and isinstance(x.get("figer"), bool)
                   for b in blocs.values() for x in b.values()):
            raise ValueError("contenu inattendu")
    except (OSError, ValueError, AttributeError) as e:
        raise CarteIllisible(f"{CARTE_FICHIER} ne se lit pas ({e})") from e
    return {**vide, **blocs}


def ecrire_carte(report_dir, carte) -> None:
    carte_path(report_dir).write_text(
        json.dumps(carte, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def dans_carte(carte, cle) -> bool:
    """Ce visuel (« page/visuel ») est-il à figer ?"""
    regle = carte["visuels"].get(cle) or carte["pages"].get(cle.partition("/")[0])
    return bool(regle and regle["figer"])


def noter_carte(carte, page, nom_page, coches) -> None:
    """Met à jour la carte d'une page d'après ses cases :
    coches = {« page/visuel »: (nom, coché ?)}.

    Tout est coché : la page entière, visuels à venir compris. Rien : la page
    sort de la carte. Entre les deux, la page garde sa règle et seuls les
    visuels qui s'en écartent sont notés. Un visuel absent de CE rapport
    (une autre version du même dossier) n'est pas touché."""
    etats = [oui for _nom, oui in coches.values()]
    if not etats:
        return
    if all(etats):
        carte["pages"][page] = {"nom": nom_page, "figer": True}
    elif not any(etats):
        carte["pages"].pop(page, None)
    defaut = bool((carte["pages"].get(page) or {}).get("figer"))
    for cle, (nom, oui) in coches.items():
        if oui == defaut:
            carte["visuels"].pop(cle, None)
        else:
            carte["visuels"][cle] = {"nom": nom, "figer": oui}


# ---- ce que le modèle sait -----------------------------------------------------

COLONNE_SOURCE = re.compile(
    r"^\tcolumn\s+(?:'((?:[^']|'')+)'|([^\s=]+)).*?(?=^\tcolumn|^\tpartition|\Z)",
    re.M | re.S)
RANGEE = re.compile(
    r"NAMEOF\((?P<ref>.*?)\)\s*,\s*\d+(?P<reste>(?:\s*,\s*\"(?:[^\"]|\"\")*\")*)\s*\)")
CHAINE = re.compile(r'"((?:[^"]|"")*)"')


def _table_tmdl(model_dir, table):
    """Le texte de la table `table`, ou None. Son nom fait foi, pas son fichier."""
    for f in sorted((Path(model_dir) / "definition" / "tables").glob("*.tmdl")):
        texte = f.read_text(encoding="utf-8-sig")
        nom = gm._first_group(gm.TABLE_NAME_RE.search(texte)) or f.stem
        if nom.casefold() == str(table).casefold():
            return texte
    return None


def _rangees(model_dir, table):
    """[(mesure, {colonne: valeur})] d'une table paramètre, ou None si on ne
    sait pas la lire."""
    texte = _table_tmdl(model_dir, table)
    if texte is None:
        return None
    noms = {}                      # rang de la valeur -> nom de colonne
    for m in COLONNE_SOURCE.finditer(texte):
        src = re.search(r"sourceColumn:\s*\[Value(\d+)\]", m.group(0))
        if src:
            noms[int(src.group(1))] = (m.group(1) or "").replace("''", "'") or m.group(2)
    out = []
    for m in RANGEE.finditer(texte):
        ref = m.group("ref")
        mesure = ref[ref.find("[") + 1:ref.rfind("]")].replace("]]", "]")
        valeurs = [v.replace('""', '"') for v in CHAINE.findall(m.group("reste"))]
        out.append((mesure, {noms[4 + i]: v for i, v in enumerate(valeurs)
                             if 4 + i in noms}))
    return out or None


def _tri_filtre(filtre, table):
    """(colonne, valeurs, garde ?) d'un filtre « est / n'est pas dans » sur
    `table` ; None s'il ne choisit rien ; False si on ne sait pas le lire."""
    if _entite(filtre.get("field")) != table or not filtre.get("filter"):
        return None
    col = (filtre["field"].get("Column") or {}).get("Property")
    ou = filtre["filter"].get("Where") or []
    if not col or len(ou) != 1:
        return False
    cond, garde = ou[0].get("Condition") or {}, True
    if "Not" in cond:
        cond, garde = cond["Not"].get("Expression") or {}, False
    try:
        valeurs = {v[0]["Literal"]["Value"][1:-1].replace("''", "'")
                   for v in cond["In"]["Values"]}
    except (KeyError, IndexError, TypeError):
        return False
    return col, valeurs, garde


def _attendues(model_dir, table, filtres):
    """Les mesures que `table` donne avec ces filtres, ou None si incalculable."""
    rangees = _rangees(model_dir, table)
    if rangees is None:
        return None
    for f in filtres:
        tri = _tri_filtre(f, table)
        if tri is None:
            continue
        if tri is False:
            return None
        col, valeurs, garde = tri
        if not all(col in c for _m, c in rangees):
            return None
        rangees = [(m, c) for m, c in rangees if (c[col] in valeurs) == garde]
    return {m for m, _c in rangees}


def _dax_mesures(model_dir) -> dict:
    """{mesure: son bloc TMDL} de tout le modèle."""
    out = {}
    for f in sorted((Path(model_dir) / "definition" / "tables").glob("*.tmdl")):
        for genre, bloc in gm.split_members(f.read_text(encoding="utf-8-sig")):
            if genre == "measure":
                out[gm.measure_info(bloc)["name"]] = bloc
    return out


def _mesures_dependantes(dax, table) -> set:
    """Les mesures qui lisent `table`, directement ou par une autre mesure."""
    ref = re.compile(r"(?:'" + re.escape(table.replace("'", "''")) + r"'|(?<![\w'])"
                     + re.escape(table) + r")\s*\[")
    out = {n for n, b in dax.items() if ref.search(b)}
    while True:
        plus = {n for n, b in dax.items() if n not in out
                and any(gm.bracket(d) in b for d in out)}
        if not plus:
            return out
        out |= plus


def _mesures_citees(node, out: set) -> set:
    if isinstance(node, dict):
        m = node.get("Measure")
        if isinstance(m, dict) and m.get("Property"):
            out.add(m["Property"])
        for v in node.values():
            _mesures_citees(v, out)
    elif isinstance(node, list):
        for v in node:
            _mesures_citees(v, out)
    return out


def _cite_table(node, table) -> bool:
    if isinstance(node, dict):
        return (_entite(node) == table and "Column" in node) or any(
            _cite_table(v, table) for v in node.values())
    return isinstance(node, list) and any(_cite_table(v, table) for v in node)


# ---- figer / revenir, sur le contenu d'UN visuel (rien n'est écrit ici) --------

class Refus(Exception):
    """Ce visuel ne peut pas être traité, et pourquoi."""


def figer_visuel(data) -> dict:
    """Fige `data` (modifié sur place). Rend {tables, mesures, filtres} ;
    {} s'il n'y a rien à figer. Lève Refus, sans rien modifier."""
    cibles = {}                    # rôle -> [paramètres à figer]
    for nom, role in _roles(data).items():
        for fp in role.get("fieldParameters") or ():
            if _de_mesures(role, fp):
                cibles.setdefault(nom, []).append(fp)
            elif not _tranche(role, fp):
                raise Refus(f"« {_table_parametre(fp) or '?'} » n'a aucune mesure "
                            "enregistrée. Ouvrir le rapport, l'enregistrer, puis relancer.")
    if not cibles:
        return {}
    tables = list(dict.fromkeys(_table_parametre(fp)
                                for fps in cibles.values() for fp in fps))
    # une colonne du paramètre dans un puits (Calcul en lignes d'une matrice) :
    # sans le paramètre, chaque ligne montrerait TOUTES les mesures
    for nom, role in _roles(data).items():
        for p in role.get("projections") or ():
            t = _entite(p.get("field"))
            if t in tables and "Column" in (p.get("field") or {}):
                raise Refus(f"« {t} » sert aussi dans le puits {nom} "
                            f"({p['field']['Column'].get('Property')}) : "
                            "figées, toutes les lignes montreraient les mêmes mesures.")

    memo = _lire_annotation(data) or {"version": 1, "roles": {}, "filtres": []}
    mesures = []
    for nom, fps in cibles.items():
        role = _roles(data)[nom]
        segments = []
        for fp in fps:
            champs = copy.deepcopy(_tranche(role, fp))
            segments.append({"parametre": copy.deepcopy(fp), "projections": champs})
            mesures += [_nom_mesure(p) for p in champs]
        memo["roles"][nom] = memo["roles"].get(nom, []) + segments
        reste = [fp for fp in role["fieldParameters"] if fp not in fps]
        if reste:
            role["fieldParameters"] = reste
        else:
            role.pop("fieldParameters")

    bloc = data.get("filterConfig") or {}
    gardes, retires = [], []
    for rang, f in enumerate(bloc.get("filters") or ()):
        if _entite(f.get("field")) in tables:
            retires.append({"rang": rang, "filtre": f})
        else:
            gardes.append(f)
    if retires:
        memo["filtres"] = memo.get("filtres", []) + retires
        bloc["filters"] = gardes
        if not gardes:
            del bloc["filters"]
            if not bloc:
                data.pop("filterConfig", None)
    _ecrire_annotation(data, memo)
    return {"tables": tables, "mesures": list(dict.fromkeys(mesures)),
            "filtres": [x["filtre"] for x in retires]}


def defiger_visuel(data) -> dict:
    """Remet le paramètre de `data` (modifié sur place). Rend {tables, ajoutes,
    absentes} ; {} s'il n'est pas figé. Lève Refus, sans rien modifier."""
    memo = _lire_annotation(data)
    if not memo:
        if any(a.get("name") == ANNOTATION for a in data.get("annotations") or ()):
            raise Refus("sa note de retour est illisible.")
        return {}
    roles = _roles(data)
    for nom, segments in memo["roles"].items():
        if nom not in roles:
            raise Refus(f"le puits {nom} n'existe plus (le type du visuel a changé ?).")
        deja = {_table_parametre(fp) for fp in roles[nom].get("fieldParameters") or ()}
        for s in segments:
            if _table_parametre(s["parametre"]) in deja:
                raise Refus(f"« {_table_parametre(s['parametre'])} » est déjà revenu "
                            f"dans le puits {nom}.")

    tables, ajoutes, absentes = [], [], []
    for nom, segments in memo["roles"].items():
        role = roles[nom]
        # chaque champ du puits avec le paramètre qui le remplit (None : aucun)
        champs = [[p, None] for p in role.get("projections") or ()]
        params = list(role.get("fieldParameters") or ())
        for k, fp in enumerate(params):
            i, n = int(fp.get("index") or 0), int(fp.get("length") or 0)
            for c in champs[i:i + n]:
                c[1] = k
        for s in segments:
            refs = {p.get("queryRef") for p in s["projections"]}
            places = [i for i, (p, k) in enumerate(champs)
                      if k is None and p.get("queryRef") in refs]
            presents = {champs[i][0].get("queryRef") for i in places}
            absentes += [_nom_mesure(p) for p in s["projections"]
                         if p.get("queryRef") not in presents]
            debut = places[0] if places else len(champs)
            # ce que la main a changé sur une mesure gardée (son nom) reste
            actuel = {champs[i][0].get("queryRef"): champs[i][0] for i in places}
            champs = [c for i, c in enumerate(champs) if i not in set(places)]
            params.append(copy.deepcopy(s["parametre"]))
            k = len(params) - 1
            champs[debut:debut] = [[actuel.get(p.get("queryRef"), copy.deepcopy(p)), k]
                                   for p in s["projections"]]
            tables.append(_table_parametre(s["parametre"]))
        role["projections"] = [p for p, _k in champs]
        for k, fp in enumerate(params):
            rangs = [i for i, (_p, kk) in enumerate(champs) if kk == k]
            if rangs:
                fp["index"], fp["length"] = rangs[0], len(rangs)
        role["fieldParameters"] = sorted(params, key=lambda fp: fp.get("index") or 0)
        connus = {p.get("queryRef") for s in segments for p in s["projections"]}
        ajoutes += [_nom_mesure(p) for p, k in champs
                    if k is None and _nom_mesure(p) and p.get("queryRef") not in connus]

    if memo.get("filtres"):
        filtres = data.setdefault("filterConfig", {}).setdefault("filters", [])
        noms = {f.get("name") for f in filtres}
        for x in memo["filtres"]:
            if x["filtre"].get("name") not in noms:
                filtres.insert(x["rang"], x["filtre"])
    _ecrire_annotation(data, None)
    return {"tables": list(dict.fromkeys(tables)), "ajoutes": ajoutes,
            "absentes": absentes}


# ---- le rapport ------------------------------------------------------------------

def _filtres_de(chemin) -> list:
    try:
        return (json.loads(pc.lire_texte(chemin)).get("filterConfig") or {}
                ).get("filters") or []
    except (OSError, ValueError):
        return []


def _signets(report_dir) -> dict:
    """{dossier de visuel: [signets qui le citent]}."""
    out = {}
    for f in sorted((Path(report_dir) / "definition" / "bookmarks").glob("*.bookmark.json")):
        try:
            d = json.loads(pc.lire_texte(f))
        except (OSError, ValueError):
            continue
        for s in (((d.get("explorationState") or {}).get("sections")) or {}).values():
            for v in s.get("visualContainers") or {}:
                out.setdefault(v, []).append(d.get("displayName") or f.stem)
    return out


def _traiter(report_dir, portee, dry_run, log, titre, action) -> dict:
    """Passe `action(data, vj)` sur chaque visuel de la portée, puis écrit tous
    les visuels changés dans une seule sauvegarde."""
    report_dir = Path(report_dir)
    portee = pc._portee(portee)
    if not pc.journal_portee(report_dir, portee, log):
        return {"visuels": 0, "refuses": 0, "dry_run": bool(dry_run)}
    ecrire, refuses = [], 0
    for vj in pc.visuels_de_la_portee(report_dir, portee):
        try:
            texte = pc.lire_texte(vj)
            data = json.loads(texte)
        except (OSError, ValueError) as e:
            log(f"⚠ {pc.cle_visuel(vj)} illisible ({e}), laissé tel quel.")
            continue
        page = vj.parents[2].name
        nom = (f"{pc._nom_visuel(report_dir, page, vj.parent.name)}, "
               f"page « {pc._nom_page(report_dir, page)} »")
        try:
            if action(data, vj, nom):
                ecrire.append((vj, data))
        except Refus as e:
            refuses += 1
            log(f"⚠ {nom} : {e} Laissé tel quel.")
    if ecrire and not dry_run:
        session = br.BackupSession(
            br.backup_root(report_dir.parent, "_propagate_backups"),
            titre, report_dir.parent)
        for vj, _d in ecrire:
            session.save(vj, name=f"{vj.parents[2].name}_{vj.parent.name}.json")
        session.close(f"{len(ecrire)} visuel(s)")
        for vj, data in ecrire:
            pc.ecrire_texte(vj, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        log(f"Sauvegardes : {session.dir}")
    log("")
    if not ecrire:
        log("Aucun visuel à changer.")
    elif dry_run:
        log("*** DRY_RUN : aucun fichier modifié ***")
    else:
        log(f"Terminé : {len(ecrire)} visuel(s). Dans Power BI Desktop : fermer SANS "
            "enregistrer, puis rouvrir le .pbip.")
    return {"visuels": len(ecrire), "refuses": refuses, "dry_run": bool(dry_run)}


def figer(report_dir, model_dir=None, *, portee=None, dry_run=False, log=print) -> dict:
    """Fige les visuels de la portée (pages « page », visuels « page/visuel » ;
    None = tout le rapport)."""
    report_dir = Path(report_dir)
    dax = _dax_mesures(model_dir) if model_dir else {}
    signets = _signets(report_dir)
    du_rapport = _filtres_de(report_dir / "definition" / "report.json")
    dependantes: dict = {}

    def action(data, vj, nom):
        avant = copy.deepcopy(data)
        bilan = figer_visuel(data)
        if not bilan:
            return False
        log(f"{nom} : {len(bilan['mesures'])} mesure(s) à la place de "
            + " et ".join(bilan["tables"]))
        for m in bilan["mesures"]:
            log("  + " + m)
        for f in bilan["filtres"]:
            col = ((f.get("field") or {}).get("Column") or {}).get("Property") or "?"
            tri = _tri_filtre(f, _entite(f.get("field")))
            log(f"  - filtre {col}" + (
                (" = " if tri[2] else " sauf ") + ", ".join(sorted(tri[1]))
                if tri else ""))
        # la liste enregistrée est-elle celle que les filtres donnent ?
        filtres = (du_rapport + _filtres_de(vj.parents[2] / "page.json")
                   + ((avant.get("filterConfig") or {}).get("filters") or []))
        for t in bilan["tables"] if model_dir else ():
            attendues = _attendues(model_dir, t, filtres)
            vues = {_nom_mesure(p) for r in _roles(avant).values()
                    for fp in r.get("fieldParameters") or ()
                    if _table_parametre(fp) == t for p in _tranche(r, fp)}
            if attendues is not None and attendues != vues:
                log(f"  ⚠ {t} : {len(vues)} mesure(s) affichée(s) au dernier "
                    f"enregistrement, {len(attendues)} selon les filtres. Un segment en "
                    "choisit sans doute une partie. Seules les mesures affichées sont figées.")
            if t not in dependantes:
                dependantes[t] = _mesures_dependantes(dax, t)
            sensibles = sorted(_mesures_citees(data, set()) & dependantes[t])
            if sensibles:
                log(f"  ⚠ lisent le choix fait dans {t}, qui ne filtre plus ce visuel : "
                    + ", ".join(sensibles))
        for t in bilan["tables"]:
            if _cite_table((data.get("visual") or {}).get("visualContainerObjects"), t) \
                    or _cite_table((data.get("visual") or {}).get("objects"), t):
                log(f"  ⚠ un titre ou un format de ce visuel lit encore {t}, à vérifier.")
        for s in signets.get(vj.parent.name, ()):
            log(f"  ⚠ le signet « {s} » cite ce visuel : le mettre à jour dans Desktop.")
        return True

    return _traiter(report_dir, portee, dry_run, log, "Mesures figées", action)


def defiger(report_dir, model_dir=None, *, portee=None, dry_run=False, log=print) -> dict:
    """Remet leur paramètre de champ aux visuels figés de la portée."""
    def action(data, vj, nom):
        memo = _lire_annotation(data)
        if memo and model_dir:
            for t in {_table_parametre(s["parametre"])
                      for segs in memo["roles"].values() for s in segs}:
                if _table_tmdl(model_dir, t) is None:
                    raise Refus(f"« {t} » n'existe plus dans le modèle.")
        bilan = defiger_visuel(data)
        if not bilan:
            return False
        log(f"{nom} : retour à " + " et ".join(bilan["tables"])
            + (f", {len(memo['filtres'])} filtre(s) remis" if memo.get("filtres") else ""))
        if bilan["absentes"]:
            log("  ⚠ retirées du visuel depuis, elles reviennent avec le paramètre : "
                + ", ".join(bilan["absentes"]))
        if bilan["ajoutes"]:
            log("  = gardées à côté du paramètre : " + ", ".join(bilan["ajoutes"]))
        return True

    return _traiter(report_dir, portee, dry_run, log, "Retour au paramètre de champ",
                    action)
