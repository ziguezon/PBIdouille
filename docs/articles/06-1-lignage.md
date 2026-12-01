# 6.1 · Lignage

[Documentation](../README.md) › [Radiographie](06-radiographie.md) › **Lignage** · voir aussi [Sources de données](05-sources-de-donnees.md)

Le **lignage** est la première vue de l'onglet Radiographie. Il dessine tout le rapport en
un graphe, de la source de données jusqu'à la page. Il sert à comprendre un rapport :

- d'où vient le chiffre d'un visuel ;
- ce qui dépend d'une source, d'une table ou d'une mesure ;
- quelles sources sert une page.

Les images de cet article viennent d'un rapport fictif, **Le Fournil**, une chaîne de
boulangeries. Ses données viennent de SQL Server, de SharePoint, d'un dossier de CSV, d'une
API web, d'OData, d'ODBC et de classeurs Excel, et il a six pages.

Comme le reste de la Radiographie, le lignage ne lit que les fichiers du projet : le modèle
au format TMDL et le rapport au format PBIR. Il ne modifie rien.

## Lire le graphe

![Le lignage du Fournil, rien de choisi](../ressources/images/lignage_ensemble.png)

Le graphe se lit de gauche à droite, ou de haut en bas (menu **Affichage**). Chaque colonne
est une **bande** :

| Bande | Contenu |
|---|---|
| **Sources** | Les serveurs, bases, fichiers, dossiers et adresses web que lit le modèle |
| **Power Query** | Les tables qui lisent une source, et les requêtes partagées, y compris celles qui ne font qu'en reprendre une autre et les requêtes-fonctions |
| **Tables calculées** | Les tables écrites en DAX qui en lisent d'autres |
| **Mesures** | Une boîte par base : la mesure de base et ses variations ; une mesure seule a sa boîte |
| **Paramètres de champ** | Les tables qui proposent des mesures à un segment |
| **Filtres et segments** | Les filtres du volet qui ont une valeur, et les segments |
| **Visuels** | Les visuels, rangés par page |
| **Pages** | Les pages du rapport : chaque visuel mène à la sienne |

Le liseré de couleur d'une boîte dit sa bande. Sa deuxième ligne dit ce qu'elle est : le
connecteur d'une source, `requête partagée`, `table calculée (DAX)`, le nombre de mesures
d'une base, la page d'un visuel.

### Les liens

Un lien relie ce qui est lu à ce qui le lit :

- une source aux requêtes qui la lisent ;
- une table aux mesures dont le DAX la cite ;
- une base aux visuels qui l'affichent ;
- un filtre aux visuels qu'il filtre ;
- un visuel à sa page.

Un lien qui saute une colonne passe entre ses boîtes, jamais à travers. Les liens qui vont
vers une même boîte lointaine se rejoignent dès la sortie de leur colonne, puis font le
trajet ensemble, en un seul trait. Plus un trait porte de liens, plus il est clair : un
tronc de cinq liens se voit de loin. Son infobulle les nomme.

## Les sources et leurs connecteurs

![Une source SQL Server choisie : ses requêtes, ses tables calculées et ses mesures](../ressources/images/lignage_source.png)

Chaque boîte de la bande **Sources** est une source distincte. Sa première ligne la nomme,
sa deuxième dit son connecteur :

| Connecteur | Ce que la boîte nomme | Exemple |
|---|---|---|
| **SQL Server** | Le serveur et la base | `Serveur = srv-fournil · Fournil` |
| **SharePoint** | Le site | `https://fournil.example.com/sites/finance` |
| **Dossier** | Le dossier | `caisses` |
| **CSV**, **Excel** | Le fichier | `Objectifs 2026.xlsx` |
| **JSON**, **OData** | L'adresse | `https://api.example.com` |
| **ODBC** | La chaîne de connexion | `dsn=Paie` |

Quand un connecteur reçoit un **paramètre** Power Query, la boîte montre le paramètre et
sa valeur, comme `Serveur = srv-fournil`. Deux bases du même serveur font deux sources.

La bande **Power Query** suit la chaîne des requêtes. Une requête qui en lit une autre se
place une colonne plus loin, avec un trait entre les deux. Dans l'image, la source
`Fournil` mène à `Ventes brutes`, reprise par `Ventes nettoyées`, reprise par la table
`Ventes`. La source mène aussi à `Retours`, une table chargée par une requête SQL écrite à
la main : sa boîte dit `requête SQL`.

Une requête qui appelle une **requête-fonction** la lit aussi. Ainsi `Caisses brutes`
liste les fichiers du dossier `caisses` et appelle `fnLireCaisse` sur chacun, et
`fnLireCaisse` lit le CSV. La chaîne va donc de la source à la requête finale, même à
travers une requête qui n'a pas de connecteur à elle.

La vue **Par source** donne le détail de chaque source, en liste : voir
[Sources de données](05-sources-de-donnees.md).

## Choisir une boîte : sa chaîne

Un clic sur une boîte allume sa **chaîne** et éteint le reste :

| Couleur | Ce que c'est |
|---|---|
| **Vert** | L'amont : ce dont la boîte vient (ses sources, ses tables, les mesures qu'elle reprend) |
| **Orange** | L'aval : ce qui en dépend (les mesures, les filtres, les visuels) |

Une source montre ainsi son chemin jusqu'aux visuels ; un visuel, d'où viennent ses
chiffres et ce qui le filtre. Les pastilles **Sens** ne gardent que l'amont ou que l'aval.
Un clic dans le vide efface le choix.

### D'où vient le chiffre d'un visuel

![La chaîne seule du nuage de points « Ventes selon la pluie »](../ressources/images/lignage_chaine.png)

La case **Chaîne seule** redessine le graphe avec la chaîne de la boîte choisie, rien
d'autre. Ici, le nuage de points **Ventes selon la pluie** de la page **Météo et avis** :

- il affiche la base **Ventes** et lit la table calculée `Ventes par jour` ;
- `Ventes par jour` lit la table `Ventes` et la météo, qui vient d'une API web (JSON) ;
- la table `Ventes` réunit les ventes du serveur SQL et les CSV du dossier `caisses` ;
- le filtre de rapport `'Magasins'[Pays] = Canada` le filtre aussi, et `Magasins` vient
  de la base `Referentiel`.

Cinq sources, donc, pour un seul visuel. C'est ce qu'il faut vérifier quand son chiffre
semble faux.

### La fiche

![Un visuel choisi, avec sa fiche à droite](../ressources/images/lignage_fiche.png)

Sous le graphe, une ligne donne les dépendances de la boîte choisie : combien elle en a
de **directes**, c'est-à-dire reliées à elle par un seul trait, et combien **en tout**,
dans chaque sens.

La fiche, à droite, les reprend en tableau, avec le nombre de **niveaux**, c'est-à-dire de
pas jusqu'à la plus lointaine. Elle détaille ensuite la chaîne bande par bande, puis décrit
la boîte choisie. Pour un visuel : ses champs, d'où viennent ses chiffres (la colonne que
lit chaque mesure) et ce qui le filtre. Une base repliée compte pour une boîte.

Ses liens mènent d'une mesure à un visuel, d'un visuel à une page.

## Simplifier le graphe

### Masquer des colonnes

![Sources, Mesures et Visuels seuls : les liens passent à travers les colonnes masquées](../ressources/images/lignage_colonnes.png)

Le menu **Colonnes** masque des bandes entières. Leurs boîtes disparaissent, et les liens
passent à travers elles. Avec **Sources**, **Mesures** et **Visuels** seuls, chaque source
mène droit aux bases qui la lisent, puis aux visuels. Le bouton dit combien de colonnes
restent, et **Toutes les colonnes** les remet.

![Sources et Pages seules : les sources de la page Budget](../ressources/images/lignage_sources_pages.png)

Avec seulement **Sources** et **Pages**, on voit quelle source sert à quelle page. Un clic
sur une page allume tout ce qu'elle montre. Ici, la page **Budget** dépend de six sources
sur neuf : la paie (ODBC), l'API météo et les avis clients (OData) ne la touchent pas.

### Garder des pages

Le menu **Pages** ne garde que ce qui mène aux pages cochées : leurs visuels, leurs filtres
et segments, et tout ce qui les alimente, jusqu'aux sources. Le menu reste ouvert pour en
cocher plusieurs ; **Toutes les pages** revient au rapport entier.

### Replier une bande

Un clic sur le **titre d'une bande** (▾ Mesures) la replie en une seule boîte, par
laquelle passent ses liens ; un clic sur cette boîte, ou sur le titre, la déplie. Sur un
gros rapport, une bande de plus de 40 éléments s'ouvre repliée.

## Suivre une seule mesure

![La base Ventes dépliée, la mesure Ventes YoY % choisie](../ressources/images/lignage_mesure.png)

Une **base** tient en une boîte, marquée **+** : la mesure de base et toutes ses
variations. Une base n'est pas forcément un ICP : c'est la mesure que d'autres reprennent
en ajoutant quelque chose à son nom.

Un **double-clic** la déplie en une boîte par mesure, avec les liens entre elles :
`Ventes YoY %` reprend `Ventes` et `Ventes PY`, qui reprend elle-même `Ventes`. Un clic sur l'une d'elles allume
alors la chaîne de cette mesure seule : ses sœurs qui n'en dépendent pas restent éteintes,
et l'export ne garde qu'elle. Ici, `Ventes YoY %` n'est affichée que dans la matrice
**Par produit**, sur la page **Produits**. Un double-clic sur une mesure dépliée, marquée
**−**, replie sa base.

La fiche d'une mesure, dans n'importe quelle vue de la Radiographie, a un lien **Voir dans
le lignage** : il ouvre le lignage, déplie sa base et la choisit. La fiche d'une base, dans
le lignage, a un lien pour la déplier.

## Ce que rien n'utilise

![En pointillés : une source, une requête et une mesure qui ne mènent à aucun visuel](../ressources/images/lignage_inutilise.png)

Par défaut, le graphe ne montre que ce qui mène à un visuel ou à un segment : ce que le
rapport utilise vraiment. Dans le menu **Affichage**, la case **Montrer aussi ce qui ne
mène à aucun visuel** ajoute le reste, en pointillés, et dit combien d'éléments il compte.

Ici, le classeur `Promotions.xlsx` est chargé dans la table `Promotions`, que rien ne lit,
et la mesure `Ancien panier` n'est affichée nulle part. La table `_Mesures` y est aussi :
elle ne sert qu'à ranger les mesures, et aucune ne la lit. [ChopChop](08-chopchop.md) dit si
on peut les supprimer.

## Exporter une chaîne

**Exporter…** écrit un CSV (séparateur `;`) de la chaîne de la boîte choisie, dans le sens
choisi. Une source exporte tout ce qui en dépend ; une mesure, ce dont elle vient et les
visuels qui l'affichent.

| Colonne | Contenu |
|---|---|
| **Sens** | `amont`, `choisi` ou `aval` |
| **Distance** | Le nombre de liens entre l'élément et la boîte choisie |
| **Bande** | Sources, Power Query, Mesures… |
| **Élément**, **Détail**, **Page** | Son nom, son détail, la page d'un visuel |
| **Base** | Pour une mesure, sa base : une base s'exporte mesure par mesure |
| **Mène à un visuel** | `non` pour ce que rien de visible n'utilise |

## Les gestes

| Geste | Effet |
|---|---|
| **Clic** sur une boîte | Allume sa chaîne |
| **Double-clic** sur une base | La déplie en une boîte par mesure ; sur une mesure dépliée, replie sa base |
| **Clic sur le titre d'une bande** | La replie ou la déplie |
| **Sens** : Amont et aval, Amont, Aval | Choisit la partie de la chaîne qui s'allume, qui se dessine seule et qui s'exporte |
| **Chaîne seule** | Redessine le graphe avec la chaîne de la boîte choisie, rien d'autre |
| **Colonnes** | Masque des bandes ; leurs liens passent à travers |
| **Pages** | Ne garde que ce qui mène aux pages cochées |
| **Affichage** : Gauche → droite, Haut → bas | La disposition du graphe |
| **Affichage** : Montrer aussi ce qui ne mène à aucun visuel | Ajoute, en pointillés, ce que rien de visible n'utilise |
| **Exporter…** | Écrit la chaîne en CSV : une ligne par élément, une par mesure pour une base |
| **Ajuster** | Montre tout le graphe dans la vue |
| **Ctrl + molette**, **glisser** | Zoome, déplace |
| **Filtre** de la Radiographie | Éteint les boîtes qui ne contiennent pas le texte |
| **Masquer la fiche** | Laisse toute la largeur au graphe ; le choix est retenu d'une session à l'autre |

---

← [6 Radiographie](06-radiographie.md) · [Sommaire](../README.md) · [7 Wireframe](07-wireframe.md) →
