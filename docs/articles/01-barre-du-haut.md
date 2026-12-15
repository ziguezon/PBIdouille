# 1 · La barre du haut

[Documentation](../README.md) › **La barre du haut** · voir aussi [⚙ Réglages](02-reglages.md)

La barre du haut est la même dans tous les onglets. À gauche, le rapport ouvert et son
config. À droite, ce qui vaut pour tout l'outil.

![La barre du haut](../ressources/images/barre_du_haut.png)

| Bouton | Rôle |
|---|---|
| **📂 fichier du rapport**, comme `Fitbit.pbip` | Ouvrir un rapport récent ou un autre `.pbip` |
| **📄 measures_config.json** | Choisir le config du rapport |
| **⚙ Réglages** | Les réglages globaux du config : voir [⚙ Réglages](02-reglages.md) |
| **🕘 Restaurer une sauvegarde…** | Revenir à une copie faite avant une écriture |
| **↻ Tout recharger** | Relire les fichiers sur le disque |
| **Guide** | Les schémas du guide |
| **🚀 Lancements** | Afficher ou masquer la colonne du journal |

![Diapo du guide : Lancer l'app et ouvrir un rapport](../ressources/guide/lancer.png)

## Changer de rapport

Cliquer sur le bouton du rapport, à gauche. Son menu propose :

- les **rapports récents**, celui qui est ouvert étant coché. Deux rapports du même nom se
  distinguent par leur dossier ;
- **Ouvrir un autre rapport…**, pour choisir un `.pbip` ;
- **Afficher le dossier dans l'Explorateur**.

Le rapport et son modèle sont ceux que déclarent les fichiers du projet : le `.pbip`
désigne le dossier du rapport, et le rapport désigne son modèle. Un rapport branché sur
un modèle partagé, au nom différent, est donc lu et modifié dans ce modèle-là, même si un
modèle du même nom que le `.pbip` est à côté. L'infobulle du bouton du rapport montre les
deux dossiers.

Le survol du bouton affiche le chemin complet du rapport. Au démarrage, l'app rouvre le
dernier rapport utilisé.

## Le config du rapport

Le bouton **📄** montre le `measures_config.json` utilisé. Par défaut, c'est celui qui se
trouve à côté du `.pbip`, et le bouton n'affiche que son nom. Cliquer dessus permet d'en
choisir un autre, par exemple si le config ne vit pas avec le rapport. Ce choix
est mémorisé pour ce rapport, et le bouton affiche alors une partie du chemin.

Si le fichier est introuvable, le bouton s'affiche en jaune. Tous les fichiers et leur
place : [Le dossier du rapport](00-dossier-du-rapport.md).

### Un rapport sans config

Un rapport qui n'a encore jamais servi avec PBIdouille n'a pas de `measures_config.json`.
L'onglet **Mesures** propose alors **Créer un measures_config.json de départ ici…**. Une
fenêtre montre ce que l'outil a deviné du modèle avant d'écrire quoi que ce soit :

| Réglage | Deviné ainsi |
|---|---|
| **Table des mesures** | La table qui porte le plus de mesures écrites à la main |
| **Colonne de dates** | La colonne de dates de la table marquée comme table de dates, sinon d'une table dont le nom parle de date ou de calendrier |

Le config de départ n'a aucune variation : le bouton **Bibliothèque…** des
[Variations](03-1-variations.md) en propose. Les paramètres de champ et le switch y sont désactivés, et s'activent dans
⚙ **Réglages**. Ces réglages se vérifient avant la première génération.

Si le rapport n'a pas non plus de `TD_Indicateurs.xlsx`, une case propose de le créer en
même temps, **vide** : les colonnes `mesure`, `libelle_indicateur`, `couleur_fill` et
`couleur_text`, dans un tableau Excel. On le remplit ensuite dans
[l'éditeur des indicateurs](02-reglages.md#éditer-les-indicateurs). Il reste à l'importer
dans Power BI Desktop, comme table, pour que les libellés et les couleurs servent.

Rien n'est jamais écrasé : un fichier déjà présent n'est pas touché.

### Un config sans TD_Indicateurs

Un rapport peut avoir son config, mais pas l'Excel des indicateurs qu'il désigne. L'onglet
**Mesures** le dit alors par une ligne jaune, avec le chemin attendu, et propose **Créer
TD_Indicateurs.xlsx…**. Le classeur est créé pour **ce** config :

- à l'endroit que le config indique, dans [Réglages](02-reglages.md#excel-des-indicateurs) ;
- avec ses noms de colonnes : la clé, le libellé, les deux couleurs, et l'ordre s'il en a un ;
- vide : deviner les ICP d'après les mesures se trompait trop souvent.

Une fenêtre montre le chemin et les colonnes avant d'écrire, puis
[l'éditeur des indicateurs](02-reglages.md#éditer-les-indicateurs) s'ouvre pour le remplir.

## Restaurer une sauvegarde

Chaque outil qui écrit dans le rapport copie d'abord les fichiers touchés : génération des
mesures, propagation, couleurs, wireframe, ChopChop et Excel des indicateurs. **🕘 Restaurer
une sauvegarde…** liste toutes ces copies, la plus récente en haut.

![La fenêtre de restauration](../ressources/images/restaurer.png)

Pour revenir en arrière :

1. Choisir une sauvegarde. La déplier montre chaque fichier et sa destination.
2. Cliquer **Restaurer cette sauvegarde** et confirmer.
3. Si Power BI Desktop est ouvert, le fermer **sans enregistrer**, puis rouvrir le
   `.pbip`. Enregistrer dans Desktop réécrirait les fichiers qui viennent d'être restaurés.

Si le projet a été copié ou déplacé avec ses sauvegardes, les fichiers du projet sont
restaurés dans le dossier ouvert. Un classeur enregistré hors du projet conserve son
chemin absolu. La confirmation indique ce chemin avant toute écriture.

L'état actuel est sauvegardé juste avant, donc une restauration peut elle-même être
annulée. Un fichier créé par l'opération d'origine est effacé, et un fichier qu'elle avait
supprimé est recréé.

La sauvegarde d'une génération est complète avant la première écriture. Si l'écriture
s'interrompt, par exemple sur un fichier verrouillé, le message nomme la sauvegarde
« Mesures générées » à restaurer : elle remet tout le modèle dans son état d'avant,
fichiers créés compris. La restaurer avant de relancer, puis fermer Desktop sans
enregistrer et rouvrir le `.pbip`.

Une génération qui ne change rien n'écrit rien et ne crée pas de sauvegarde.

Après une restauration, les onglets relisent les fichiers, comme avec **↻ Tout recharger**.

Chaque outil garde ses **10** sauvegardes les plus récentes, dans le dossier
`_backupsPBIdouille` à côté du `.pbip`. Si le modèle est rangé dans un autre dossier, les
sauvegardes de ses générations sont à côté de lui, et la liste les marque `[modèle partagé]`.

![Diapo du guide : Les filets de sécurité](../ressources/guide/filets.png)

## Tout recharger

**↻ Tout recharger** relit le modèle, le config, l'Excel des indicateurs, la grille des
sources et les pages du rapport, sans fermer l'app. Il sert après une génération, un
changement dans l'Excel ou une retouche dans Power BI Desktop.

S'il reste des changements non enregistrés, une question est posée avant :

| Choix | Effet |
|---|---|
| **Enregistrer puis recharger** | Écrit les changements, puis relit tout. Si un enregistrement échoue, rien n'est relu et le journal le dit |
| **Recharger quand même** | Relit tout et abandonne les changements |
| **Annuler** | Ne fait rien |

## Le journal

**🚀 Lancements** affiche ou masque la colonne de droite. Elle contient le journal, le plus
récent en haut, et dans l'onglet Mesures le bouton **Générer les mesures**. Le choix est
mémorisé séparément pour l'éditeur de variations et pour le reste de l'app.

---

← [0 Le dossier du rapport](00-dossier-du-rapport.md) · [Sommaire](../README.md) · [2 ⚙ Réglages](02-reglages.md) →
