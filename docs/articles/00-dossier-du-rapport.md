# 0 · Le dossier du rapport

[Documentation](../README.md) › **Le dossier du rapport** · voir aussi [La barre du haut](01-barre-du-haut.md), [⚙ Réglages](02-reglages.md)

Ce guide dit quels fichiers PBIdouille utilise, où il les cherche, et lesquels il écrit.

**La règle à retenir : tout se range dans le même dossier que le `.pbip`.** Rangés ainsi,
les fichiers sont trouvés sans aucun réglage.

## À quoi ressemble le dossier

```
Mon rapport\
  Ventes.pbip                 le fichier à ouvrir
  Ventes.Report\              les pages et les visuels
    figer.json                les visuels à figer, pour ce rapport
  Ventes.SemanticModel\       les tables et les mesures
  measures_config.json        ce que PBIdouille doit générer
  TD_Indicateurs.xlsx         la description des ICP
  propagation.json            qui copie le formatage de qui
  _backupsPBIdouille\         les sauvegardes
```

Seuls les trois premiers viennent de Power BI. PBIdouille sait créer tous les autres.

| Élément | À quoi il sert | D'où il vient | Obligatoire ? |
|---|---|---|---|
| `.pbip`, `.Report`, `.SemanticModel` | Le rapport et son modèle | Power BI Desktop | Oui |
| `measures_config.json` | Les variations, les branches, les paramètres de champ | PBIdouille le propose s'il manque | Pour l'onglet **Mesures** |
| `TD_Indicateurs.xlsx` | Les libellés, les couleurs et l'ordre des ICP | PBIdouille le propose s'il manque, ou Excel | Non, sauf pour ce qui s'en sert |
| `propagation.json` | La grille des sources de l'onglet Rapport | Écrit par le bouton **Enregistrer** de la grille | Non |
| `figer.json`, dans le `.Report` | Les cases cochées dans **Figer les mesures des visuels** | Écrit tout seul quand une case change | Non |
| `_backupsPBIdouille` | Les copies faites avant chaque écriture | Écrit tout seul | Non |

## Où PBIdouille cherche chaque fichier

### Le `.pbip`

C'est le seul fichier à choisir : bouton **📂** de la barre du haut. Il peut se trouver
n'importe où. L'app rouvre ensuite le dernier rapport utilisé.

Le `.pbip` indique son dossier `.Report`, et le rapport indique son modèle. Les noms n'ont
donc pas besoin de se ressembler. Le survol du bouton **📂** montre les deux dossiers.

### `measures_config.json`

1. Si un autre fichier a été choisi avec le bouton **📄**, c'est celui-là. Ce choix est
   retenu pour ce rapport.
2. Sinon, c'est `measures_config.json`, à côté du `.pbip`.

Quand rien n'est trouvé, le bouton **📄** devient jaune et l'onglet **Mesures** propose d'en
[créer un](01-barre-du-haut.md#un-rapport-sans-config).

### `TD_Indicateurs.xlsx`

Son emplacement se règle dans **⚙ Réglages → Excel des indicateurs → Fichier** :

| Dans **Fichier** | Le classeur lu |
|---|---|
| `TD_Indicateurs.xlsx` (valeur de départ) | À côté du `.pbip` |
| `Excel\Indicateurs.xlsx` | Dans le sous-dossier `Excel`, à côté du `.pbip` |
| `D:\Commun\Indicateurs.xlsx` | Exactement à cet endroit |

Quand le classeur manque, une ligne jaune de l'onglet **Mesures** montre le chemin attendu
et propose de le [créer](01-barre-du-haut.md#un-config-sans-td_indicateurs).

> **Le classeur est lu deux fois, par deux programmes.** PBIdouille le lit au chemin
> ci-dessus. Power BI le lit au chemin écrit dans sa propre requête (Power Query). Déplacer
> le fichier demande donc de changer **les deux** chemins.

### `propagation.json` et `figer.json`

`propagation.json` est toujours à côté du dossier `.Report`, donc en général à côté du
`.pbip`. Les copies d'un rapport rangées dans un même dossier le partagent.

`figer.json` est **dans** le dossier `.Report` : chaque copie du rapport a le sien. Leur
emplacement ne se règle pas.

### La bibliothèque de variations

`catalogue_variations.json` sert à reprendre une variation d'un rapport à l'autre. Elle
n'appartient à aucun rapport : un seul fichier pour toute l'app, choisi avec le bouton
**Bibliothèque…** de l'onglet Mesures. Elle est facultative, et peut être sur un disque
partagé. La génération ne la lit jamais : elle ne lit que le `measures_config.json`.

## Plusieurs rapports dans un dossier

| Situation | Comment ranger |
|---|---|
| Plusieurs versions du **même** rapport | Dans le **même** dossier : elles partagent le config, l'Excel, la grille et les visuels à figer |
| Des rapports **différents** | **Un dossier par rapport**, sinon ils partagent ces fichiers par erreur |

Un exemple avec l'outil à côté des rapports :

```
Power BI\
  PBIdouille\                 l'outil : app.py et son code
  PowerBI\
    Ventes\                   un rapport, avec ses fichiers
    Stocks\                   un autre rapport, avec les siens
    catalogue_variations.json
```

L'outil et les rapports restent dans des dossiers séparés : remplacer l'outil par une
version plus récente ne touche alors à aucun rapport. `PowerBI` est le dossier proposé au
départ, mais un rapport rangé ailleurs s'ouvre aussi bien.

## Un modèle partagé, dans un autre dossier

Un rapport peut utiliser un modèle rangé ailleurs que lui. Rien ne change pour le config ni
pour `TD_Indicateurs.xlsx` : ils restent à côté du `.pbip`.

Une seule différence : les sauvegardes d'une génération sont à côté du **modèle**. La fenêtre
**🕘 Restaurer une sauvegarde…** les montre quand même, marquées `[modèle partagé]`. En
restaurer une change le modèle pour **tous** les rapports qui l'utilisent.

Avec une **connexion live**, le modèle n'est pas sur le disque : PBIdouille ne peut ni le
lire ni y générer de mesures.

## Ce que PBIdouille écrit

| Action | Fichiers modifiés |
|---|---|
| **Générer les mesures** | Le dossier `.SemanticModel` |
| **Propager**, **Colorer**, **Figer les mesures** | Le dossier `.Report` |
| Supprimer dans **ChopChop** | Le dossier `.SemanticModel` |
| **Sauvegarder** dans Mesures, **Enregistrer** dans ⚙ Réglages | `measures_config.json` |
| Modifier les couleurs ou les attributs des ICP, éditer les indicateurs | `TD_Indicateurs.xlsx`, qui doit être fermé dans Excel |

Avant de toucher au rapport, au modèle ou à l'Excel, l'outil range une copie dans
`_backupsPBIdouille`. Pour le config, l'ancienne version devient `measures_config.json.bak`.
`propagation.json` et `figer.json` ne sont pas sauvegardés.

## Déplacer, copier ou partager un rapport

**Copier le dossier entier** : tout suit, sauvegardes comprises. Ensuite :

1. Rouvrir le `.pbip` avec **📂**, à son nouvel emplacement.
2. Si le config avait été choisi avec **📄**, le choisir à nouveau.
3. Dans Power BI, vérifier les chemins des sources, dont celui de `TD_Indicateurs.xlsx`.

Pour un partage, `_backupsPBIdouille` et les fichiers `.bak` peuvent être retirés. Sans
`_backupsPBIdouille`, les anciennes sauvegardes ne peuvent plus être restaurées.

## Un fichier introuvable

| Ce qui s'affiche | Quoi faire |
|---|---|
| Le bouton **📄** est jaune | Mettre `measures_config.json` à côté du `.pbip`, ou cliquer pour le choisir |
| « L'Excel des indicateurs est introuvable » | Vérifier **Fichier** dans ⚙ Réglages, ou créer le classeur |
| « Le modèle que déclare le rapport est introuvable » | Remettre le dossier `.SemanticModel` à sa place |
| « ⚠ Bibliothèque introuvable » | Cliquer **Bibliothèque…** pour en choisir une, ou l'ignorer |

Un fichier ajouté pendant que l'app est ouverte se voit après **↻ Tout recharger**.

---

[Sommaire](../README.md) · [1 La barre du haut](01-barre-du-haut.md) →
