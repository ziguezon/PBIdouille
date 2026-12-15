# Documentation de PBIdouille

PBIdouille écrit ce qui se répète dans un rapport Power BI au format PBIP, directement dans
ses fichiers : les mesures dérivées de chaque ICP, les tables paramètre de champ, le
formatage recopié d'un ICP vers les autres, et le ménage de ce que plus rien n'utilise.

Cette page en fait le tour en images, puis renvoie au détail. Chaque numéro de la capture
est celui d'un article, et les articles se lisent dans cet ordre. Le 0, absent de la capture,
dit où ranger les fichiers.

![PBIdouille, chaque élément numéroté](ressources/images/vue_d_ensemble.png)

| N° | Article | Ce qu'on y fait |
|---|---|---|
| 0 | [Le dossier du rapport](articles/00-dossier-du-rapport.md) | Où ranger le `.pbip`, `measures_config.json` et `TD_Indicateurs.xlsx`, et où l'outil les cherche |
| 1 | [La barre du haut](articles/01-barre-du-haut.md) | Changer de rapport, restaurer une sauvegarde, tout recharger |
| 2 | [⚙ Réglages](articles/02-reglages.md) | Génération, Excel des indicateurs, branches, cibles, formats delta |
| 3 | **Mesures** | Les variations et ce qu'elles génèrent |
| 3.1 | [Variations](articles/03-1-variations.md) | Créer une mesure, et ce que chaque réglage change dans Power BI |
| 3.2 | [Les jetons](articles/03-2-jetons.md) | `{base}`, `<<attributs>>` de TD_Indicateurs, et où chacun se règle |
| 3.3 | [Arbre des mesures](articles/03-3-arbre-des-mesures.md) | Tout ce que la génération produira, et le DAX final |
| 3.4 | [Paramètres de champ](articles/03-4-parametres-de-champ.md) | Les tables d'un segment, et ce qu'elles contiendront |
| 3.5 | [JSON brut](articles/03-5-json-brut.md) | Modifier directement `measures_config.json` |
| 4 | [Rapport](articles/04-rapport.md) | Propager le formatage d'un ICP vers les autres, colorer les matrices |
| 5 | [Sources de données](articles/05-sources-de-donnees.md) | La vue Par source de la Radiographie : d'où vient chaque table, ce qui en dépend, ce qui manque sur ce poste |
| 6 | [Radiographie 🩻](articles/06-radiographie.md) | Comprendre un rapport : ICP, visuels, filtres, colonnes |
| 6.1 | [Lignage](articles/06-1-lignage.md) | Tout le rapport en un graphe, de la source et son connecteur jusqu'à la page |
| 7 | [Wireframe](articles/07-wireframe.md) | Organiser les visuels d'une page |
| 8 | [ChopChop](articles/08-chopchop.md) | Repérer ce que plus rien n'utilise |

---

## Le tour en images

Les diapos du [guide de démarrage](PBIdouille%20-%20Guide%20de%20demarrage%20rapide.pptx).
L'app les montre aussi : bouton **Guide** de la barre du haut, et liens **▣ Schéma** là où
chaque notion sert.

### Un rapport, quatre onglets

![Diapo du guide : Un rapport, quatre onglets](ressources/guide/coup-d-oeil.png)

Tout se passe dans quatre onglets, qui travaillent sur le même rapport. **Mesures** crée
les variations de chaque ICP et les tables paramètre de champ. **Rapport** recopie le
formatage d'un ICP vers les autres. **Radiographie** fait la carte d'un rapport, pour le
comprendre, et dit d'où vient chaque table. **ChopChop** repère ce que plus rien n'utilise.

Un cinquième onglet, [Wireframe](articles/07-wireframe.md), déplace et aligne les visuels d'une
page. La diapo ne le montre pas encore.

### Avant de commencer

![Diapo du guide : Avant de commencer](ressources/guide/avant-de-commencer.png)

Le rapport doit être au format **PBIP**. Power BI Desktop peut rester ouvert pendant une
écriture, mais il ne relit les fichiers qu'à l'ouverture, et **enregistrer dans Desktop
après une écriture efface ce que PBIdouille vient d'écrire**. D'où trois gestes :

1. Avant d'écrire, enregistrer son travail dans Desktop.
2. Écrire avec PBIdouille.
3. Fermer Desktop **sans enregistrer**, puis rouvrir le `.pbip` : les changements y sont.

### Ouvrir un rapport

![Diapo du guide : Lancer l'app et ouvrir un rapport](ressources/guide/lancer.png)

La barre du haut est la même partout : elle choisit le rapport et son config, et donne
accès aux réglages, aux sauvegardes et au journal.

→ [1 La barre du haut](articles/01-barre-du-haut.md) · [2 ⚙ Réglages](articles/02-reglages.md)

### Mesures : les variations

![Diapo du guide : Comment les variations se ramifient](ressources/guide/variations.png)

Une **variation** s'écrit une fois, comme `7d avg` ou `PY`, et PBIdouille en génère une
mesure pour chaque ICP. Une **branche**, comme YTD, applique ensuite les autres variations à
l'intérieur d'elle-même. L'arbre des mesures montre tout ce qui sera produit, avant
d'écrire.

→ [3.1 Variations](articles/03-1-variations.md) · [3.3 Arbre des mesures](articles/03-3-arbre-des-mesures.md)

### Mesures : les jetons

![Diapo du guide : Les jetons à connaître](ressources/guide/jetons.png)

Les **jetons** sont les parties du DAX qui changent d'un ICP à l'autre : `{baseRef}` devient
`[Weight]`, `<<unite>>` devient la valeur de la colonne `unite` de TD_Indicateurs.

→ [3.2 Les jetons](articles/03-2-jetons.md)

### Mesures : les paramètres de champ

![Diapo du guide : Ce que reçoivent les paramètres de champ](ressources/guide/parametres-de-champ.png)

Les tables paramètre de champ permettent de choisir, dans un segment, quelle mesure un
visuel affiche. PBIdouille les remplit avec les ICP, leurs cibles et leurs variations.

→ [3.4 Paramètres de champ](articles/03-4-parametres-de-champ.md)

### Mesures : générer

![Diapo du guide : Générer les mesures](ressources/guide/generer.png)

La génération écrit les mesures et les tables paramètre dans le modèle. L'aperçu, coché par
défaut, montre tout sans rien écrire.

→ [3.1 Variations, sauvegarder puis générer](articles/03-1-variations.md#7-sauvegarder-puis-générer)

### Rapport : propager le formatage

![Diapo du guide : Comment le formatage se propage](ressources/guide/propagation.png)

Le formatage se fait une fois sur un ICP **gabarit** dans Power BI Desktop. La propagation le
recopie sur les mesures équivalentes des autres ICP, visuel par visuel. L'onglet colore
aussi les matrices.

![Diapo du guide : Propager et colorer](ressources/guide/propager-colorer.png)

→ [4 Rapport](articles/04-rapport.md)

### Sources de données

Le guide n'a pas de diapo pour cette vue de la Radiographie. Elle dit d'où vient chaque
table du rapport (Excel, CSV, base ODBC ou serveur SQL), combien de mesures, de filtres et
de visuels en dépendent, et signale un fichier local introuvable sur ce poste.

→ [5 Sources de données](articles/05-sources-de-donnees.md)

### Radiographie : comprendre un rapport

![L'onglet Radiographie, vue Par page](ressources/images/radiographie_pages.png)

Cet onglet montre quels ICP sont affichés et où, à quelles mesures de base et à quelles
colonnes mène chaque mesure, et ce qui filtre chaque visuel : filtres, segments,
interactions. Il ne s'appuie sur rien de PBIdouille ;
il lui faut un modèle local (TMDL) et un rapport au format PBIR.

→ [6 Radiographie](articles/06-radiographie.md)

### Lignage : de la source à la page

![Le lignage d'un rapport, rien de choisi](ressources/images/lignage_ensemble.png)

Le lignage dessine tout le rapport en un graphe : les sources et leurs connecteurs (SQL
Server, SharePoint, CSV, API web...), les requêtes Power Query en chaîne, les tables
calculées, les mesures, les filtres, les visuels et les pages. Un clic sur une boîte allume
d'où elle vient et ce qui en dépend : d'où vient le chiffre d'un visuel, ce que touche une
source.

→ [6.1 Lignage](articles/06-1-lignage.md)

### ChopChop : le ménage

![Diapo du guide : ChopChop : ce que plus rien n'utilise](ressources/guide/chopchop.png)

ChopChop liste les mesures, colonnes et tables que plus rien n'utilise dans ce rapport et
son modèle, et exporte la liste. Un autre rapport branché sur le même modèle est à
vérifier à part.

→ [8 ChopChop](articles/08-chopchop.md)

### Les filets de sécurité

![Diapo du guide : Les filets de sécurité](ressources/guide/filets.png)

Chaque écriture est précédée d'une sauvegarde, et le journal raconte tout ce que l'outil
fait. **🕘 Restaurer une sauvegarde…** les liste, fichier par fichier.

→ [Restaurer une sauvegarde](articles/01-barre-du-haut.md#restaurer-une-sauvegarde)

### En cas de pépin

![Diapo du guide : En cas de pépin](ressources/guide/pepin.png)

Les quatre problèmes les plus fréquents, et quoi faire. Le journal, dans la colonne de
droite (bouton **🚀 Lancements**), dit presque toujours pourquoi une mesure n'a pas été
générée.

---

## Aussi

- [Le guide de démarrage](PBIdouille%20-%20Guide%20de%20demarrage%20rapide.pptx), en PowerPoint
- [La référence technique](../README.md)
- `ressources/` : les images, les diapos exportées et les scripts qui les fabriquent

→ Commencer la lecture : [0 Le dossier du rapport](articles/00-dossier-du-rapport.md)
