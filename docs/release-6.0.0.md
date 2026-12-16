# PaqLift 6.0.0 — Un tableau de bord pour vos logiciels

Consultez le nombre d’applications et de paquets APT, les dépendances proposées au nettoyage, l’activité de dpkg et l’espace disponible sur votre disque. Le tableau de bord s’adapte à la taille de votre fenêtre et au zoom du texte.

## Ce qui change

- Le nouveau thème sombre combine un fond graphite, une courbe lumineuse et des repères en pointillés. Le soleil active le mode clair. Les préférences proposent aussi un contraste élevé.
- La courbe de 7, 30 ou 90 jours permet d’explorer les opérations enregistrées par dpkg, au clavier et à la souris.
- Les cartes et le classement des applications ouvrent le catalogue. Les filtres sont regroupés dans une liste déroulante.
- Les fenêtres compactes utilisent un menu repliable et des cartes sur une ou plusieurs colonnes.
- L’icône, les outils de la version 5 et le nom du paquet Debian sont conservés.

## Installation

Fermez l’ancienne fenêtre. Dans le dossier contenant le paquet, vérifiez l’empreinte si vous avez téléchargé le fichier .sha256 associé. Lancez ensuite les commandes suivantes.

```bash
sudo apt install ./PaqLift_6.0.0_all.deb
paqlift --installer-icone
paqlift --theme sombre
```

L’interface s’exécute avec votre compte habituel. Si nécessaire, autorisez le lancement par clic droit sur l’icône. Le menu Applications permet aussi d’ouvrir PaqLift. Utilisez `paqlift --catalogue` pour afficher directement vos applications.

## À savoir

Le graphique s’appuie sur les journaux disponibles localement. L’indication « partiel » signale une couverture incomplète. Les valeurs d’illustration sont réservées au mode démo.

Les essais de l’interface et de la mise à jour 5 vers 6 ont été réalisés hors écran dans un environnement isolé. Avant une diffusion large, vérifiez également l’intégration GNOME, l’authentification graphique et les opérations des gestionnaires de paquets en machine virtuelle Ubuntu.
