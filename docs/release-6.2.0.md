# PaqLift 6.2.0 · 18 décembre 2026

## Retrouver une application installée par script

Dans **Applications**, tapez son nom ou utilisez **Ctrl + K** depuis le tableau de bord. PaqLift affiche les applications APT et les lanceurs personnels visibles du dossier `$XDG_DATA_HOME/applications`, généralement `~/.local/share/applications`. Il ne lance aucune commande du raccourci. Utilisez **F5** après une installation.

### Exemple avec CyberBot pour Linux

1. Cherchez **CyberBot**. La fiche indique la version, la taille des fichiers recensés, le dossier et la date estimée. La mention **Reçu local** indique que PaqLift reconnaît l’installation. Le format a été testé avec CyberBot 0.14.0.
2. Pour le désinstaller, fermez CyberBot puis sélectionnez **Examiner le retrait**. Relisez le dossier de version, la liste des fichiers et les éventuels éléments conservés. Vous pouvez annuler.
3. Cochez la confirmation et choisissez **Désinstaller CyberBot**. Le retrait est définitif. Il s’effectue sous votre compte, sans lancer les scripts du projet.

PaqLift lit le reçu `.cyberbot-linux.json` dans le dossier de version sous `$XDG_DATA_HOME/cyberbot`. Il compare les empreintes SHA-256 avec les fichiers sur le disque, puis contrôle de nouveau la liste avant l’opération. Un reçu valide permet de retrouver le logiciel même si son lanceur manque. Chaque version est traitée séparément.

Le profil personnel, les fichiers supplémentaires et les fichiers modifiés sont conservés. Le raccourci disparaît seulement s’il correspond encore au reçu. Un lanceur modifié peut donc rester visible. Un reçu incomplet ou un lien symbolique peut bloquer le retrait. Si l’opération est interrompue, vérifiez les fichiers restants avant toute autre action.

**Autres projets.** Un lanceur seul indique le nom et l’emplacement du raccourci. Il ne suffit pas à identifier tous les fichiers du programme. Consultez **Projets locaux → Examiner un dossier** pour les installations sans reçu reconnu. Les coches et la purge concernent uniquement les paquets APT.

## Voir les dernières installations

Dans **Applications** ou **Paquets APT**, choisissez **Installés récemment** ou **Plus anciens** à droite de la recherche. Sur un petit écran, utilisez le bouton de tri. PaqLift mémorise votre choix séparément dans ces deux listes. Les autres tris couvrent le nom dans les deux sens, le nom du paquet et la taille dans les deux sens. **Projets locaux** s’ouvre par défaut sur les installations récentes.

- Pour APT, PaqLift lit la dernière installation enregistrée dans les journaux dpkg accessibles. Une simple mise à niveau conserve la date d’installation.
- Le signe **≈** indique une estimation d’après la date de modification du reçu ou du fichier local. Une copie ou une modification peut faire varier cette date.
- Les dates inconnues restent à la fin des deux classements chronologiques, même si les journaux sont incomplets.

## Mettre à jour PaqLift

Depuis la version 6.1, ouvrez **Mises à jour → Vérifier sur GitHub → Télécharger**. Confirmez dans l’installateur de votre bureau, fermez PaqLift et rouvrez-le. Depuis une version plus ancienne, ouvrez directement le [paquet Debian 6.2.0](https://github.com/Scowolf6/PaqLift/raw/refs/heads/main/distributions/6.2.0/PaqLift_6.2.0_all.deb). Le nom Debian reste `uninstallpro`.
