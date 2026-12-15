# 4 · Rapport

[Documentation](../README.md) › **Rapport** · voir aussi [Paramètres de champ](03-4-parametres-de-champ.md), [ChopChop](08-chopchop.md)

L'onglet **Rapport** recopie le formatage d'un ICP vers les autres, et colore les
matrices par ICP. Il agit sur les visuels du rapport, pas sur le modèle.

![L'onglet Rapport](../ressources/images/rapport_onglet.png)

## Pourquoi propager

Dans un visuel piloté par un paramètre de champ, un formatage conditionnel, un titre ou
une étiquette est rattaché à **une mesure précise**. Quand le segment passe à un autre
ICP, ce réglage ne s'applique plus.

La propagation règle ce problème : le formatage se fait une fois sur un ICP **gabarit**
dans Power BI Desktop, puis PBIdouille le recopie sur les mesures équivalentes des
autres ICP.

![Diapo du guide : Comment le formatage se propage](../ressources/guide/propagation.png)

## Propager le formatage

1. Dans Power BI Desktop, formater l'ICP gabarit et **enregistrer**. Desktop peut rester
   ouvert.
2. Dans **Rapport**, cliquer **Grille des sources…** et choisir le **gabarit de base**.
3. Cliquer **Enregistrer** dans la grille, puis fermer la fenêtre.
4. Cocher les **branches** à traiter.
5. Choisir la **portée** : tout le rapport par défaut, ou une page, ou un visuel (voir
   plus bas).
6. Laisser **Aperçu (dry-run)** coché, cliquer **Propager** et lire le journal.
7. Décocher **Aperçu (dry-run)**, cliquer **Propager** et confirmer.
8. Fermer Desktop **sans enregistrer**, puis rouvrir le `.pbip`. Enregistrer à ce moment
   effacerait la propagation.

**Verbeux** ajoute le détail de la recherche au journal. Sans grille enregistrée, la
propagation refuse de démarrer : PBIdouille ne choisit jamais le gabarit à la place de
l'utilisateur.

![Diapo du guide : Propager et colorer](../ressources/guide/propager-colorer.png)

### Propager sur une page ou un visuel

La ligne **Portée** borne la propagation. Par défaut, elle passe sur **tout le rapport**.

| Choix | Ce qui est traité |
|---|---|
| **Tout le rapport** | Tous les visuels, comme avant. |
| Une page, **Toute la page** | Les visuels de cette page seulement. |
| Une page, puis un visuel | Ce visuel seulement. |

Les visuels sont listés par leur titre, ou par leur type quand ils n'en ont pas, dans
l'ordre de lecture de la page. Un visuel masqué porte la mention `[masqué]`.

Hors de la portée, rien n'est lu, écrit ni nettoyé. Chaque visuel ne copie le formatage
qu'à l'intérieur de lui-même : borner la portée ne change donc pas ce que reçoit un
visuel traité. Cela sert à retoucher une page sans repasser sur tout un gros rapport, ou à
essayer une grille sur un seul visuel avant de la lancer partout.

La confirmation et le journal rappellent la portée. Si la page ou le visuel choisi
n'existe plus, rien n'est propagé et le journal le dit. **Propager puis colorer** colore
toujours tout le rapport : la portée ne vaut que pour la propagation.

### Vers les branches seulement

Quand les visuels sont montés **un par ICP**, sans paramètre de champ, chacun a déjà son
formatage, réglé à la main sur le Réel. Aucun gabarit n'a de sens : il ne reste qu'à
recopier ce Réel sur les branches (YTD...).

Le bouton **Vers les branches seulement** fait cela pour chaque ICP à la fois :

- le formatage du Réel de chaque ICP est recopié sur **ses** branches cochées ;
- rien ne passe d'un ICP à un autre ;
- la grille des sources n'est pas lue, et n'a pas besoin d'exister.

Une variation suit sa branche : un réglage sur `Weight PY` arrive sur `Weight YTD PY`. Un
réglage changé sur le Réel met sa face YTD à jour au passage suivant. Un réglage posé
**seulement** sur une branche y reste.

La **portée**, l'**aperçu**, la confirmation et la sauvegarde sont ceux de **Propager**.
Sans branche cochée, rien n'est lancé.

### Partir d'une branche : la face maîtresse

Par défaut, le formatage part du **Réel** et descend sur les branches. Un rapport monté
sur les mesures YTD, puis mis en paramètre de champ (voir **Mettre en paramètre**, plus
bas), porte au contraire son formatage sur ses mesures YTD.

La liste **Face maîtresse** choisit la face qui irrigue les autres :

| Face maîtresse | Ce qui est recopié |
|---|---|
| **Réel** (par défaut) | Le formatage du Réel, sur les branches cochées. |
| **YTD** | Le formatage de YTD, sur le Réel et les autres branches cochées. |

Le choix vaut pour **Propager** et **Vers les branches seulement**. Avec une face
maîtresse, **Vers les branches seulement** part même sans branche cochée.

Seuls les visuels qui ne montrent **que** cette face la suivent. Un graphique qui trace
la ligne Réel et la ligne YTD garde le Réel pour maître : y recopier YTD restylerait la
ligne Réel. Le journal compte ces visuels. Un réglage qui n'existe que sur une autre
face y reste. Un autre rapport ouvert repart du Réel.

### Ce que la propagation fait

- Elle aligne chaque case de la grille sur sa source. Ce que la source porte est
  recopié, et **ce qu'elle ne porte plus est retiré**.
- Elle ne touche pas un visuel où la source n'a aucun réglage.
- Elle n'écrit jamais une référence vers une mesure absente du modèle.
- Elle laisse aux **couleurs des matrices** leurs propres réglages.

Une couleur de série posée à la main sur un autre ICP est donc remplacée par celle de sa
source. Pour garder un réglage propre à un ICP, mettre sa case **À la main**.

Chaque visuel modifié est sauvegardé avant l'écriture. La restauration se fait depuis
[🕘 Restaurer une sauvegarde…](01-barre-du-haut.md#restaurer-une-sauvegarde).

![Diapo du guide : La carte se propage aussi](../ressources/guide/propagation-carte.png)

## La grille des sources

La grille répond à une question : **de quel ICP chaque ICP copie-t-il le formatage de
chaque variation ?** Les lignes sont les ICP, les colonnes sont les variations.

![La grille des sources](../ressources/images/rapport_grille.png)

Une colonne couvre toutes les branches : la colonne `PY` vaut pour `Weight PY` et
`Weight YTD PY`. Sur une carte, le détail d'une étiquette a sa propre colonne, juste
après elle. Tant qu'aucune règle ne la vise, il suit son étiquette.

![Diapo du guide : Qui copie qui : gabarits et groupes](../ressources/guide/gabarits.png)

### Les niveaux de règles

| Niveau | Où le régler | Effet |
|---|---|---|
| **Case** | La case d'un ICP | Cet ICP, pour cette variation |
| **Groupe, par variation** | La ligne du groupe | Tous les ICP du groupe, pour cette variation |
| **Gabarit du groupe** | Menu **Groupes** | Ce que les ICP du groupe copient par défaut |
| **Tous les ICP** | La ligne **Tous les ICP** | Un gabarit pour cette variation, pour tout le monde |
| **Gabarit de base** | En haut de la fenêtre | Tout ce qu'aucune autre règle ne décide |

La première règle de cette liste qui répond l'emporte.

Un gabarit de groupe se pose **par-dessus** la base : il en reçoit d'abord tout, puis ses
propres réglages l'emportent, propriété par propriété. Dans Desktop, il suffit donc d'y
formater ce qui distingue le groupe. Un groupe **indépendant** ne reçoit rien de la base.

![Diapo du guide : Qui l'emporte, variation par variation](../ressources/guide/regles.png)

### Lire une case

| Texte | Signification |
|---|---|
| **Gabarit** | Formaté à la main dans Desktop, et copié par d'autres ICP |
| **Gabarit sur la base** | Gabarit de groupe, qui reçoit d'abord la base |
| **À la main** | Rien n'y est copié : l'ICP garde son formatage |
| Un nom d'ICP | La case copie cet ICP. En gras, la règle est posée sur cette ligne |
| **pas de mesure** | Cet ICP n'a pas cette variation |
| **non propagé** | Aucune règle ne s'applique |
| Coin orange | Du formatage serait retiré, et l'infobulle dit pourquoi |

### Modifier la grille

Sélectionner des cases par glissement, ou avec un en-tête de ligne ou de colonne, puis :

| Action | Effet |
|---|---|
| **Copier depuis** + **Appliquer** | Les cases copient l'ICP choisi |
| **À la main** | Les cases ne copient plus rien |
| **Retirer la règle** | Les cases suivent de nouveau la règle plus large |

Ces actions sont aussi au clic droit. **Groupes** permet de créer un groupe avec les ICP
sélectionnés, d'y ajouter ou d'en retirer des ICP, de choisir son gabarit, de le rendre
indépendant, de le renommer ou de le supprimer.

**Enregistrer** écrit `propagation.json` à côté du `.pbip`. Ce fichier est partagé par
tous les rapports du dossier.

Certaines combinaisons sont refusées, avec l'ICP en cause : une copie de copie, une
source inconnue, un ICP dans deux groupes, ou le gabarit de base placé dans un groupe.

## Colorer les matrices

**Colorer** donne à chaque colonne d'une matrice la couleur de son ICP, lue dans
TD_Indicateurs.

1. Dans **Aperçu & édition des couleurs…**, donner une couleur de fond et de texte à
   chaque ICP, puis cliquer **Enregistrer dans l'Excel**.
2. Dans Desktop, sur la matrice voulue, appliquer à la main sur **un** ICP un fond **et**
   un texte, avec l'option `Specific column`. Ce gabarit désigne la matrice à traiter.
3. Enregistrer dans Desktop, qui peut rester ouvert.
4. Laisser **Aperçu (dry-run)** coché, cliquer **Colorer** et lire le journal.
5. Décocher **Aperçu (dry-run)**, cliquer **Colorer** et confirmer.
6. Fermer Desktop **sans enregistrer**, puis rouvrir le `.pbip`.

![L'éditeur des couleurs par ICP](../ressources/images/rapport_couleurs.png)

- Les colonnes `couleur_fill` et `couleur_text` sont créées dans l'Excel si elles
  manquent. Une ancienne colonne `couleur` n'est pas touchée.
- Une matrice sans gabarit de couleur est ignorée.
- Un gabarit qui n'a qu'un fond ne colore que le fond, et le journal le signale.
- Seules les colonnes des ICP changent de couleur. Une couleur posée à la main sur une
  autre colonne de la matrice reste.

Chaque matrice modifiée est sauvegardée avant l'écriture. La restauration se fait depuis
[🕘 Restaurer une sauvegarde…](01-barre-du-haut.md#restaurer-une-sauvegarde).

L'Excel et ses colonnes se règlent dans
[⚙ Réglages → Excel des indicateurs](02-reglages.md#excel-des-indicateurs), et le lien **Se règle dans ⚙ Réglages** y mène directement.

### L'éditeur des couleurs

**Aperçu & édition des couleurs…** écrit dans l'Excel, pas dans le rapport.

- **Effacer** puis **Enregistrer dans l'Excel** vide la cellule, de fond ou de texte.
- Seules les couleurs modifiées sont écrites, et chaque ICP est retrouvé par sa clé au
  moment d'enregistrer. Un tri du classeur, ou une autre colonne modifiée entre-temps,
  est donc respecté.
- Un ICP qui n'a plus exactement une ligne dans l'Excel arrête l'enregistrement, sans
  rien écrire.
- Le classeur est sauvegardé avant l'écriture, et se restaure comme le reste.

## Propager puis colorer

**Propager puis colorer** lance les deux, dans cet ordre, avec les cases **Aperçu** de
chaque section. Une écriture réelle demande une confirmation.

## Figer les mesures des visuels

Monter un visuel avec un paramètre de champ va vite. Mais un clic dans ce visuel choisit
un ICP pour **tous** les visuels du même paramètre. **Figer** remplace le paramètre par
ses vraies mesures : le clic filtre alors les autres visuels normalement.

1. Dans Power BI Desktop, afficher les bonnes mesures et **enregistrer**.
2. Dans **Rapport**, cocher une page ou des visuels dans la liste.
3. Laisser **Aperçu (dry-run)** coché, cliquer **Figer les mesures** et lire le journal :
   il nomme les mesures gardées et les filtres retirés.
4. Décocher **Aperçu (dry-run)**, cliquer **Figer les mesures** et confirmer.
5. Fermer Desktop **sans enregistrer**, puis rouvrir le `.pbip`.

Les visuels non cochés gardent leur paramètre. Le formatage par mesure reste en place.

### Les cases sont gardées

Cocher une seule fois suffit. Les cases s'enregistrent toutes seules dans `figer.json`,
dans le dossier `.Report`. Chaque copie du rapport a donc **ses** cases, même quand
plusieurs copies sont dans le même dossier :

- copier le dossier `.Report` emporte ses cases ;
- un rapport qui n'a pas encore ce fichier part de son état : ses visuels déjà figés sont
  cochés, les autres non.

Les versions précédentes gardaient un seul `figer.json` à côté du `.pbip`. Il n'est plus lu,
et le journal le signale. Il peut être supprimé.

| Cases | Ce qui sera figé |
|---|---|
| Une page cochée | Tous ses visuels à paramètre, y compris ceux ajoutés plus tard. |
| Une page cochée, sauf un visuel | Toute la page, sauf ce visuel. |
| Des visuels cochés | Ces visuels seulement. |

La colonne **État** dit ce qui ne suit pas encore sa case : `paramètre, à figer` ou
`figé, décoché`.

**Clic droit** sur une ligne (ou plusieurs) : figer ou revenir au paramètre pour ces lignes
seulement, sans changer les cases.

### Revenir en arrière

**Revenir au paramètre** remet le paramètre et ses filtres. Le formatage et les mesures
ajoutés entre-temps restent. Le retour est gardé dans le visuel : aucun fichier à part.
Les cases ne changent pas : **Figer les mesures** refige les mêmes visuels ensuite.

| Le journal dit | Pourquoi |
|---|---|
| Moins de mesures affichées que selon les filtres | Un segment en choisit une partie. Seules les mesures affichées sont figées. |
| Des mesures lisent le choix fait dans le paramètre | Une couleur « ICP choisi », par exemple, ne sait plus quel ICP est choisi. |
| Le paramètre sert aussi dans un autre puits | Une matrice avec **Calcul** en lignes ne peut pas être figée. |
| Un signet cite ce visuel | Le signet est à mettre à jour dans Desktop. |

Un paramètre qui choisit des **colonnes**, comme un axe de dates, n'est jamais figé.

### Mettre en paramètre un visuel monté sur des mesures

**Revenir au paramètre** ne sert qu'aux visuels figés par PBIdouille. Un visuel monté
directement sur des mesures, des cartes YTD par exemple, n'a pas de paramètre à
retrouver. **Mettre en paramètre** lui en donne un :

- ses mesures qui sont dans une table paramètre laissent la place à ce paramètre, à la
  même position et dans l'ordre du paramètre ;
- le visuel est filtré sur leurs **Indicateur** et **Calcul**, mais **pas** sur leur
  **Branche** : c'est le segment qui la choisira ;
- les mesures hors paramètre restent à côté, et le formatage reste sur les mesures
  montrées.

La liste les montre avec l'état `mesures`. Le bouton agit sur les lignes **surlignées**
(un clic sur un visuel ou une page), pas sur les cases : les cases disent ce que
**Figer les mesures** fige, et figer un visuel mis en paramètre lui retirerait sa
bascule. Le clic droit propose aussi **Mettre en paramètre**.

Pour faire basculer des cartes YTD vers le Réel :

1. Dans **Rapport**, surligner les cartes (ou leur page) dans la liste de **Figer les
   mesures des visuels**.
2. Laisser **Aperçu (dry-run)** coché, cliquer **Mettre en paramètre** et lire le
   journal : il nomme le paramètre, les filtres ajoutés et les branches au choix.
3. Décocher **Aperçu (dry-run)**, cliquer **Mettre en paramètre** et confirmer.
4. Dans la section de propagation, choisir **YTD** comme **Face maîtresse**, borner la
   **portée** à la page des cartes, puis cliquer **Vers les branches seulement** (ou
   **Propager**). Le formatage des mesures YTD descend sur le Réel.
5. Fermer Desktop **sans enregistrer**, puis rouvrir le `.pbip`.
6. Poser un segment à **sélection unique** sur `TD_Calculs_Branches[Libellé]` (voir
   [3.4 Paramètres de champ](03-4-parametres-de-champ.md)). Sans choix, le visuel montre
   toutes les branches à la fois.

| Le journal dit | Pourquoi |
|---|---|
| Ses mesures sont de branches différentes | Un paramètre filtré ne montre qu'une branche à la fois. |
| Le paramètre montrerait aussi… | Filtré sur ces Indicateur et Calcul, il donnerait des mesures en plus (`Weight YTD` et `Steps YTD PY` amènent aussi `Weight YTD PY`). |
| Plusieurs puits portent des mesures d'un paramètre | Un graphique combiné, par exemple : à faire à la main. |
| Coché dans « Figer les mesures » | **Figer les mesures** le remettrait sur ses mesures : décocher sa case. |
| Pas d'autre branche pour ces mesures | Le paramètre est posé, mais il n'y a rien à faire basculer. |

Les tables paramètre essayées sont celles du config, la principale d'abord. La première
qui porte exactement les mesures du visuel est retenue.

---

← [3.5 JSON brut](03-5-json-brut.md) · [Sommaire](../README.md) · [5 Sources de données](05-sources-de-donnees.md) →
