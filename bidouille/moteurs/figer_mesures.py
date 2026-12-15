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

METTRE EN PARAMÈTRE fait l'inverse pour un visuel monté directement sur des
mesures, sans paramètre ni note de retour : ses mesures connues d'une table
paramètre y laissent la place à ce paramètre, filtré sur leurs Indicateur et
Calcul, mais PAS sur leur Branche. Un segment sur la branche (TD_Calculs_Branches)
fait alors basculer le visuel, YTD <-> Réel par exemple.
"""

from __future__ import annotations

import copy
import json
import re
import secrets
from pathlib import Path

import backup_restore as br
import generate_measures as gm
import propagate_cf as pc

ANNOTATION = "PBIdouille.figer"
PARAMETRE, FIGE, MIXTE = "parametre", "fige", "mixte"
MESURES = "mesures"            # des mesures qu'un paramètre pourrait porter
COLONNES = ("Indicateur", "Calcul", "Branche")   # fieldParameter.kpiColumn…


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


def inventaire(report_dir, parametres=None) -> list:
    """Les visuels concernés, page par page : ceux qui portent un paramètre de
    mesures, ceux qui sont figés et, avec `parametres` (cf.
    parametres_du_modele), ceux qui pourraient être mis en paramètre.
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
        if not tables and not figees and parametres:
            try:
                bilan = parametrer_visuel(copy.deepcopy(data), parametres)
            except Refus:
                bilan = {}
            if bilan:
                page = vj.parents[2].name
                out.append({"cle": pc.cle_visuel(vj), "page": page,
                            "nom": pc._nom_visuel(report_dir, page, vj.parent.name),
                            "etat": MESURES, "tables": [bilan["table"]],
                            "mesures": bilan["mesures"]})
            continue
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
# figer.json, DANS le dossier .Report : chaque copie d'un rapport a la sienne.
# À côté des .pbip, les copies d'un même dossier la partageaient, et une case
# cochée pour l'une figeait aussi l'autre. Dans le .Report, elle suit le dossier
# quand on le copie.
#
# Un rapport sans carte (une copie faite par « Enregistrer sous », un fichier
# perdu) part de son ÉTAT : ce qui y est figé est coché, le reste non. Relancer
# ne change alors rien. L'ancien fichier partagé n'est plus lu : on ne sait pas
# de quelle copie venaient ses cases.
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
    return Path(report_dir) / CARTE_FICHIER


def ancienne_carte(report_dir) -> Path | None:
    """Le figer.json partagé d'avant, à côté du .pbip, tant que ce rapport n'a
    pas encore sa propre carte."""
    vieux = Path(report_dir).parent / CARTE_FICHIER
    return vieux if vieux.exists() and not carte_path(report_dir).exists() else None


def carte_de_l_etat(inventaire_du_rapport) -> dict:
    """La carte d'un rapport qui n'en a pas : les visuels figés, un par un."""
    return {"version": 1, "pages": {}, "visuels": {
        x["cle"]: {"nom": x["nom"], "figer": True}
        for x in inventaire_du_rapport if x["etat"] in (FIGE, MIXTE)}}


def lire_carte(report_dir) -> dict:
    """La carte de CE rapport ; sans fichier, celle de son état. Lève
    CarteIllisible s'il est abîmé."""
    vide = {"version": 1, "pages": {}, "visuels": {}}
    chemin = carte_path(report_dir)
    if not chemin.exists():
        return carte_de_l_etat(inventaire(report_dir))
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
    r"NAMEOF\((?P<ref>.*?)\)\s*,\s*(?P<ordre>\d+)(?P<reste>(?:\s*,\s*\"(?:[^\"]|\"\")*\")*)\s*\)")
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


# ---- mettre en paramètre (un visuel monté sur des mesures) ---------------------

def parametres_du_modele(model_dir, tables=None, colonnes=None) -> list:
    """Les tables paramètre qu'on sait lire, dans l'ordre de `tables` (None :
    toutes celles du modèle). [{table, champ, rangees: [(mesure, ordre,
    {colonne: valeur})], colonnes}]. `colonnes` : (Indicateur, Calcul,
    Branche) telles que le config les nomme."""
    colonnes = tuple(colonnes or COLONNES)
    if tables is None:
        tables = []
        for f in sorted((Path(model_dir) / "definition" / "tables").glob("*.tmdl")):
            texte = f.read_text(encoding="utf-8-sig")
            if "NAMEOF(" in texte and "ParameterMetadata" in texte:
                tables.append(gm._first_group(gm.TABLE_NAME_RE.search(texte)) or f.stem)
    out = []
    for table in dict.fromkeys(tables):
        texte = _table_tmdl(model_dir, table)
        if texte is None:
            continue
        noms = {}
        for m in COLONNE_SOURCE.finditer(texte):
            src = re.search(r"sourceColumn:\s*\[Value(\d+)\]", m.group(0))
            if src:
                noms[int(src.group(1))] = (m.group(1) or "").replace("''", "'") or m.group(2)
        if 1 not in noms or not all(c in noms.values() for c in colonnes):
            continue
        rangees = []
        for m in RANGEE.finditer(texte):
            ref = m.group("ref")
            valeurs = [v.replace('""', '"') for v in CHAINE.findall(m.group("reste"))]
            rangees.append((ref[ref.find("[") + 1:ref.rfind("]")].replace("]]", "]"),
                            int(m.group("ordre")),
                            {noms[4 + i]: v for i, v in enumerate(valeurs) if 4 + i in noms}))
        if rangees:
            nom = gm._first_group(gm.TABLE_NAME_RE.search(texte)) or table
            out.append({"table": nom, "champ": noms[1], "rangees": rangees,
                        "colonnes": colonnes})
    return out


def _litteral(v) -> dict:
    return {"Literal": {"Value": "'" + str(v).replace("'", "''") + "'"}}


def _filtre_dans(table, colonne, valeurs, ordinal=None) -> dict:
    """Un filtre de base « colonne est dans valeurs », comme Desktop l'écrit."""
    alias = (table[:1] or "t").lower()
    f = {"name": secrets.token_hex(10),
         "field": {"Column": {"Expression": {"SourceRef": {"Entity": table}},
                              "Property": colonne}},
         "type": "Categorical",
         "filter": {"Version": 2,
                    "From": [{"Name": alias, "Entity": table, "Type": 0}],
                    "Where": [{"Condition": {"In": {
                        "Expressions": [{"Column": {
                            "Expression": {"SourceRef": {"Source": alias}},
                            "Property": colonne}}],
                        "Values": [[_litteral(v)] for v in valeurs]}}}]},
         "howCreated": "User"}
    if ordinal is not None:
        f = {"name": f["name"], "ordinal": ordinal,
             **{k: v for k, v in f.items() if k != "name"}}
    return f


def _essai(mesures, prm):
    """(mesures retenues dans l'ordre du paramètre, Indicateurs, Calculs,
    branche, autres branches), ou une raison (str) si `prm` ne peut pas les
    porter seul."""
    kc, cc, bc = prm["colonnes"]
    rang = {m: (o, v) for m, o, v in prm["rangees"]}
    noms = [n for n in mesures if n in rang]
    if not noms:
        return None
    if any(not all(c in rang[n][1] for c in (kc, cc, bc)) for n in noms):
        return f"{prm['table']} n'a pas de colonnes {kc}, {cc} et {bc} lisibles."
    if len(set(noms)) != len(noms):
        return "une mesure y est deux fois."
    branches = list(dict.fromkeys(rang[n][1][bc] for n in noms))
    if len(branches) > 1:
        return ("ses mesures sont de branches différentes (" + ", ".join(branches)
                + ") : un paramètre filtré n'en montre qu'une à la fois.")
    kpis = list(dict.fromkeys(rang[n][1][kc] for n in noms))
    calculs = list(dict.fromkeys(rang[n][1][cc] for n in noms))
    montrees = {m for m, _o, v in prm["rangees"]
                if v.get(kc) in kpis and v.get(cc) in calculs and v.get(bc) == branches[0]}
    if montrees != set(noms):
        trop = sorted(montrees - set(noms))
        return (f"filtré sur ces {kc} et {cc}, {prm['table']} montrerait aussi : "
                + ", ".join(trop) + ".")
    autres = list(dict.fromkeys(
        r[2][bc] for r in prm["rangees"]
        if r[2].get(kc) in kpis and r[2].get(cc) in calculs and r[2].get(bc) != branches[0]))
    return (sorted(noms, key=lambda n: rang[n][0]), kpis, calculs, branches[0], autres)


def parametrer_visuel(data, parametres) -> dict:
    """Met en paramètre `data` (modifié sur place) : ses mesures connues d'une
    table de `parametres` (cf. parametres_du_modele, la première qui convient)
    laissent la place à ce paramètre, filtré sur leurs Indicateur et Calcul.
    Rend {table, role, mesures, gardees, filtres, branche, autres} ; {} s'il
    n'y a rien à faire. Lève Refus, sans rien modifier.

    Rien à faire : un visuel figé (« Revenir au paramètre » s'en charge), un
    visuel qui porte déjà un paramètre, un visuel sans mesure d'un paramètre."""
    if _lire_annotation(data) or any(
            a.get("name") == ANNOTATION for a in data.get("annotations") or ()):
        return {}
    roles = _roles(data)
    if any(role.get("fieldParameters") for role in roles.values()):
        return {}
    trouves, raisons = [], []
    for nom, role in roles.items():
        mesures = [_nom_mesure(p) for p in role.get("projections") or ()
                   if "Measure" in (p.get("field") or {})]
        for prm in parametres:
            essai = _essai(mesures, prm)
            if essai is None:
                continue
            if isinstance(essai, str):
                raisons.append(essai)
                continue
            trouves.append((nom, role, prm, essai))
            break
    if not trouves:
        if raisons:
            raise Refus(raisons[0])
        return {}
    if len(trouves) > 1:
        raise Refus("plusieurs puits portent des mesures d'un paramètre ("
                    + ", ".join(x[0] for x in trouves) + ") : les mettre en "
                    "paramètre à la main.")
    nom, role, prm, (noms, kpis, calculs, branche, autres) = trouves[0]
    table = prm["table"]
    kc, cc, _bc = prm["colonnes"]
    bloc = data.get("filterConfig") or {}
    if any(_entite(f.get("field")) == table for f in bloc.get("filters") or ()):
        raise Refus(f"il a déjà un filtre sur {table} : le mettre en paramètre "
                    "à la main.")

    projections = list(role.get("projections") or [])
    a_porter = [p for p in projections if _nom_mesure(p) in noms
                and "Measure" in (p.get("field") or {})]
    # le paramètre prend la place de la première d'entre elles
    rang = next(i for i, p in enumerate(projections) if p in a_porter)
    reste = [p for p in projections if p not in a_porter]
    par_nom = {_nom_mesure(p): p for p in a_porter}
    role["projections"] = reste[:rang] + [par_nom[n] for n in noms] + reste[rang:]
    role["fieldParameters"] = [{
        "parameterExpr": {"Column": {"Expression": {"SourceRef": {"Entity": table}},
                                     "Property": prm["champ"]}},
        "index": rang, "length": len(noms)}]

    filtres = list(bloc.get("filters") or [])
    ordinaux = [f["ordinal"] for f in filtres if isinstance(f.get("ordinal"), int)]
    suivant = (max(ordinaux) + 1) if ordinaux else None
    nouveaux = []
    for colonne, valeurs in ((kc, kpis), (cc, calculs)):
        nouveaux.append(_filtre_dans(table, colonne, valeurs, suivant))
        if suivant is not None:
            suivant += 1
    bloc["filters"] = filtres + nouveaux
    data["filterConfig"] = bloc
    return {"table": table, "role": nom, "mesures": noms,
            "gardees": [_nom_mesure(p) for p in reste if _nom_mesure(p)],
            "filtres": {kc: kpis, cc: calculs}, "branche": branche,
            "autres": autres}


def _table_td(model_dir, genre):
    """Le nom de la table TD de ce genre (« branches »), d'après l'annotation
    que la génération lui pose ; None si le modèle n'en a pas."""
    for f in sorted((Path(model_dir) / "definition" / "tables").glob("*.tmdl")):
        texte = f.read_text(encoding="utf-8-sig")
        m = gm.ANNOT_TD_RE.search(texte)
        if m and m.group(1) == genre:
            return gm._first_group(gm.TABLE_NAME_RE.search(texte)) or f.stem
    return None


def parametrer(report_dir, model_dir=None, *, portee=None, tables=None,
               colonnes=None, dry_run=False, log=print) -> dict:
    """Met en paramètre de champ les visuels de la portée montés directement
    sur des mesures. `tables` : les tables paramètre à essayer, dans l'ordre
    (None : toutes celles du modèle) ; `colonnes` : (Indicateur, Calcul,
    Branche) telles que le config les nomme."""
    if not model_dir:
        raise SystemExit("Mettre en paramètre demande le modèle du rapport : "
                         "aucun modèle local n'est référencé.")
    parametres = parametres_du_modele(model_dir, tables, colonnes)
    if not parametres:
        raise SystemExit("Aucune table paramètre lisible dans le modèle"
                         + (" (essayé : " + ", ".join(tables) + ")" if tables else "")
                         + ". Générer les mesures avec les tables paramètre.")
    report_dir = Path(report_dir)
    du_rapport = _filtres_de(report_dir / "definition" / "report.json")
    try:
        carte = lire_carte(report_dir)
    except CarteIllisible:
        carte = None
    tables_vues: list = []

    def action(data, vj, nom):
        bilan = parametrer_visuel(data, parametres)
        if not bilan:
            return False
        t, (kc, cc) = bilan["table"], list(bilan["filtres"])
        tables_vues.append(t)
        log(f"{nom} : {t} à la place de {len(bilan['mesures'])} mesure(s)")
        for m in bilan["mesures"]:
            log("  ~ " + m)
        log(f"  + filtre {kc} = " + ", ".join(bilan["filtres"][kc]))
        log(f"  + filtre {cc} = " + ", ".join(bilan["filtres"][cc]))
        if bilan["autres"]:
            log(f"  branche montrée : {bilan['branche']} ; au choix aussi : "
                + ", ".join(bilan["autres"]))
        else:
            log(f"  ⚠ {t} n'a pas d'autre branche pour ces mesures : rien à "
                "faire basculer.")
        if bilan["gardees"]:
            log("  = gardées à côté du paramètre : " + ", ".join(bilan["gardees"]))
        # un filtre de page ou de rapport sur la table peut cacher ces mesures
        filtres = du_rapport + _filtres_de(vj.parents[2] / "page.json")
        if any(_entite(f.get("field")) == t for f in filtres):
            attendues = _attendues(model_dir, t, filtres + data["filterConfig"]["filters"])
            if attendues is None or not set(bilan["mesures"]) <= attendues:
                log(f"  ⚠ un filtre de page ou de rapport sur {t} peut cacher ces "
                    "mesures : à vérifier.")
        if carte is not None and dans_carte(carte, pc.cle_visuel(vj)):
            log("  ⚠ coché dans « Figer les mesures » : figer le remettrait sur "
                "ses mesures. Le décocher pour garder la bascule.")
        return True

    bilan = _traiter(report_dir, portee, dry_run, log, "Mis en paramètre", action)
    if tables_vues:
        td = _table_td(model_dir, "branches")
        _kc, _cc, bc = parametres[0]["colonnes"]
        log("Pour basculer : un segment à sélection unique sur "
            + (f"{td}[Libellé]" if td else
               f"la colonne {bc} de " + " et ".join(dict.fromkeys(tables_vues))
               + " (générer TD_Calculs_Branches pour un seul segment commun)")
            + ". Sans choix, le visuel montre toutes les branches à la fois.")
    return bilan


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
