# Historique des versions

## 5.0.0 — 16 décembre 2026

- Lanceur `paqlift.desktop`, icône de secours et raccourci de bureau personnel. Ajout de `--installer-icone` et `--diagnostic`.
- Gestion des applications Snap et Flatpak avec confirmation et contrôle de la cible.
- Historique local, réinstallation assistée et repérage des dossiers restants.
- Analyse graphique des volumes, indices d’usage et gestion des applications au démarrage.
- Interface française ou anglaise. Accès aux outils avec Ctrl + T.
- Vérification des mises à jour de PaqLift via APT et minuteur quotidien facultatif.

Le nom Debian reste `uninstallpro`. Un favori épinglé avec l’ancien identifiant peut nécessiter un nouvel épinglage.

## 4.0.0 — 16 décembre 2026

### Passage à PaqLift

- Nouveau nom, icône en six tailles et interface Python avec Qt 5.
- Conservation du paquet Debian `uninstallpro`, de la commande historique et de l’identifiant du lanceur.
- Utilisation de PyQt5 et du composant SVG de Qt à la place de Tkinter et de la conversion externe des icônes.

### Exploration

- Recherche insensible aux accents, tri par taille et fiche détaillée du paquet.
- Part dans le volume installé, cases de sélection et export CSV des résultats.
- Modes démonstration et lecture seule, thèmes clair, sombre et contrasté, zoom et raccourcis.

### Retrait

- Affichage prioritaire des retraits supplémentaires, confirmation explicite et export du plan.
- Contrôle des versions et des architectures avant l’application. Blocage si le plan change ou inclut un composant protégé.
- Sélection explicite des dépendances et traitement séparé des configurations restantes.
- Nettoyage du cache avec estimation préalable. Les anciens enchaînements automatiques de purge et de nettoyage sont remplacés par des actions distinctes.

## 3.0.0 — UninstallPro

Version de référence conservée sous le tag `uninstallpro-v3.0.0`. Interface Tkinter, inventaire APT, simulation, retrait et nettoyage. Les anciens paquets binaires ne sont pas versionnés.
