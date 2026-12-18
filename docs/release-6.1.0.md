# PaqLift 6.1.0 — Projets locaux

Pour quitter la 6.0, fermez PaqLift et ouvrez [le paquet 6.1](../distributions/6.1.0/PaqLift_6.1.0_all.deb) dans votre installateur. L’identifiant Debian reste inchangé.

## Retrouver un projet installé par script

1. Ouvrez **Projets locaux**. Cherchez le nom du projet, de la commande ou du chemin. La liste inclut les exécutables de ~/.local/bin, ~/bin, /usr/local/bin et /usr/local/sbin, les projets sous /opt et les lanceurs de bureau. Un fichier repéré peut aussi appartenir à un paquet.
2. Cliquez sur **Examiner un dossier** et choisissez le dossier source ou celui de compilation. Sélectionnez la ligne de type Projet puis **Examiner la sélection**. PaqLift inspecte aussi le sous-dossier build. Un manifeste CMake est une piste de vérification.
3. Si vous connaissez le projet et avez vérifié ses sources, choisissez **Désinstaller depuis les sources** puis son Makefile contenant une cible uninstall ou son uninstall.sh compatible Bash. Lisez le chemin, la commande et le fichier avant de confirmer. Le code du projet peut appeler d’autres fichiers et supprimer vos données. La procédure utilise les droits du compte courant et ne permet aucune saisie interactive.
4. Une installation système effectuée avec sudo peut nécessiter la procédure administrateur de l’auteur. Une installation sans désinstalleur ne peut pas être annulée automatiquement. Après un échec, contrôlez les éventuels changements partiels. Ne relancez pas install.sh pour désinstaller.

Pour un fichier personnel pris en charge, **Examiner la sélection** permet de déplacer le fichier dans la corbeille après confirmation. Un lien déplacé conserve sa cible. Une AppImage peut laisser des données et des raccourcis. Un exécutable isolé ne représente pas forcément toute l’installation.

Pour un paquet Debian, utilisez **Identifier un fichier .deb**. PaqLift lit le nom et l’architecture puis ouvre la simulation APT si le paquet est installé. La recherche Applications élargit ses résultats aux paquets sans lanceur si nécessaire.

## Versions suivantes

Dans **Mises à jour**, choisissez **Vérifier sur GitHub**. Le téléchargement est facultatif. PaqLift contrôle son SHA-256 puis demande au bureau d’ouvrir le .deb. Confirmez l’installation dans l’installateur système. Le minuteur reste réservé à APT.
