# 2 · ⚙ Réglages

[Documentation](../README.md) › **⚙ Réglages** · voir aussi [Variations](03-1-variations.md), [Les jetons](03-2-jetons.md), [Rapport](04-rapport.md)

La fenêtre **⚙ Réglages** regroupe les réglages du `measures_config.json` qui servent à
plusieurs onglets. Elle s'ouvre avec le bouton **⚙ Réglages** de la barre du haut.

| Page | Ce qu'elle décide |
|---|---|
| [Génération](#génération) | Où trouver les ICP, où ranger les mesures, ce qui peut être modifié |
| [Excel des indicateurs](#excel-des-indicateurs) | Le fichier TD_Indicateurs, ses colonnes et les attributs `<<…>>` |
| [Branches](#branches) | Les variations qui deviennent des branches, comme YTD |
| [Mesures cibles](#mesures-cibles) | Les dossiers où se trouvent les cibles |
| [Formats « delta »](#formats--delta-) | Les signes des écarts |

Le bouton **ⓘ** au bout d'un réglage donne son explication détaillée. Les tables paramètre
de champ ont leur [propre onglet](03-4-parametres-de-champ.md).

## Enregistrer ou annuler

| Bouton | Effet |
|---|---|
| **Enregistrer** | Écrit `measures_config.json` et garde l'ancienne version dans `measures_config.json.bak` |
| **Annuler** | Referme la fenêtre et oublie ce qui y a été changé |

**Enregistrer** écrit tout le config en attente, y compris les changements de
**Variations** pas encore sauvegardés. Un ancien bloc `switch`, qui ne sert plus, est retiré
à cette occasion.

Si le **JSON brut** ouvert contient une erreur, la fenêtre ne s'ouvre pas : il faut d'abord
la corriger.

Un réglage enregistré agit sur le modèle à la prochaine **Générer les mesures**.

## Génération

![La page Génération](../ressources/images/reglages_generation.png)

| Réglage | Dans `settings` | Rôle |
|---|---|---|
| **sourceTable** | `sourceTable` | La table qui contient les ICP. Défaut : `_mesures` |
| **sourceFolder** | `sourceFolder` | Le dossier d'affichage des ICP. Vide : toutes les mesures écrites à la main dans la table |
| **dateColumn** | `dateColumn` | La colonne qui remplace le jeton `{date}`, comme `'dim_Date'[Date]` |
| **targetTable** | `targetTable` | La table où créer les mesures. Vide : la même que `sourceTable` |
| **Dossiers** | `folderLayout` | Le rangement des mesures : par variation ou par ICP |
| **displayFolderPattern** | `displayFolderPattern` | Le dossier des variations, comme `{baseFolder}\_{variation}` |
| **branchFolderPattern** | `branchFolderPattern` | Le dossier d'une mesure de branche, comme `{baseFolder}\__{branch}` |
| **overwriteExisting** | `overwriteExisting` | Coché : met à jour les mesures déjà générées. Décoché : crée seulement les nouvelles |
| **removeOrphans** | `removeOrphans` | L'état de départ de **Supprimer les orphelines** |
| **dryRun** | `dryRun` | Pour la ligne de commande seulement. Dans l'app, c'est **Aperçu (dry-run)** qui décide |

Les ICP sont toujours lus dans `sourceTable`. Pour garder les ICP dans `Ventes` et
ranger leurs variations dans `Indicateurs`, régler `sourceTable` sur `Ventes` et
`targetTable` sur `Indicateurs`. Les deux tables doivent déjà exister.

Avec `sourceFolder` vide, une cible écrite à la main devient aussi une base : garder ce
réglage rempli quand le modèle contient d'autres mesures.

Une mesure écrite à la main n'est jamais modifiée, quel que soit `overwriteExisting`.

`overwriteExisting` et **Supprimer les orphelines** sont indépendants. Décoché,
`overwriteExisting` laisse telle quelle une mesure générée encore demandée, formule et
identifiant compris. **Supprimer les orphelines** ne retire que les mesures générées que
le config ne demande plus.

### Le rangement des dossiers

| Choix | `Weight 7d avg` | `Weight YTD 7d avg` |
|---|---|---|
| **par variation** | `_indicateurs\_7d avg` | `_indicateurs\__YTD\_7d avg` |
| **par ICP** | `_indicateurs\_Weight` | `_indicateurs\_Weight\__YTD` |

Par ICP, le `_` garde les dossiers ensemble, à part des mesures de base. Les deux
motifs de dossier ne servent pas et sont grisés. Changer de rangement
déplace les mesures existantes à la prochaine génération : elles sont **modifiées**, pas
recréées.

## Excel des indicateurs

![La page Excel des indicateurs](../ressources/images/reglages_excel.png)

Ce classeur décrit les ICP, à raison d'une ligne par mesure de base. Il est défini ici une
seule fois, pour tout l'outil.

| Réglage | Dans `indicateursXlsx` | Rôle |
|---|---|---|
| **Fichier** | `path` | Le classeur. Un chemin relatif part du dossier du `.pbip` |
| **Colonnes (clé)** | `keyColumn` | La colonne qui contient le nom de la mesure |
| **couleur de fond** | `fillColumn` | Le fond utilisé par [Colorer](04-rapport.md#colorer-les-matrices) |
| **couleur de texte** | `textColumn` | Le texte utilisé par Colorer |
| **Ordre des ICP** | `orderColumn` | L'ordre des ICP dans les tables paramètre. Vide : alphabétique |

**↻** relit les colonnes, par exemple après en avoir ajouté une dans Excel.

**Créer…**, à côté de **Parcourir…**, s'allume quand le fichier indiqué n'existe pas. Il
crée le classeur, vide, avec les colonnes choisies sur cette page. Il ne remplace jamais un
fichier existant.

### Éditer les indicateurs

**Éditer…** ouvre le classeur dans l'outil, sans passer par Excel. On peut aussi l'ouvrir
depuis l'onglet Rapport, avec **Éditer les indicateurs…**.

![L'éditeur des indicateurs](../ressources/images/indicateurs_editeur.png)

| Action | Comment |
|---|---|
| Modifier une cellule | Double-clic, ou taper directement |
| Ajouter ou retirer des lignes | **+ Ligne**, **Retirer les lignes** (celles des cellules sélectionnées) |
| Ajouter, renommer ou retirer une colonne | **+ Colonne…**, **Renommer la colonne…** (ou double-clic sur l'en-tête), **Retirer la colonne** |
| Partir des mesures du modèle | **Ajouter les mesures manquantes** : une ligne par mesure de base que la clé ne connaît pas encore |

Rien n'est écrit avant **Enregistrer dans l'Excel**. L'Excel est alors sauvegardé dans
`_backupsPBIdouille`, puis le tableau Excel est ajusté à la grille, pour que Power BI en lise
toutes les lignes et les colonnes. L'enregistrement est refusé si :

- une même clé apparaît sur deux lignes ;
- deux colonnes ont le même nom, ou une colonne n'en a pas ;
- le classeur est ouvert dans Excel ;
- le tableau grandirait par-dessus des cellules remplies à côté de lui.

Un classeur modifié ailleurs depuis l'ouverture de l'éditeur est signalé avant d'être
remplacé. Une fois enregistré, actualiser `TD_Indicateurs` dans Power BI Desktop.

### L'ordre des ICP

Mettre des nombres dans la colonne choisie, de préférence espacés : `10`, `20`, `30`. Ils
sont triés comme des nombres. Un texte passe après les nombres, et un ICP sans valeur passe
à la fin, avec un message au journal.

### Les attributs

**Ajouter** crée une ligne qui relie un jeton `<<…>>` à une colonne de l'Excel, et
**Retirer** supprime la ligne choisie. C'est la même liste que dans la fenêtre
[Jetons disponibles](03-2-jetons.md#créer-et-modifier-un-attribut), qui permet aussi de
modifier les valeurs.

## Branches

![La page Branches](../ressources/images/reglages_branches.png)

Une **branche** applique les autres variations à l'intérieur d'une variation, par exemple
le PY dans le cumul annuel.

1. À gauche, cocher la variation qui devient une branche.
2. À droite, choisir la branche et décocher les variations qu'elle ne doit pas appliquer.
3. Cliquer **Enregistrer**, puis générer.

Avec `MTD` coché, la génération ajoute `Weight MTD`, puis `Weight MTD PY` :

```dax
Weight MTD PY = CALCULATE([Weight PY], DATESMTD('dim_Date'[Date]))
```

Une branche applique par défaut **toutes** les variations, y compris les autres branches :
avec YTD et MTD cochés, `Weight MTD YTD` existe aussi. Pour l'éviter, décocher `YTD` dans la
liste de MTD. Une variation ajoutée plus tard entre d'elle-même dans chaque branche.

### Envelopper ou recopier

| **Envelopper la variation Réel** | DAX de `Weight YTD PY` |
|---|---|
| Coché (défaut) | `CALCULATE([Weight PY], DATESYTD('dim_Date'[Date]))` |
| Décoché | `CALCULATE([Weight YTD], SAMEPERIODLASTYEAR('dim_Date'[Date]))` |

Les deux formes ne donnent pas toujours le même résultat : voir
[Envelopper ou recopier](03-1-variations.md#envelopper-ou-recopier-en-branche).

**Patron** définit l'enveloppe, avec `{variationRef}` pour la mesure enveloppée. Vide, il est
déduit du DAX de la branche. Il doit être rempli si ce DAX ne cite pas `{baseRef}`.

### Nom dans le segment

**Nom dans le segment** donne à la branche un autre nom dans un segment posé sur
`TD_Calculs_Branches[Libellé]`, par exemple `Cumulatif` pour `YTD`. Partout ailleurs, la
branche garde son nom : `Weight YTD`, son dossier, la colonne `Branche` des tables
paramètre. Vide : le nom de la branche. Dans le config : `"label": "Cumulatif"` dans la
branche.

**Hors branche, nom dans le segment**, sous la liste de gauche, fait de même pour ce qui
n'est dans aucune branche : `Réel` peut devenir `Période` dans le segment. Dans le config :
`"noBranch": { "label": "Période" }`. Voir [Les tables TD_Calculs](03-4-parametres-de-champ.md#les-tables-td_calculs-et-td_calculs_branches).

## Mesures cibles

![La page Mesures cibles](../ressources/images/reglages_cibles.png)

Une **cible** est une mesure écrite à la main dans Power BI, comme `Weight cible`.

1. Dans Power BI Desktop, créer une cible par ICP et les ranger dans un dossier dédié.
2. Ici, cliquer **Ajouter** et indiquer ce dossier.
3. Dans **Calcul (libellé)**, indiquer le nom affiché dans les paramètres de champ.
4. Dans [Variations](03-1-variations.md#portée), cocher **générer pour les cibles** sur
   les variations voulues.

Le nom de la cible doit commencer par celui de son ICP. Ne placer dans ce dossier que la
cible de départ, car le générateur crée le reste. Ce dossier doit être différent de
`sourceFolder`.

## Formats « delta »

![La page Formats delta](../ressources/images/reglages_delta.png)

Ces réglages s'appliquent aux variations dont `formatString` vaut `delta`. La ligne sous les
champs montre le résultat.

| Réglage | Dans `settings` | Rôle |
|---|---|---|
| **positif**, **négatif**, **zéro** | `deltaSymbols` | Le symbole placé devant la valeur |
| **repli sans format** | `deltaFallbackFormat` | Le format utilisé quand la mesure de base n'en a pas |

| Symboles | Affichage | Format pour une base `0.0` |
|---|---|---|
| `+`, `-`, vide | `+12,3`, `-12,3`, `0` | `+0.0;-0.0;0.0` |
| `▲ `, `▼ `, vide | `▲ 12,3`, `▼ 12,3`, `0` | `\▲ 0.0;\▼ 0.0;0.0` |

Power BI n'ajoute aucun signe tout seul : le `-` doit donc figurer ici. Avec une flèche, ne
pas en mettre, car la flèche porte déjà le sens.

---

← [1 La barre du haut](01-barre-du-haut.md) · [Sommaire](../README.md) · [3.1 Variations](03-1-variations.md) →
