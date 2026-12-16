# PaqLift 5.0.0 — Un lanceur accessible et huit outils pour Ubuntu

Cette version met à jour PaqLift 4.0.0 et UninstallPro 3.0.0. Elle conserve l’identifiant Debian `uninstallpro`, le raccourci de commande `uninstallpro` et les préférences Qt existantes.

## Installation

Fermez l’ancienne fenêtre. Téléchargez le paquet et son empreinte dans le même dossier, puis utilisez un terminal ouvert dans ce dossier.

```bash
sha256sum -c PaqLift_5.0.0_all.deb.sha256
sudo apt install ./PaqLift_5.0.0_all.deb
paqlift --installer-icone
paqlift
```

Retrouvez **PaqLift** dans le menu Applications. Pour le bureau, un clic droit sur l’icône peut proposer **Autoriser le lancement**. Si l’ancien favori est devenu inactif, retirez-le puis épinglez la nouvelle fenêtre. La commande `paqlift --diagnostic` vérifie le lanceur et les composants nécessaires.

## Nouveautés

- Consultez les volumes de stockage et les applications Snap et Flatpak.
- Retrouvez les retraits dans l’historique et préparez une réinstallation.
- Inspectez les dossiers restants et les indices d’usage disponibles.
- Activez ou désactivez les lanceurs XDG de votre compte.
- Créez ou réparez votre raccourci depuis **Outils et stockage**.
- Vérifiez les mises à jour de PaqLift ou activez le minuteur facultatif.
- Choisissez le français ou l’anglais dans **Accessibilité**.

## Points à connaître

Seul APT simule les dépendances. Snap et Flatpak sont facultatifs et affichent la cible à confirmer. La réinstallation ne restaure pas les données. Les dossiers personnels ne sont jamais effacés par le détecteur. La réception des futures versions par APT dépend d’une source configurée et à jour.

La vérification de cette livraison comprend des tests Qt hors écran et une mise à niveau isolée de la version 4.0.0. La validation des autorisations et de l’interaction avec GNOME, Snap et Flatpak sur une installation Ubuntu complète reste à effectuer avant une diffusion large.
