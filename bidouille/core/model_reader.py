# -*- coding: utf-8 -*-
"""Lecture du modèle et du config pour peupler l'UI. Délègue aux scripts
racine (propagate_cf, color_matrix_by_kpi) — une seule implémentation, la même
qu'en CLI — et à measures_config.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path

# moteurs importables quel que soit le lanceur (core\ et moteurs\ sont
# deux dossiers frères sous bidouille\).
_FITBIT_DIR = Path(__file__).resolve().parent.parent / "moteurs"
if str(_FITBIT_DIR) not in sys.path:
    sys.path.insert(0, str(_FITBIT_DIR))

import propagate_cf as _pcf              # noqa: E402
import color_matrix_by_kpi as _cmx       # noqa: E402
import xlsx_lecture as _xl               # noqa: E402  (relâche le classeur)
import generate_measures as _gm          # noqa: E402  (fp_table_names)

DEFAULT_FIELD_PARAMETER = "P_Indicateurs_parCalcul"
DEFAULT_ENTITY = "_mesures"


def read_config(project) -> dict:
    """measures_config.json du dossier projet, ou {} s'il manque/est illisible."""
    p = project.config_json
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            return {}
    return {}


def candidate_parameters(project) -> list:
    """Noms de tables paramètre où chercher la liste des KPI : celles du
    config, dans son ordre (fieldParameter.tables, ou l'ancien format relu par
    generate_measures.fp_table_names), sinon le nom par défaut."""
    fp = read_config(project).get("fieldParameter") or {}
    # sans liste explicite, l'ancien format retomberait sur « P_Indicateurs » :
    # ici on garde le défaut historique de l'onglet Rapport
    if not fp.get("tables") and not any(
            fp.get(k) for k in ("tableNames", "tableName", "tableNamesKpiBase",
                                "tableNamesByKpi")):
        return [DEFAULT_FIELD_PARAMETER]
    return _gm.fp_table_names(fp) or [DEFAULT_FIELD_PARAMETER]


def _scan_field_parameter(project):
    """Dernier recours : première table du modèle qui RESSEMBLE à un paramètre
    de champ (NAMEOF + parameterMetadata) et dont on peut extraire des KPI.
    Utile quand le config ne correspond pas au rapport ouvert."""
    if project.model_dir is None:
        return None
    tables_dir = Path(project.model_dir) / "definition" / "tables"
    if not tables_dir.exists():
        return None
    for tmdl in sorted(tables_dir.glob("*.tmdl")):
        try:
            low = tmdl.read_text(encoding="utf-8").lower()
        except OSError:
            continue
        if "nameof(" in low and "parametermetadata" in low:
            try:
                if _pcf.kpis_from_parameter(project.model_dir, tmdl.stem):
                    return tmdl.stem
            except SystemExit:
                continue
    return None


def field_parameter(project) -> str:
    """Nom de la table paramètre à utiliser : la première CONFIGURÉE qui
    existe dans le modèle, sinon un scan du modèle, sinon la première
    configurée (l'outil appelé donnera alors l'erreur détaillée)."""
    if project.model_dir is None:
        return candidate_parameters(project)[0]
    tables_dir = Path(project.model_dir) / "definition" / "tables"
    cands = candidate_parameters(project)
    for name in cands:
        if (tables_dir / (name + ".tmdl")).exists():
            return name
    return _scan_field_parameter(project) or cands[0]


def entity(project) -> str:
    """Table qui héberge les mesures (settings.sourceTable, sinon défaut)."""
    return (read_config(project).get("settings") or {}).get("sourceTable") or DEFAULT_ENTITY


def branches(project) -> list:
    """Branches définies dans le config (clés de `branches`), ex. ['YTD']."""
    br = read_config(project).get("branches")
    return list(br.keys()) if isinstance(br, dict) else []


def _bases(project) -> list:
    """Les mesures de BASE, lues dans le modèle comme la génération les lit,
    sans celles des dossiers de cibles. [] sans config, ou si rien n'est lu."""
    config = read_config(project)
    if not config:
        return []
    try:
        existantes, bases = _gm.read_measures(project.model_dir, config)
    except (Exception, SystemExit):     # modèle illisible : rien de sûr à offrir
        return []
    source = ((config.get("settings") or {}).get("sourceFolder") or "").lower()
    cibles = [str(s.get("folder") or "").strip()
              for s in (config.get("kpiMeasureFolders") or []) if isinstance(s, dict)]
    cibles = [d for d in cibles if d and d.lower() != source]
    return [n for n in bases
            if not any(_gm.folder_matches(existantes[n]["folder"], d) for d in cibles)]


def kpis(project) -> list:
    """KPI distincts : ceux de la table paramètre résolue (réutilise
    propagate_cf), sinon les mesures de base du modèle. Un rapport sans
    paramètre de champ, ou dont les tables ne sont pas encore générées, a
    quand même ses KPI. RuntimeError actionnable si rien ne se résout."""
    if project.model_dir is None:
        raise RuntimeError("Le rapport ne référence aucun modèle local accessible.")
    name = field_parameter(project)
    trouves, erreur = [], ""
    if (Path(project.model_dir) / "definition" / "tables" / (name + ".tmdl")).exists():
        try:
            trouves = _pcf.kpis_from_parameter(project.model_dir, name)
        except SystemExit as e:
            erreur = str(e)
    trouves = trouves or _bases(project)
    if trouves:
        return trouves
    cfg = project.config_json
    raise RuntimeError(erreur or (
        "ni table paramètre (essayé : " + ", ".join(candidate_parameters(project))
        + f"), ni mesure de base dans la table « {entity(project)} »"
        + (f" (config : {cfg})" if cfg.exists()
           else f" (AUCUN config chargé, attendu : {cfg})")
        + ". Choisir le measures_config.json de CE rapport avec 📄, ou vérifier "
          "la table et le dossier des mesures (⚙ Réglages)."))


def measures(project) -> list:
    """Toutes les mesures du modèle (réutilise color_matrix_by_kpi)."""
    return _cmx.all_measures(project.model_dir) if project.model_dir else []


def excel_headers(xlsx_path) -> list:
    """En-têtes (1re ligne, 1re feuille) d'un .xlsx — pour peupler les menus de
    colonnes sans ouvrir le fichier. [] si absent / illisible / openpyxl manquant
    (les combos restent éditables : on peut taper un nom à la main)."""
    p = Path(str(xlsx_path))
    if not p.exists():
        return []
    try:
        # une seule ligne suffit, et le classeur est refermé au retour : ce
        # menu se repeuple souvent, un handle oublié par passage bloquerait
        # l'enregistrement du fichier depuis Excel
        rows = _xl.lire_lignes(p, max_rows=1)
    except Exception:
        return []
    return [str(h).strip() for h in (rows[0] if rows else ())
            if h is not None and str(h).strip()]
