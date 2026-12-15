# 3.4 · Mesures › Paramètres de champ

[Documentation](../README.md) › Mesures › **Paramètres de champ** · voir aussi [Variations](03-1-variations.md), [Arbre des mesures](03-3-arbre-des-mesures.md)

Un **paramètre de champ** est une table Power BI qui liste des mesures. Placé dans un
segment, il permet de choisir quelle mesure un visuel affiche : `Réel`, `7d avg`,
`PY`, ou un autre ICP.

PBIdouille écrit ces tables à partir des ICP, des cibles et des variations. Dans
l'onglet, la liste des tables est à gauche. À droite, une page par sujet :

- **Table choisie** : ses réglages et, dessous, ce qu'elle contiendra ;
- **ICP par table** : quels ICP sont dans quelles tables ;
- **Réglages communs** : les noms de colonnes et la table des libellés ;
- **Libellés des calculs** : le texte des segments sur `TD_Calculs`.

![L'onglet Paramètres de champ, sur la table P_Indicateurs_parCalcul](../ressources/images/parametres_onglet.png)

![Diapo du guide : Ce que reçoivent les paramètres de champ](../ressources/guide/parametres-de-champ.png)

## Ce que contient une table

Chaque rangée correspond à une mesure. Voici la rangée de `Weight YTD PY` :

| Colonne | Valeur | Rôle |
|---|---|---|
| *nom de la table* | `PY` | Le texte affiché dans le segment |
| *nom de la table* `Fields` | `[Weight YTD PY]` | La mesure, colonne masquée |
| *nom de la table* `Ordre` | `76` | Le tri, colonne masquée |
| `Indicateur` | `Weight` | L'ICP |
| `Calcul` | `PY` | Le calcul |
| `Branche` | `YTD` | La branche |

Une table reçoit, pour chaque ICP :

- sa mesure de **base**, affichée `Réel` par défaut ;
- ses **cibles** ;
- ses **variations** dont la case **dans les paramètres de champ** est cochée dans
  [Variations](03-1-variations.md) ;
- ces mêmes mesures dans chaque **branche**.

Dans le projet de démonstration, `Weight` a ainsi 17 rangées : 8 calculs en Réel, les
mêmes 8 en YTD, et sa cible.

Dans chaque ICP, la base vient en premier, puis ses cibles, puis les variations dans
l'ordre de [Variations](03-1-variations.md). Comme dans une table faite par Desktop,
l'affichage **et** la colonne `Fields` sont triés par `Ordre`, qui est un nombre :

- le tri de `Fields` range les mesures dans un **visuel**. Sans lui, Power BI les range par
  nom, et `[Weight cible]` passe devant `[Weight]` ;
- en texte, `Ordre` rangerait `100` avant `99`.

Une table créée par une version plus ancienne de l'outil n'avait ni l'un ni l'autre. Elle
est corrigée à la génération suivante, et le journal le signale.

## Créer une table

1. Cliquer **Ajouter** sous la liste et donner un nom à la table.
2. Choisir ce qu'affiche chaque rangée : voir [Les trois usages](#les-trois-usages).
3. Décocher ce que la table ne doit pas contenir.
4. Vérifier le résultat dans **Contenu de la table**, sous les réglages.
5. Cliquer **Sauvegarder**, enregistrer dans Power BI Desktop s'il est ouvert, puis lancer
   **Générer les mesures**.
6. Fermer Desktop **sans enregistrer** et rouvrir le `.pbip`.

La colonne `Indicateur` de la table est reliée à la table des libellés à la génération :
voir [La relation avec la table des ICP](#la-relation-avec-la-table-des-icp).

### Une table créée dans Desktop

Une table paramètre peut aussi être créée dans Power BI Desktop, puis ajoutée à la liste
sous le même nom. Desktop ne lui donne que trois colonnes : l'affichage, `Fields` et
l'ordre. À la génération, PBIdouille réécrit ses rangées et lui **déclare** les trois
colonnes qui manquent, avec les noms des réglages communs : `Indicateur`, `Calcul` et
`Branche`.

Si Desktop a déjà ajouté ces colonnes sous ses noms par défaut, `Value4`, `Value5` et
`Value6`, elles sont **renommées**. Une colonne déjà utilisée par un visuel, une mesure
ou une relation garde son nom, et le journal le signale : la renommer dans Desktop, qui
met les références à jour. Une colonne renommée à la main garde son nom.

**Dupliquer** crée une copie de la table choisie. C'est utile pour avoir deux
sélections indépendantes sur une même page.

### Exemple : une table limitée à YTD

Dans **Branches**, décocher `(hors branche)`. Dans **Garder**, décocher **les cibles**.
La table passe à 8 rangées par ICP, toutes en YTD :

![La table P_YTD_seul, avec ses 40 rangées en YTD](../ressources/images/parametres_ytd.png)

Le config ne retient que ce qui s'écarte des valeurs par défaut :

```json
{ "name": "P_YTD_seul", "includeTargets": false, "excludeBranches": [""] }
```

## Les trois usages

| Chaque rangée affiche | La rangée de base affiche | Dans le segment, on choisit | Le reste vient de |
|---|---|---|---|
| **le calcul** | **« Réel »** | `Réel`, `7d avg`, `PY`… | Un segment d'ICP relié à `Indicateur` |
| **le calcul** | **l'ICP** | L'ICP et ses calculs, dans le même segment : `Poids`, `7d avg`, `PY`… | Rien de plus |
| **l'ICP** | sans objet | `Poids`, `Pas`… | Un segment sur la colonne `Calcul` |
| **l'ICP et le calcul** | sans objet | `Poids`, `Poids 7d avg`, `Pas`, `Pas 7d avg`… | Rien de plus : chaque choix se lit seul |

La phrase affichée sous les réglages rappelle l'usage de la table choisie.

## Les réglages d'une table

| Réglage | Dans le config | Effet |
|---|---|---|
| **Nom** | `name` | Le nom de la table dans le modèle |
| **Chaque rangée affiche** | `rows` | `calcul` (défaut), `kpi`, ou `kpi_calcul` : l'ICP puis son calcul, la base n'affichant que l'ICP |
| **La rangée de base affiche** | `baseRow` | `calcul` (défaut) ou `kpi`. Sans effet quand chaque rangée affiche déjà l'ICP |
| **Affichage : nommer la branche** | `branchInDisplay` | Voir [Deux branches dans une table](#deux-branches-dans-une-table) |
| **L'ICP s'affiche par** | `kpiLabel`, `labelColumn` | La colonne de `TD_Indicateurs` dont l'ICP prend le nom, là où il s'affiche. Voir [Choisir le nom de l'ICP](#choisir-le-nom-de-licp) |
| **Garder : la rangée de base** | `includeBase` | Décoché, l'ICP hors branche disparaît. La base d'une branche, comme `Weight YTD`, reste |
| **Garder : les cibles** | `includeTargets` | Décoché, les rangées des cibles disparaissent |
| **ICP** | `excludeKpis` | Les ICP de la table |
| **Variations** | `excludeVariations` | Les variations de la table. En décocher une l'écarte aussi de ses branches |
| **Branches** | `excludeBranches` | Les branches de la table. `(hors branche)` désigne le Réel et ses variations |

**ICP**, **Variations** et **Branches** gardent ce qui est coché, mais le config retient
ce qui est **décoché**. Un ICP ou une variation ajouté plus tard entre donc de lui-même
dans chaque table.

### Choisir le nom de l'ICP

Chaque table peut afficher l'ICP sous un autre nom : le libellé complet dans l'une, un
nom court dans l'autre. **L'ICP s'affiche par** propose toutes les colonnes de
`TD_Indicateurs`, sous leur nom :

| Colonne choisie | Ce que montre le segment |
|---|---|
| La clé, `mesure` | Le nom de la mesure, `Weight` |
| La colonne des réglages communs, `libelle_indicateur` | Le libellé, `Poids`. C'est le choix par défaut : la table suit alors les réglages communs |
| N'importe quelle autre | Sa valeur, comme un nom court |

```json
{ "name": "P_Indicateurs_court", "rows": "kpi", "labelColumn": "nom_court" }
```

- Le choix ne sert que si une rangée affiche l'ICP : **l'ICP** dans **Chaque rangée
  affiche** ou dans **La rangée de base affiche**. Il reste choisissable sinon.
- Une case vide dans la colonne choisie donne le nom de la mesure.
- La liste vient du **modèle**. Une colonne ajoutée à l'Excel y paraît après avoir
  actualisé `TD_Indicateurs` dans Power BI Desktop et enregistré. Une colonne choisie que
  le modèle n'a pas est remplacée par le libellé commun, et le journal le signale.
- Deux ICP sous un même nom ne font qu'un choix dans le segment. Un avertissement les nomme.

### Deux branches dans une table

Une table qui garde le Réel et YTD a deux rangées « Réel » par ICP : celle de `Weight`
et celle de `Weight YTD`. Seule la colonne `Branche` les distingue, et un segment sur
l'affichage montre deux fois le même mot. **Nommer la branche** règle ça :

| Rangée | Sans l'option | Avec l'option | Avec l'option et l'ICP et le calcul |
|---|---|---|---|
| `Weight` | `Réel` | `Réel` | `Poids` |
| `Weight 7d avg` | `7d avg` | `7d avg` | `Poids 7d avg` |
| `Weight YTD` | `Réel` | `YTD` | `Poids YTD` |
| `Weight YTD 7d avg` | `7d avg` | `YTD 7d avg` | `Poids YTD 7d avg` |

La branche s'affiche par son libellé quand elle en a un (**⚙ Réglages → Branches**),
comme `Annuel` au lieu de `YTD`. Les rangées hors branche ne changent pas.

## Les réglages communs

La page **Réglages communs**, à côté de **Table choisie**, s'applique à toutes les tables.

| Réglage | Dans `fieldParameter` | Rôle |
|---|---|---|
| **Colonne ICP** | `kpiColumn` | La colonne de l'ICP, `Indicateur` par défaut |
| **Colonne Calcul** | `calcColumn` | La colonne du calcul, `Calcul` par défaut |
| **Colonne Branche** | `branchColumn` | La colonne de la branche, `Branche` par défaut |
| **Libellé de la base** | `baseLabel` | Le calcul de la mesure de base, comme `Réel`. Vide : `Base` |
| **Branche « hors branche »** | `noBranchLabel` | La branche de ce qui n'est dans aucune branche, comme `Réel`. Vide : `Base` |
| **Libellés (table)** | `kpiLabelLookup.table` | La table qui donne les libellés, comme `TD_Indicateurs` |
| **Libellés (colonne clé)** | `kpiLabelLookup.keyColumn` | La colonne qui contient le nom de la mesure |
| **Libellés (colonne commune)** | `kpiLabelLookup.labelColumn` | La colonne du libellé, pour les tables qui n'en choisissent pas une autre |
| **Relier la colonne ICP de chaque table à cette table** | `relateKpiColumn` | Cochée par défaut : voir ci-dessous. Décochée, le config porte `false` |
| **Créer et relier TD_Calculs et TD_Calculs_Branches** | `calcTables` | Cochée par défaut : voir [Les tables TD_Calculs](#les-tables-td_calculs-et-td_calculs_branches). Décochée, le config porte `false` |

Si la table des libellés n'existe pas dans le modèle, l'ICP s'affiche sous le nom de sa
mesure, et un avertissement le signale.

### La relation avec la table des ICP

À la génération, la colonne `Indicateur` de chaque table paramètre est reliée à la
colonne clé de la table des libellés :

```
TD_Indicateurs[mesure] → P_Indicateurs_…[Indicateur]
```

C'est la relation qu'on crée dans Desktop : plusieurs-à-un, et la table des ICP filtre la
table paramètre. Un segment ou un filtre sur `TD_Indicateurs` filtre donc aussi les
rangées du paramètre.

| Situation | Résultat |
|---|---|
| La colonne `Indicateur` n'a aucune relation | La relation est ajoutée, et le journal le dit |
| La colonne a déjà une relation, même vers une autre table | Rien : la relation en place est gardée |
| Les deux tables sont déjà reliées par une autre colonne | Rien : une deuxième relation serait ambiguë |
| La colonne `Indicateur` n'existe pas encore (une `Value4` utilisée) | Rien, jusqu'à ce qu'elle soit renommée |
| La colonne clé est absente du modèle | Rien, et un avertissement le signale |
| La colonne clé a des doublons dans l'Excel des indicateurs | Rien, et le journal nomme les doublons : Power BI refuserait la relation |

Les doublons ne sont vérifiés que si l'Excel des indicateurs a une colonne de ce nom.
Sinon, une clé répétée fait échouer le rechargement dans Desktop. Il suffit alors de
supprimer la relation, ou de décocher la case et de relancer.

### Les tables TD_Calculs et TD_Calculs_Branches

La génération crée aussi deux petites tables et les relie à chaque table paramètre :

```
TD_Calculs[Calcul]            → P_Indicateurs_…[Calcul]
TD_Calculs_Branches[Branche]  → P_Indicateurs_…[Branche]
```

Un seul segment sur `TD_Calculs` filtre ainsi toutes les tables paramètre à la fois, et
ses choix suivent l'ordre du config : la base, les cibles, puis les variations.

| Situation | Résultat |
|---|---|
| Une variation est ajoutée, renommée ou retirée | La table est mise à jour à la génération suivante |
| Il n'y a qu'une valeur de branche | `TD_Calculs_Branches` n'est pas créée : il n'y a rien à choisir |
| Une colonne a déjà une relation, même vers une autre table | La relation en place est gardée |
| Toutes les colonnes sont déjà reliées à autre chose | La table n'est pas créée |
| Une table faite à la main porte déjà ce nom | Elle n'est pas touchée, et un avertissement le signale |
| La table ou sa colonne est renommée dans Desktop | Elle est reconnue et garde son nouveau nom |
| La case est décochée | Rien n'est créé ni mis à jour. Les tables en place restent |

#### Les libellés dans les segments

Chaque table a aussi une colonne `Libellé` : le texte à montrer dans un segment. Il se
règle une fois, et ne change que ce segment :

| Pour | Où | Exemple |
|---|---|---|
| une branche | **⚙ Réglages › Branches**, choisir la branche, **Nom dans le segment** | `YTD` → `Cumulatif` |
| le hors branche | **⚙ Réglages › Branches**, **Hors branche, nom dans le segment** | `Réel` → `Période` |
| un calcul | **Libellés des calculs**, à côté des réglages communs de cet onglet | `PY` → `Année précédente` |

Après la génération, poser le segment sur `TD_Calculs[Libellé]` ou
`TD_Calculs_Branches[Libellé]`. Le nom des mesures et les colonnes `Calcul` et `Branche`
ne changent pas.

- Une case vide montre la valeur elle-même.
- Le libellé d'un calcul suit sa valeur : si elle est renommée, il est à remplir de nouveau.
- Deux valeurs d'une même table ne peuvent pas avoir le même libellé, parce que Power BI
  refuserait le tri. Elles gardent alors leur valeur, et un avertissement le signale.

Dans le config :

```json
"branches": { "YTD": { "label": "Cumulatif" } },
"noBranch": { "label": "Période" },
"fieldParameter": { "tdLabels": { "calculs": { "PY": "Année précédente" } } }
```

#### Ce qui compte comme valeur de branche

Comptent comme valeurs de branche le hors branche (`Réel`) et chaque branche : avec YTD
seul, il y en a deux.

## Lire l'aperçu

L'aperçu se recalcule à chaque réglage modifié. C'est la génération elle-même,
lancée en aperçu : rien n'est écrit.

### ICP par table

Chaque case donne le nombre de rangées d'un ICP dans une table, et `0` veut dire qu'il
en est absent. L'infobulle liste ses calculs. Cliquer sur une case ouvre cette table sur
cet ICP, et cliquer sur un en-tête ouvre la table.

### Contenu de la table

Les rangées sont groupées par ICP :

| Colonne | Contenu |
|---|---|
| **Affichage** | Le texte visible dans le segment. En bleu italique, c'est le libellé de l'ICP |
| **Mesure** | La mesure derrière la rangée |
| **Calcul**, **Branche** | Les valeurs de ces colonnes |
| **Ordre** | Le rang de tri |

Le filtre cherche dans toutes ces colonnes et dans le nom de l'ICP.

Si l'affichage indique `libellé de « Weight »`, le libellé n'a pas été trouvé dans
l'Excel. La valeur ne sera connue qu'au rafraîchissement du modèle.

## Ce que fait la génération

L'état de la table s'affiche à côté de son nom :

| État ou situation | Résultat |
|---|---|
| **nouvelle** | La table est créée et ajoutée au modèle |
| **modifiée** | Seule la liste des rangées est réécrite, plus le tri par `Ordre` et les colonnes `Indicateur`, `Calcul` et `Branche` s'ils manquent |
| **inchangée** | Rien |
| **vide** | Aucune rangée après les filtres : la table n'est pas touchée, et un avertissement le signale |
| **conflit** | Une table qui n'est pas un paramètre de champ porte déjà ce nom, une table Power Query par exemple : elle n'est pas touchée, et le reste de la génération se fait. Choisir un autre nom |
| **source introuvable** | La table est bien un paramètre de champ, mais sa liste de rangées n'a pas été trouvée : elle n'est pas touchée |
| Table **retirée** de la liste | Elle reste dans le modèle. La supprimer dans Power BI Desktop si plus aucun visuel ne s'en sert |
| Table **renommée** | Une nouvelle table est créée, et l'ancienne reste dans le modèle avec ses visuels |
| **Générer les tables paramètre de champ** décoché | Le générateur ne touche à aucune table |

---

← [3.3 Arbre des mesures](03-3-arbre-des-mesures.md) · [Sommaire](../README.md) · [3.5 JSON brut](03-5-json-brut.md) →
