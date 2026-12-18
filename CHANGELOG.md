# Historique des versions

## 7.0.0 — 18 décembre 2026

- Recherche globale, sources, doublons possibles et inventaire des outils de développement locaux.
- Grille, installations récentes, couleurs d’accent et actions de retrait accessibles sur portable.
- Comparaison de listes JSON et réinstallation individuelle après confirmation.
- Accès aux dossiers restants après un retrait et estimation du volume récupérable.
- Mises à jour individuelles et avis facultatif de nouvelle version de PaqLift.

[Notes et limites de la version 7](docs/release-7.0.0.md)

## 6.3.0 — 18 décembre 2026

- Deux boutons pour vérifier puis installer les mises à jour GitHub dans PaqLift.
- Téléchargement sous le compte système APT et vérification de la version, du contenu et des changements proposés avant dpkg.
- Suivi de la progression puis relance automatique de PaqLift après confirmation par dpkg.
- Options du dépôt APT et du minuteur regroupées dans un volet distinct.

## 6.2.0 — 18 décembre 2026

- Recherche des applications du menu personnel avec Ctrl + K et dans Applications.
- Lecture des reçus de CyberBot Linux et aperçu du retrait par version. Conservation du profil et des fichiers modifiés.
- Tri par installation récente ou ancienne, par nom et par taille. Distinction entre installation et mise à niveau APT.
- Mémorisation du tri et accès au classement sur écran étroit.
- Sélection de la version courante par `installer.sh` à partir des métadonnées Debian.

## 6.1.0 — 18 décembre 2026

- Détection de projets locaux et prise en charge des désinstalleurs utilisateur.
- Recherche APT élargie et identification par fichier Debian.
- Vérification manuelle de la nouvelle version GitHub et de son empreinte.

## 6.0.0 — 16 décembre 2026

- Tableau de bord interactif avec activité dpkg, classement des applications et utilisation du disque.
- Courbe lumineuse sur 7, 30 ou 90 jours. Navigation à la souris et au clavier.
- Mode sombre par défaut, mode clair et contraste élevé. Les préférences précédentes sont conservées.
- Menu repliable et réorganisation des cartes, des filtres et des outils selon la largeur disponible et le zoom.
- Accès au catalogue avec `paqlift --catalogue`, à la recherche globale avec Ctrl + K et au tableau de bord avec Alt + 0.
- Conservation des lanceurs et de l’identifiant Debian de la version 5.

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
