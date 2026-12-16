# UninstallPro — projet complet

Ce dossier contient le code source de la version 3.0.0, l'icône originale et sa version adaptée, les fichiers de packaging et les trois versions `.deb` produites.

## Installer la version actuelle

Depuis le dossier du projet :

```bash
sudo apt install ./versions-deb/UninstallPro_3.0.0_all.deb
```

Le paquet `uninstallpro` version 3.0.0 met à jour les versions précédentes de même nom.

## Reconstruire le paquet

Sur Ubuntu avec `dpkg-deb` installé :

```bash
./construire-deb.sh
```

Le paquet est créé à la racine du projet. Les dépendances nécessaires à l'utilisation sont indiquées dans `packaging/DEBIAN/control`.

## Contenu

- `src/` : interface Python/Tkinter et assistant privilégié pour APT.
- `assets/` : icône source et icône 256 × 256 utilisée par le paquet.
- `packaging/` : métadonnées Debian, raccourci et documentation.
- `versions-deb/` : paquets 1.0.0, 2.0.0 et 3.0.0 ; seul le code source de la dernière version est inclus.
- `construire-deb.sh` : script de reconstruction de la version 3.0.0.

## Limites et précautions

L'application gère les paquets APT/dpkg, pas les applications Snap, Flatpak ou AppImage. La liste des applications graphiques et leurs icônes dépend des raccourcis système fournis par les paquets. La marque APT « manuel » ne prouve pas qu'un utilisateur a lui-même installé un paquet. La purge des configurations système ne supprime pas forcément les données personnelles ni tous les résidus. Vérifier soigneusement la simulation APT avant toute désinstallation : des composants système ou d'autres dépendances peuvent être affectés. L'application utilise pkexec et nécessite un agent polkit graphique. Sauvegarder les données importantes.
