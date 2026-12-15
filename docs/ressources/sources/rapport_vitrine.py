"""Un rapport fictif, « Le Fournil », assez riche pour montrer le lignage.

    py docs\\ressources\\sources\\rapport_vitrine.py <dossier neuf>

Le projet de démonstration (Fitbit) n'a qu'une source ODBC et un Excel : son
lignage tient en trois colonnes et ne montre ni requête en chaîne, ni
fonction M, ni table calculée qui en lit plusieurs. Celui-ci est une chaîne de
boulangeries, avec ce qu'on trouve dans un vrai rapport :

  · des sources de plusieurs genres : SQL Server (par un paramètre M),
    SharePoint, un dossier de CSV lus par une requête-fonction, une API web,
    OData, ODBC, un Excel sur un partage, une requête SQL écrite à la main ;
  · des requêtes partagées en chaîne (Ventes brutes -> Ventes nettoyées ->
    Ventes), dont une étape porte le nom d'une table (Ventes, dans Ventes
    brutes), comme Desktop les nomme : ce n'est pas une lecture ;
  · des tables calculées qui en lisent d'autres ;
  · des mesures de base, leurs variations (YTD, PY, YoY %) et des mesures qui
    en combinent plusieurs (Marge, Panier moyen, Ventes par heure) ;
  · un paramètre de champ, des segments, des filtres de visuel, de page et de
    rapport, six pages ;
  · une table et une mesure que rien n'affiche.

Tout est inventé : noms, serveurs, adresses (example.com). Le projet n'a pas
de données et n'est pas fait pour être rafraîchi : il sert aux captures, qui
ne lisent que ses fichiers. Rien n'est écrit hors du dossier donné."""
import argparse
import json
import uuid
from pathlib import Path

SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"
MESURES = "_Mesures"


def _q(nom: str) -> str:
    """Un nom TMDL, entre apostrophes s'il le faut."""
    return nom if nom.replace("_", "").isalnum() else "'" + nom.replace("'", "''") + "'"


def _bloc(texte: str, retrait: str) -> str:
    return "\n".join(retrait + l if l.strip() else "" for l in texte.strip("\n").splitlines())


# ---------------------------------------------------------------- le modèle

PARAMETRES = {"Serveur": "srv-fournil", "Dossier caisses": "\\\\partage\\caisses"}

PARTAGEES = {
    "Ventes brutes": """
let
    Source = Sql.Database(Serveur, "Fournil"),
    Ventes = Source{[Schema="dbo",Item="Ventes"]}[Data]
in
    Ventes""",
    "Ventes nettoyées": """
let
    Source = #"Ventes brutes",
    SansAnnulees = Table.SelectRows(Source, each [Statut] <> "Annulée"),
    Types = Table.TransformColumnTypes(SansAnnulees, {{"Montant", type number}})
in
    Types""",
    "fnLireCaisse": """
(fichier as binary) as table =>
let
    Source = Csv.Document(fichier, [Delimiter=";", Encoding=65001]),
    Entetes = Table.PromoteHeaders(Source)
in
    Entetes""",
    "Caisses brutes": """
let
    Source = Folder.Files(#"Dossier caisses"),
    Csv = Table.SelectRows(Source, each [Extension] = ".csv"),
    Lues = Table.AddColumn(Csv, "Données", each fnLireCaisse([Content])),
    Toutes = Table.Combine(Lues[Données])
in
    Toutes""",
    "Référentiel": """
let
    Source = Sql.Database(Serveur, "Referentiel")
in
    Source""",
}

# table -> (colonnes, M)
TABLES_M = {
    "Ventes": (["Date", "Ticket", "Magasin", "Produit", "Quantité", "Montant", "Statut"], """
let
    Source = Table.Combine({#"Ventes nettoyées", #"Caisses brutes"})
in
    Source"""),
    "Produits": (["Produit", "Catégorie", "Coût unitaire"], """
let
    Source = Référentiel{[Schema="dbo",Item="Produits"]}[Data]
in
    Source"""),
    "Magasins": (["Magasin", "Ville", "Région", "Statut", "Pays"], """
let
    Source = Référentiel{[Schema="dbo",Item="Magasins"]}[Data]
in
    Source"""),
    "Budget": (["Mois", "Magasin", "Montant"], """
let
    Source = SharePoint.Files("https://fournil.example.com/sites/finance", [ApiVersion = 15]),
    Budget = Table.SelectRows(Source, each [Name] = "Budget 2026.xlsx")
in
    Budget"""),
    "Météo": (["Date", "Ville", "Pluie mm", "Température"], """
let
    Source = Json.Document(Web.Contents("https://api.example.com", [RelativePath="meteo/quotidien"])),
    Table = Table.FromRecords(Source[jours])
in
    Table"""),
    "Avis clients": (["Date", "Magasin", "Note"], """
let
    Source = OData.Feed("https://avis.example.com/odata/Avis")
in
    Source"""),
    "Heures": (["Date", "Magasin", "Employé", "Heures"], """
let
    Source = Odbc.DataSource("dsn=Paie", [HierarchicalNavigation=true]),
    Heures = Source{[Name="heures_travaillees",Kind="Table"]}[Data]
in
    Heures"""),
    "Objectifs": (["Mois", "Magasin", "Cible"], """
let
    Source = Excel.Workbook(File.Contents("\\\\partage\\direction\\Objectifs 2026.xlsx"), null, true),
    Objectifs = Source{[Item="Objectifs",Kind="Table"]}[Data]
in
    Objectifs"""),
    "Retours": (["Date", "Magasin", "Montant"], """
let
    Source = Sql.Database(Serveur, "Fournil", [Query="SELECT date, magasin, montant FROM dbo.retours WHERE motif <> 'test'"])
in
    Source"""),
    "Promotions": (["Produit", "Début", "Fin", "Remise"], """
let
    Source = Excel.Workbook(File.Contents("\\\\partage\\marketing\\Promotions.xlsx"), null, true),
    Promos = Source{[Item="Promos",Kind="Table"]}[Data]
in
    Promos"""),
}

TABLES_DAX = {
    "dim_Date": (["Date", "Année", "Mois", "Trimestre"], """
ADDCOLUMNS (
    CALENDAR ( MIN ( 'Ventes'[Date] ), MAX ( 'Ventes'[Date] ) ),
    "Année", YEAR ( [Date] ),
    "Mois", FORMAT ( [Date], "yyyy-mm" ),
    "Trimestre", "T" & QUARTER ( [Date] )
)"""),
    "Ventes par jour": (["Date", "Magasin", "Montant", "Pluie mm"], """
ADDCOLUMNS (
    SUMMARIZE ( 'Ventes', 'Ventes'[Date], 'Ventes'[Magasin] ),
    "Montant", CALCULATE ( SUM ( 'Ventes'[Montant] ) ),
    "Pluie mm", LOOKUPVALUE ( 'Météo'[Pluie mm], 'Météo'[Date], 'Ventes'[Date] )
)"""),
    "Magasins actifs": (["Magasin", "Ville", "Région"], """
SELECTCOLUMNS (
    FILTER ( 'Magasins', 'Magasins'[Statut] = "Ouvert" ),
    "Magasin", 'Magasins'[Magasin],
    "Ville", 'Magasins'[Ville],
    "Région", 'Magasins'[Région]
)"""),
}

BASES = {
    "Ventes": "SUM ( 'Ventes'[Montant] )",
    "Coût": "SUMX ( 'Ventes', 'Ventes'[Quantité] * RELATED ( 'Produits'[Coût unitaire] ) )",
    "Marge": "[Ventes] - [Coût]",
    "Marge %": "DIVIDE ( [Marge], [Ventes] )",
    "Tickets": "DISTINCTCOUNT ( 'Ventes'[Ticket] )",
    "Panier moyen": "DIVIDE ( [Ventes], [Tickets] )",
    "Heures": "SUM ( 'Heures'[Heures] )",
    "Productivité horaire": "DIVIDE ( [Ventes], [Heures] )",
    "Budget": "SUM ( 'Budget'[Montant] )",
    "Écart au budget": "[Ventes] - [Budget]",
    "Objectif": "SUM ( 'Objectifs'[Cible] )",
    "Retours": "SUM ( 'Retours'[Montant] )",
    "Taux de retour": "DIVIDE ( [Retours], [Ventes] )",
    "Note moyenne": "AVERAGE ( 'Avis clients'[Note] )",
    "Jours de pluie": "CALCULATE ( COUNTROWS ( 'Ventes par jour' ), 'Ventes par jour'[Pluie mm] > 1 )",
    "Magasins ouverts": "COUNTROWS ( 'Magasins actifs' )",
    # que rien n'affiche : le lignage la cache, sauf sur demande
    "Ancien panier": "DIVIDE ( SUM ( 'Ventes'[Montant] ), COUNTROWS ( 'Ventes' ) )",
}
AVEC_VARIATIONS = ("Ventes", "Marge", "Tickets", "Panier moyen", "Note moyenne")


def variations(b: str) -> dict:
    d = "'dim_Date'[Date]"
    return {f"{b} YTD": f"CALCULATE ( [{b}], DATESYTD ( {d} ) )",
            f"{b} PY": f"CALCULATE ( [{b}], SAMEPERIODLASTYEAR ( {d} ) )",
            f"{b} YoY %": f"DIVIDE ( [{b}] - [{b} PY], [{b} PY] )",
            f"{b} YTD PY": f"CALCULATE ( [{b} YTD], SAMEPERIODLASTYEAR ( {d} ) )"}


def toutes_les_mesures() -> dict:
    out = dict(BASES)
    for b in AVEC_VARIATIONS:
        out.update(variations(b))
    return out


PARAMETRE = "P_Indicateur"
PARAMETRE_MESURES = ["Ventes", "Ventes YTD", "Marge", "Marge %", "Tickets", "Panier moyen",
                     "Note moyenne"]


def _tag() -> str:
    return str(uuid.uuid4())


def _colonnes(cols, calculee=False) -> str:
    out = []
    for c in cols:
        src = f"[{c}]" if calculee else c
        out.append(f"\tcolumn {_q(c)}\n\t\tdataType: string\n\t\tlineageTag: {_tag()}\n"
                   f"\t\tsummarizeBy: none\n\t\tsourceColumn: {src}\n")
    return "\n".join(out)


def _table_m(nom, cols, m) -> str:
    return (f"table {_q(nom)}\n\tlineageTag: {_tag()}\n\n{_colonnes(cols)}\n"
            f"\tpartition {_q(nom)} = m\n\t\tmode: import\n\t\tsource =\n"
            f"{_bloc(m, chr(9) * 4)}\n\n\tannotation PBI_ResultType = Table\n")


def _table_dax(nom, cols, dax) -> str:
    return (f"table {_q(nom)}\n\tlineageTag: {_tag()}\n\n{_colonnes(cols, True)}\n"
            f"\tpartition {_q(nom)} = calculated\n\t\tmode: import\n\t\tsource = ```\n"
            f"{_bloc(dax, chr(9) * 4)}\n\t\t\t\t```\n")


def _table_mesures() -> str:
    out = [f"table {MESURES}\n\tlineageTag: {_tag()}\n"]
    for nom, dax in toutes_les_mesures().items():
        dossier = "Variations" if nom not in BASES else "Bases"
        out.append(f"\tmeasure {_q(nom)} = {dax}\n\t\tdisplayFolder: {dossier}\n"
                   f"\t\tlineageTag: {_tag()}\n")
    out.append(f"\tcolumn Valeur\n\t\tdataType: int64\n\t\tisHidden\n\t\tlineageTag: {_tag()}\n"
               f"\t\tsummarizeBy: none\n\t\tsourceColumn: [Value]\n")
    out.append(f"\tpartition {MESURES} = calculated\n\t\tmode: import\n\t\tsource = {{1}}\n")
    return "\n".join(out)


def _table_parametre() -> str:
    lignes = ",\n".join(f'    ("{m}", NAMEOF([{m}]), {i})'
                        for i, m in enumerate(PARAMETRE_MESURES))
    p = PARAMETRE
    return (f"table {p}\n\tlineageTag: {_tag()}\n\n"
            f"\tcolumn {p}\n\t\tdataType: string\n\t\tlineageTag: {_tag()}\n"
            f"\t\tsummarizeBy: none\n\t\tsourceColumn: [Value1]\n\t\tsortByColumn: '{p} Ordre'\n\n"
            f"\t\trelatedColumnDetails\n\t\t\tgroupByColumn: '{p} Fields'\n\n"
            f"\tcolumn '{p} Fields'\n\t\tdataType: string\n\t\tisHidden\n\t\tlineageTag: {_tag()}\n"
            f"\t\tsummarizeBy: none\n\t\tsourceColumn: [Value2]\n\n"
            f"\t\textendedProperty ParameterMetadata =\n\t\t\t\t{{\n\t\t\t\t  \"version\": 3,\n"
            f"\t\t\t\t  \"kind\": 2\n\t\t\t\t}}\n\n"
            f"\tcolumn '{p} Ordre'\n\t\tdataType: int64\n\t\tisHidden\n\t\tlineageTag: {_tag()}\n"
            f"\t\tsummarizeBy: none\n\t\tsourceColumn: [Value3]\n\n"
            f"\tpartition {p} = calculated\n\t\tmode: import\n\t\tsource =\n"
            f"\t\t\t\t{{\n{_bloc(lignes, chr(9) * 4)}\n\t\t\t\t}}\n")


def _expressions() -> str:
    out = []
    for nom, val in PARAMETRES.items():
        v = val.replace('"', '""')
        out.append(f'expression {_q(nom)} = "{v}" meta [IsParameterQuery=true, Type="Text", '
                   f'IsParameterQueryRequired=true]\n\tlineageTag: {_tag()}\n')
    for nom, m in PARTAGEES.items():
        out.append(f"expression {_q(nom)} =\n{_bloc(m, chr(9) * 2)}\n\tlineageTag: {_tag()}\n")
    return "\n".join(out)


RELATIONS = [("Ventes", "Date", "dim_Date", "Date"), ("Ventes", "Produit", "Produits", "Produit"),
             ("Ventes", "Magasin", "Magasins", "Magasin"), ("Heures", "Magasin", "Magasins", "Magasin"),
             ("Budget", "Magasin", "Magasins", "Magasin"), ("Avis clients", "Magasin", "Magasins", "Magasin"),
             ("Retours", "Magasin", "Magasins", "Magasin"), ("Heures", "Date", "dim_Date", "Date"),
             ("Ventes par jour", "Date", "dim_Date", "Date")]


# ---------------------------------------------------------------- le rapport

def col(t, c):
    return {"Column": {"Expression": {"SourceRef": {"Entity": t}}, "Property": c}}


def mes(m):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": MESURES}}, "Property": m}}


def _projection(champ):
    genre = "Measure" if "Measure" in champ else "Column"
    t = champ[genre]["Expression"]["SourceRef"]["Entity"]
    return {"field": champ, "queryRef": f"{t}.{champ[genre]['Property']}",
            "nativeQueryRef": champ[genre]["Property"]}


def filtre(champ, valeurs, nom=None):
    t = champ["Column"]["Expression"]["SourceRef"]["Entity"]
    c = champ["Column"]["Property"]
    lit = [[{"Literal": {"Value": (f"'{v}'" if isinstance(v, str) else f"{v}L")}}] for v in valeurs]
    return {"name": nom or uuid.uuid4().hex[:20], "field": champ, "type": "Categorical",
            "filter": {"Version": 2, "From": [{"Name": "t", "Entity": t, "Type": 0}],
                       "Where": [{"Condition": {"In": {"Expressions": [
                           {"Column": {"Expression": {"SourceRef": {"Source": "t"}},
                                       "Property": c}}],
                           "Values": lit}}}]},
            "howCreated": "User"}


class _Pages:
    def __init__(self):
        self.pages = []          # [(id, nom, [visuels], filtres)]

    def page(self, nom, filtres=()):
        self.pages.append((uuid.uuid4().hex[:20], nom, [], list(filtres)))

    def visuel(self, genre, titre, roles: dict, filtres=(), x=0, y=0, w=400, h=240):
        vid = uuid.uuid4().hex[:20]
        visual = {"visualType": genre,
                  "query": {"queryState": {r: {"projections": [_projection(c) for c in champs]}
                                           for r, champs in roles.items()}}}
        if titre:
            visual["visualContainerObjects"] = {"title": [{"properties": {
                "show": {"expr": {"Literal": {"Value": "true"}}},
                "text": {"expr": {"Literal": {"Value": f"'{titre}'"}}}}}]}
        v = {"$schema": SCHEMA + "visualContainer/2.0.0/schema.json", "name": vid,
             "position": {"x": x, "y": y, "z": 0, "width": w, "height": h}, "visual": visual}
        if filtres:
            v["filterConfig"] = {"filters": list(filtres)}
        self.pages[-1][2].append(v)


def _rapport() -> tuple:
    p = _Pages()
    region = col("Magasins", "Région")
    p.page("Sommaire")
    p.visuel("slicer", "Région", {"Values": [region]}, x=0, y=0, w=200, h=300)
    p.visuel("slicer", "Année", {"Values": [col("dim_Date", "Année")]}, x=0, y=320, w=200, h=200)
    for i, m in enumerate(("Ventes YTD", "Marge %", "Tickets", "Panier moyen")):
        p.visuel("cardVisual", "", {"Data": [mes(m)]}, x=220 + i * 260, y=0, w=240, h=120)
    p.visuel("lineChart", "Ventes, cette année et l'an dernier",
             {"Category": [col("dim_Date", "Mois")], "Y": [mes("Ventes"), mes("Ventes PY")]},
             x=220, y=140, w=1040, h=380)

    p.page("Magasins")
    p.visuel("slicer", "Région", {"Values": [region]}, x=0, y=0, w=200, h=300)
    p.visuel("tableEx", "Par magasin",
             {"Values": [col("Magasins", "Magasin"), mes("Ventes"), mes("Marge %"),
                         mes("Productivité horaire"), mes("Taux de retour")]},
             filtres=[filtre(col("Magasins", "Statut"), ["Ouvert"])], x=220, y=0, w=640, h=520)
    p.visuel("map", "Ventes par ville",
             {"Category": [col("Magasins", "Ville")], "Size": [mes("Ventes")]},
             x=880, y=0, w=380, h=380)
    p.visuel("cardVisual", "", {"Data": [mes("Magasins ouverts")]}, x=880, y=400, w=380, h=120)

    p.page("Produits")
    p.visuel("slicer", "Catégorie", {"Values": [col("Produits", "Catégorie")]}, x=0, y=0, w=200, h=300)
    p.visuel("clusteredBarChart", "Ventes et marge par catégorie",
             {"Category": [col("Produits", "Catégorie")], "Y": [mes("Ventes"), mes("Marge")]},
             x=220, y=0, w=520, h=520)
    p.visuel("pivotTable", "Par produit",
             {"Rows": [col("Produits", "Produit")],
              "Values": [mes("Ventes"), mes("Ventes YoY %"), mes("Marge %")]},
             x=760, y=0, w=500, h=520)

    annee = col("dim_Date", "Année")
    p.page("Budget", filtres=[filtre(annee, [2026])])
    p.visuel("clusteredColumnChart", "Ventes, budget et objectif",
             {"Category": [col("dim_Date", "Mois")],
              "Y": [mes("Ventes"), mes("Budget"), mes("Objectif")]}, x=0, y=0, w=860, h=520)
    p.visuel("cardVisual", "", {"Data": [mes("Écart au budget")]}, x=880, y=0, w=380, h=140)
    p.visuel("cardVisual", "", {"Data": [mes("Marge YTD")]}, x=880, y=160, w=380, h=140)

    p.page("Météo et avis")
    p.visuel("scatterChart", "Ventes selon la pluie",
             {"Category": [col("Ventes par jour", "Date")], "X": [col("Ventes par jour", "Pluie mm")],
              "Y": [mes("Ventes")]}, x=0, y=0, w=640, h=520)
    p.visuel("lineChart", "Note des clients",
             {"Category": [col("dim_Date", "Mois")], "Y": [mes("Note moyenne"), mes("Note moyenne PY")]},
             x=660, y=0, w=600, h=360)
    p.visuel("cardVisual", "", {"Data": [mes("Jours de pluie")]}, x=660, y=380, w=600, h=140)

    p.page("Indicateurs")
    p.visuel("slicer", "Indicateur", {"Values": [col(PARAMETRE, PARAMETRE)]}, x=0, y=0, w=220, h=520)
    p.visuel("lineChart", "L'indicateur choisi, par mois",
             {"Category": [col("dim_Date", "Mois")], "Y": [col(PARAMETRE, PARAMETRE)]},
             x=240, y=0, w=1020, h=520)
    rapport_filtres = [filtre(col("Magasins", "Pays"), ["Canada"])]
    return p.pages, rapport_filtres


# ---------------------------------------------------------------- l'écriture

def creer(dossier, nom="Le Fournil") -> Path:
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=False)
    rapport, modele = dossier / f"{nom}.Report", dossier / f"{nom}.SemanticModel"

    def ecrire(path, contenu):
        path.parent.mkdir(parents=True, exist_ok=True)
        if not isinstance(contenu, str):
            contenu = json.dumps(contenu, ensure_ascii=False, indent=2) + "\n"
        path.write_text(contenu, encoding="utf-8")

    pbip = dossier / f"{nom}.pbip"
    ecrire(pbip, {"version": "1.0", "artifacts": [{"report": {"path": rapport.name}}],
                  "settings": {"enableAutoRecovery": True}})
    ecrire(rapport / "definition.pbir", {"version": "4.0", "datasetReference": {
        "byPath": {"path": "../" + modele.name}}})
    ecrire(modele / "definition.pbism", {"version": "4.0", "settings": {}})
    d = modele / "definition"
    ecrire(d / "database.tmdl", "database\n\tcompatibilityLevel: 1604\n")
    tables = list(TABLES_M) + list(TABLES_DAX) + [MESURES, PARAMETRE]
    ecrire(d / "model.tmdl", "model Model\n\tculture: fr-CA\n"
           "\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tsourceQueryCulture: fr-CA\n\n"
           + "".join(f"ref table {_q(t)}\n" for t in tables))
    ecrire(d / "expressions.tmdl", _expressions())
    for t, (cols, m) in TABLES_M.items():
        ecrire(d / "tables" / f"{t}.tmdl", _table_m(t, cols, m))
    for t, (cols, dax) in TABLES_DAX.items():
        ecrire(d / "tables" / f"{t}.tmdl", _table_dax(t, cols, dax))
    ecrire(d / "tables" / f"{MESURES}.tmdl", _table_mesures())
    ecrire(d / "tables" / f"{PARAMETRE}.tmdl", _table_parametre())
    ecrire(d / "relationships.tmdl", "\n".join(
        f"relationship {_tag()}\n\tfromColumn: {_q(a)}.{_q(b)}\n\ttoColumn: {_q(c)}.{_q(e)}\n"
        for a, b, c, e in RELATIONS))

    pages, filtres_rapport = _rapport()
    r = rapport / "definition"
    ecrire(r / "version.json", {"$schema": SCHEMA + "versionMetadata/1.0.0/schema.json",
                                "version": "2.0.0"})
    ecrire(r / "report.json", {"$schema": SCHEMA + "report/2.0.0/schema.json",
                               "themeCollection": {},
                               "filterConfig": {"filters": filtres_rapport}})
    ecrire(r / "pages" / "pages.json", {"$schema": SCHEMA + "pagesMetadata/1.0.0/schema.json",
                                        "pageOrder": [p[0] for p in pages],
                                        "activePageName": pages[0][0]})
    for pid, titre, visuels, filtres in pages:
        page = {"$schema": SCHEMA + "page/2.0.0/schema.json", "name": pid, "displayName": titre,
                "displayOption": "FitToPage", "height": 720, "width": 1280}
        if filtres:
            page["filterConfig"] = {"filters": filtres}
        ecrire(r / "pages" / pid / "page.json", page)
        for v in visuels:
            ecrire(r / "pages" / pid / "visuals" / v["name"] / "visual.json", v)
    return pbip


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dossier", type=Path, help="un dossier qui n'existe pas encore")
    print(creer(ap.parse_args().dossier))
