# Prendre en main PaqLift

PaqLift 7.0 met à jour PaqLift 6.3, PaqLift 6.2, PaqLift 6.1, PaqLift 6.0, PaqLift 5, PaqLift 4 et UninstallPro 3. Le paquet conserve le nom technique `uninstallpro` pour que dpkg reconnaisse la mise à jour. Le menu des applications affiche **PaqLift**. L’ancienne commande fonctionne toujours.

## Installation et mise à jour

Depuis PaqLift 6.3, ouvrez **Mises à jour → Vérifier → Installer**. Après l’autorisation du système, attendez la fin de l’installation et la relance de PaqLift.

Depuis PaqLift 6.1 ou 6.2, ouvrez **Mises à jour → Vérifier sur GitHub → Télécharger**. Confirmez dans l’installateur Ubuntu puis fermez et rouvrez PaqLift.

Pour une installation par APT, fermez l’ancienne fenêtre. Ouvrez un terminal dans le dossier qui contient le fichier téléchargé et vérifiez le plan proposé par APT avant de confirmer.

~~~bash
sudo apt install ./PaqLift_7.0.0_all.deb
paqlift --installer-icone
paqlift --version
paqlift
~~~

La version attendue est **7.0.0**. L’installation peut télécharger les dépendances Qt. Si le menu conserve l’ancien nom, déconnectez puis rouvrez votre session. Lancez l’interface avec votre compte habituel. Les modifications système nécessitent une session graphique avec un agent polkit.

### Trouver le lanceur

- Appuyez sur la touche **Super**, puis cherchez **PaqLift**. Le raccourci du menu utilise désormais `paqlift.desktop`. Si l’ancien favori ne fonctionne plus, retirez-le du dock, ouvrez PaqLift et épinglez sa nouvelle icône.
- Au premier démarrage normal du paquet installé, PaqLift tente de créer un raccourci dans le dossier Bureau défini par XDG. Si vous le supprimez après sa création, il ne réapparaît pas au lancement suivant.
- La commande `paqlift --installer-icone` et la page **Tous les outils → Icône du bureau** réparent le raccourci. Elles s’utilisent depuis la session graphique, sans sudo. Le fichier est nommé `PaqLift.desktop`. Un fichier étranger portant ce nom est conservé.
- Si l’icône apparaît comme un document, ouvrez le menu du clic droit et choisissez **Autoriser le lancement**. Un bureau qui masque les fichiers peut conserver un raccourci invisible. Le menu des applications et le dock restent utilisables.
- Si aucune fenêtre ne s’ouvre, exécutez `paqlift --diagnostic` et `dpkg-query -W uninstallpro`. Les erreurs du démarrage graphique sont enregistrées dans `~/.local/state/paqlift/launch.log`, ou dans le dossier défini par `XDG_STATE_HOME`. Vérifiez le contenu avant de le partager.

## Lire le tableau de bord

Le tableau de bord est la page de démarrage. Les cartes du haut ouvrent les listes du catalogue. La carte Applications inclut les lanceurs du compte. Le nombre et la taille sont aussi écrits en toutes lettres ou en chiffres. Les dépendances proposées par APT exigent une vérification.

- Sélectionnez **7 j**, **30 j** ou **90 j** pour modifier la courbe. Survolez-la ou cliquez sur une date puis utilisez les flèches. Les touches Début et Fin accèdent aux deux extrémités.
- Les opérations correspondent aux lignes d’installation, de mise à niveau, de retrait et de purge des fichiers locaux `dpkg.log` et de leurs rotations lisibles. Une commande concernant plusieurs paquets peut produire plusieurs opérations. Les événements Snap et Flatpak sont exclus du tracé.
- Une journée sans trace disponible ne reçoit pas la valeur zéro. Une période incomplète est signalée par « partiel ». Les valeurs du mode démo sont fictives.
- Cliquez sur une application du classement pour consulter sa fiche. **Tout voir** ouvre le catalogue selon le classement choisi, par date ou par taille. La flèche de la carte **Disque système** ouvre le détail du stockage.
- Le menu devient compact quand la largeur diminue. Ouvrez-le avec l’icône en haut à gauche ou **Ctrl + M**. Si les cartes ne tiennent plus côte à côte, faites défiler la page verticalement.

Le thème sombre est proposé par défaut. Une préférence précédente reste prioritaire. Le bouton soleil ou lune en haut de la fenêtre permet de passer d’un thème à l’autre. Vous pouvez aussi lancer `paqlift --theme sombre`, `paqlift --theme clair` ou `paqlift --theme contraste`. PaqLift mémorise votre choix.

## Essayer sans risque de retrait

- **Démonstration** avec `paqlift --demo`. Explorez l’inventaire fictif, ouvrez **Applications**, choisissez Blender et simulez son retrait. Deux extensions fictives apparaissent en tête de liste. Aucun accès à APT n’est nécessaire.
- **Lecture seule** avec `paqlift --lecture-seule`. Consultez vos paquets réels et simulez un retrait. Les actions administratives sont indisponibles.
- **Mode normal** avec `paqlift`. Seule la version installée propose de valider une opération. Polkit gère l’authentification.

## Filtrer les sources

Appuyez sur **Ctrl + K** puis recherchez un nom. Le bouton **Sources** limite les résultats à un format. **Doublons possibles** compare les noms des applications. Vérifiez chaque identifiant et la portée utilisateur ou système de Flatpak avant de choisir. Le bouton voisin bascule entre grille et liste. Les cases servent uniquement à sélectionner des paquets APT.

Pour les applications distribuées hors gestionnaire, PaqLift lit notamment les lanceurs personnels et repère les fichiers AppImage dans les dossiers usuels du compte. Les modules Python et npm détectés localement restent en lecture seule. Un fichier personnel admissible peut être placé dans la corbeille après confirmation de son chemin.

## Classer les installations

Dans **Applications** ou **Paquets APT**, choisissez **Installés récemment** ou **Plus anciens** à droite de la recherche. Sur une petite fenêtre, utilisez le bouton de tri. Les deux vues mémorisent leur propre classement. Vous pouvez aussi trier par nom, par nom de paquet ou par taille.

Une mise à niveau APT conserve la date d’installation lue dans les journaux dpkg. Pour un logiciel local, **≈** indique une date estimée à partir du reçu ou du fichier. Les dates inconnues arrivent en fin de classement. **Projets locaux** affiche d’abord les installations récentes.

## Chercher un logiciel du menu personnel

Appuyez sur **Ctrl + K** puis saisissez son nom. **Applications** inclut les raccourcis du dossier `$XDG_DATA_HOME/applications`, par défaut `~/.local/share/applications`. Appuyez sur **F5** après une installation. Une fiche limitée à **Voir le lanceur** indique que PaqLift ne connaît pas tous les fichiers du logiciel. Consultez alors **Projets locaux**.

Pour **CyberBot** installé sous Linux, ouvrez la fiche de la version voulue et vérifiez la mention **Reçu local**. Fermez CyberBot, cliquez sur **Examiner le retrait** et relisez la liste. Cochez la confirmation puis choisissez **Désinstaller CyberBot** uniquement si vous souhaitez le retirer définitivement. Le retrait vérifie les empreintes du reçu, sans exécuter le désinstalleur du projet. Il conserve le profil personnel, les fichiers modifiés et ceux qui ne figurent pas dans le reçu. Un raccourci modifié est conservé.

## Examiner un retrait APT

1. Ouvrez **Applications** ou **Paquets APT**. La liste déroulante contient les filtres, notamment les paquets manuels, les bibliothèques et les composants système. La commande `paqlift --catalogue` accède directement à la liste. La recherche porte sur la catégorie active et ignore les accents.
2. Ouvrez la fiche avec **Entrée**. Pour un retrait groupé, cochez chaque paquet. Les coches ont priorité sur la ligne surlignée. Un filtre peut en masquer certaines. **Voir la sélection** permet de les relire. Changer de catégorie les réinitialise.
3. Gardez **Purger les configurations** décoché pour conserver les configurations système gérées par dpkg. Cochez cette option pour demander leur purge. Elle ne garantit pas l’effacement des données personnelles.
4. Lancez la simulation. Les paquets supplémentaires figurent en premier. Vérifiez chaque nom et consultez **Sortie APT**. La taille affichée additionne les tailles installées connues. L’espace récupéré peut différer.
5. En cas de doute, annulez. Sinon, cochez la confirmation et autorisez l’opération dans la fenêtre système. Ne fermez pas la session pendant le traitement. Une opération interrompue peut avoir modifié une partie des paquets.

L’inventaire et les plans exportés restent sur votre ordinateur. Ils peuvent révéler les logiciels installés. Relisez-les avant tout partage. Ils ne constituent pas une sauvegarde ou un mécanisme d’annulation.

## Nettoyage

Ouvrez **Nettoyage** et utilisez la liste déroulante à côté de la recherche.

- **Dépendances** regroupe les paquets signalés par la simulation du nettoyage automatique d’APT. Vérifiez chaque paquet. Pour traiter tout le groupe, cliquez sur **Tout cocher** puis simulez le retrait. La limite est de 512 paquets par lot.
- **Configurations** regroupe les paquets déjà retirés pour lesquels dpkg signale des configurations restantes. La purge est alors la seule action proposée.
- **Vider le cache APT…** indique la taille des archives .deb complètes. Le nettoyage supprime aussi les téléchargements partiels. Les programmes installés restent en place. Le nettoyage est limité au chemin APT standard.
- **Manuels** reflète la marque d’installation APT. Ubuntu peut avoir préinstallé ces paquets.

## Tous les outils

Utilisez **Ctrl + T** ou `paqlift --outils`. Sur un écran étroit, choisissez la page dans la liste déroulante. Le bouton d’actualisation relit les données de l’outil. F5 dans la fenêtre principale relit les paquets et les applications du compte.

### Stockage et formats d’application

Le graphique indique l’occupation de la partition `/`. La capacité du dossier personnel peut différer sur une autre partition. Les barres comparent des tailles déclarées ou estimées. Les fichiers Snap compressés, les bibliothèques partagées et les données manquantes rendent les totaux approximatifs.

**Snap et Flatpak** sont facultatifs. En leur absence, le logiciel l’indique. La fiche présente la cible et demande une confirmation. Un composant Snap de base ou de type non confirmé reste protégé. Les deux emplacements Flatpak par défaut, système et utilisateur, sont distingués. Une désinstallation Snap peut retirer des données associées. Sauvegardez les données utiles avant tout retrait.

### Historique et réinstallation

Le journal local conserve jusqu’à 2 000 opérations sur les paquets dans `~/.local/state/paqlift/journal.sqlite3`, sauf préférence XDG différente. L’écran complète cette liste avec les retraits lisibles dans les journaux dpkg récents. Les retraits Snap et Flatpak effectués avant cette version peuvent manquer.

Sélectionnez un retrait réussi puis **Préparer la réinstallation**. APT simule les dépendances et refuse les plans qui retirent ou mettent à niveau d’autres paquets. Snap utilise son canal par défaut. Flatpak a besoin du dépôt et de la branche enregistrés. La version disponible peut différer de la précédente. Cette procédure ne récupère pas vos données personnelles.

### Dossiers restants et utilisation

Le repérage s’appuie sur le nom d’un logiciel retiré et les dossiers directs de `~/.config`, `~/.cache`, `~/.local/share`, `~/.local/state`, `~/.var/app` et `~/snap`. Une correspondance peut être fortuite. Le bouton ouvre le gestionnaire de fichiers. Aucun dossier n’est supprimé. Le signe **≥** signale une estimation partielle.

**Peu utilisés** s’appuie sur les traces déjà présentes dans GNOME ou les documents récents XBEL. Les dates sont estimées, avec des seuils de 30 à 180 jours. **Inconnu** signifie qu’aucun indice exploitable n’a été associé au logiciel. PaqLift n’installe aucun moniteur d’activité et n’enregistre pas les noms des documents consultés.

### Sauvegardes

Cliquez sur **Enregistrer la liste** et conservez le fichier JSON dans un emplacement privé. Il peut révéler les noms des logiciels utilisés. Ouvrez la liste sur un autre poste. Sélectionnez une ligne **Absent**, cliquez sur **Préparer la réinstallation**, examinez la source et confirmez. La version installée dépend des dépôts actuels. Les applications marquées **Manuel** nécessitent leur installateur. Les profils et les documents se sauvegardent séparément.

### Démarrage et mises à jour

**Démarrage** agit uniquement sur des lanceurs XDG de session. Pour un lanceur système, la désactivation crée une préférence personnelle réversible. Le changement s’applique à la connexion suivante. Les services système et certains composants sensibles sont exclus.

**Mises à jour** permet de vérifier la version publiquement disponible sur GitHub. Le contrôle est manuel.

1. Sélectionnez **Vérifier**. Le bouton **Installer** s’active si une version plus récente est proposée et si PaqLift est lancé normalement depuis le paquet installé.
2. Lisez le numéro de version, cliquez sur **Installer** et validez l’autorisation système. PaqLift télécharge le paquet, vérifie le SHA-256, l’identité du paquet et la liste des changements. APT doit mettre à jour uniquement PaqLift.
3. Laissez la fenêtre ouverte pendant les quatre étapes. PaqLift vérifie la version installée puis se relance automatiquement dans votre session. Si la relance échoue, fermez et rouvrez PaqLift.

En cas d’annulation ou de problème de réseau, refaites une vérification. Si APT est occupé, attendez qu’il termine. Si une autre dépendance doit changer, installez le .deb avec APT après avoir examiné le plan. Le paquet et son empreinte proviennent tous deux du dépôt de PaqLift sur GitHub.

**Afficher les options APT** ouvre le contrôle de l’index local et la gestion du minuteur quotidien. Le minuteur reste facultatif et utilise uniquement les sources APT configurées. Son activation demande une autorisation distincte.

Le bouton **Mise à jour des applications** ouvre une recherche distincte. Cliquez sur **Rechercher les mises à jour**. APT lit les index actuels du PC. Snap et Flatpak peuvent contacter leurs dépôts. Sélectionnez une ligne, cliquez sur **Vérifier la sélection** puis sur **Installer** si la source et la version vous conviennent. Utilisez le gestionnaire de votre distribution pour les opérations impliquant plusieurs paquets APT.

Dans **Préférences**, activez **Signaler les mises à jour de PaqLift** pour consulter le manifeste GitHub au démarrage. La vérification est désactivée par défaut.

## Accessibilité

La couleur d’accent se règle dans **Préférences**. Le thème à contraste élevé conserve ses propres couleurs. Dans une fenêtre étroite, cliquez sur **Détails** pour ouvrir la fiche.

Ouvrez **Préférences** pour choisir le français ou l’anglais, changer le thème, agrandir le texte de 100 à 200 % ou réduire les animations. Les préférences sont enregistrées avec Qt dans les paramètres de votre compte. Sur un écran étroit, le menu réunit les catégories et le bouton **Détails** ouvre la fiche.

| Raccourci | Fonction |
| --- | --- |
| Tab / Maj + Tab | Parcourir les commandes |
| Alt + 0 | Tableau de bord |
| Ctrl + K | Chercher dans toutes les sources |
| Ctrl + F | Chercher dans la catégorie active |
| Flèches gauche et droite sur la courbe | Consulter les jours successifs |
| Ctrl + T | Ouvrir les outils |
| Alt + 1 à 8 | Ouvrir une catégorie |
| Ctrl + M | Replier ou déployer la barre latérale |
| Flèches / Espace | Parcourir et cocher |
| Ctrl + A dans la liste | Cocher les résultats APT |
| Entrée / Ctrl + Entrée | Ouvrir les détails / simuler |
| Échap | Fermer le dialogue, vider la recherche ou décocher |
| F5 / Ctrl + E | Actualiser / exporter les résultats |
| Ctrl + , | Ouvrir les préférences |
| Ctrl + + / Ctrl + − / Ctrl + 0 | Agrandir / réduire / réinitialiser |
| F1 | Lire l’aide |

## En cas de problème

- **Inventaire partiel** — lisez l’avertissement et relancez avec F5. Si un raccourci manque, cherchez le nom du paquet dans **Tous les paquets**.
- **Opération bloquée** — un paquet protégé, un changement inattendu, un avertissement APT ou un état incomplet peut empêcher la validation. Examinez le détail avant une nouvelle tentative.
- **APT occupé** — patientez jusqu’à la fin des mises à jour. Laissez les fichiers de verrouillage en place.
- **Lecture seule inattendue** — vérifiez que vous ouvrez l’application installée depuis le menu et que pkexec ainsi qu’un agent d’authentification sont disponibles.
- **Raccourcis de lanceur** — les noms et icônes sont lus dans les raccourcis système. Une initiale colorée remplace une icône introuvable. Une seule entrée est présentée par paquet.

Pour les installations manuelles, consultez la rubrique Projets locaux ci-dessous.

## Retrouver un projet installé par script

1. Ouvrez **Tous les outils → Projets locaux**. Cherchez le nom du projet, de la commande ou du chemin. La liste inclut les exécutables de ~/.local/bin, ~/bin, /usr/local/bin et /usr/local/sbin, les projets sous /opt et les lanceurs de bureau. Un fichier repéré peut aussi appartenir à un paquet.
2. Cliquez sur **Examiner un dossier** et choisissez le dossier source ou celui de compilation. Sélectionnez la ligne de type Projet puis **Examiner la sélection**. PaqLift inspecte aussi le sous-dossier build. Un manifeste CMake est une piste de vérification.
3. Si vous connaissez le projet et avez vérifié ses sources, choisissez **Désinstaller depuis les sources** puis son Makefile contenant une cible uninstall ou son uninstall.sh compatible Bash. Lisez le chemin, la commande et le fichier avant de confirmer. Le code du projet peut appeler d’autres fichiers et supprimer vos données. La procédure utilise les droits du compte courant et ne permet aucune saisie interactive.
4. Une installation système effectuée avec sudo peut nécessiter la procédure administrateur de l’auteur. Une installation sans désinstalleur ne peut pas être annulée automatiquement. Après un échec, contrôlez les éventuels changements partiels. Ne relancez pas install.sh pour désinstaller.

Pour un fichier personnel pris en charge, **Examiner la sélection** permet de déplacer le fichier dans la corbeille après confirmation. Un lien déplacé conserve sa cible. Une AppImage peut laisser des données et des raccourcis. Un exécutable isolé ne représente pas forcément toute l’installation.

Pour un paquet Debian, utilisez **Identifier un fichier .deb**. PaqLift lit le nom et l’architecture puis ouvre la simulation APT si le paquet est installé. La recherche Applications élargit ses résultats aux paquets sans lanceur si nécessaire.
