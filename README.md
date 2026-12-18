<div align="center">
  <img src="assets/paqlift-256.png" alt="Icône de PaqLift" width="96">
  <h1>PaqLift</h1>
  <p><strong>Désinstallez vos applications sur Ubuntu et Debian sans saisir de commande.</strong></p>
  <p>Version 6.3.0 · Logiciel libre · GPL v3 · Python et Qt · Français et anglais</p>
  <p><a href="https://github.com/Scowolf6/PaqLift/raw/refs/heads/main/distributions/6.3.0/PaqLift_6.3.0_all.deb"><strong>Télécharger le .deb</strong></a> · <a href="distributions/6.3.0/PaqLift_6.3.0_all.deb.sha256">Empreinte SHA-256</a> · <a href="#installation">Installation</a> · <a href="docs/guide.md">Guide</a> · <a href="docs/branches.md">Branches</a> · <a href="CONTRIBUTING.md">Contribuer</a></p>
</div>

**Une appli à désinstaller, trois paquets à retirer ?** PaqLift affiche ce qu’APT prévoit de retirer avec votre sélection. Vous pouvez examiner chaque ligne, enregistrer le plan ou annuler avant de donner votre autorisation.

![PaqLift 6 en mode sombre. Vue des paquets, activité sur 30 jours, taille des applications et occupation du disque. Données de démonstration.](docs/captures/sombre.png)

PaqLift rassemble le catalogue APT, les applications Snap et Flatpak, les outils de stockage et les préférences de démarrage de votre session Linux. L’interface est disponible en français et en anglais.

<details>
<summary>Voir la démonstration animée</summary>

![Survol du graphique, changement de thème, recherche, simulation de retrait et tri par taille](docs/captures/visite.gif)

Dans l’exemple fictif, le retrait de Blender entraînerait celui de deux extensions. La fenêtre les place en tête de liste et affiche une estimation de 411 Mio. Le mode démonstration interdit toute modification.
</details>

## Le tableau de bord

Le tableau de bord réunit le nombre d’applications détectées, les paquets installés, les dépendances proposées au nettoyage, les applications les plus volumineuses et l’occupation du disque système. Cliquez sur une carte pour ouvrir la liste correspondante. Aucune carte ne lance de suppression.

La courbe résume les installations, mises à niveau, retraits et purges du journal local de dpkg sur **7, 30 ou 90 jours**. Passez la souris sur un point ou utilisez les flèches du clavier. Les points des trois cartes représentent la proportion d’éléments du groupe. Les jours sans historique disponible restent distincts des jours sans opération.

| Mode clair | Fenêtre compacte de 736 × 590 |
| :---: | :---: |
| [![Tableau de bord clair](docs/captures/clair.png)](docs/captures/clair.png) | [![Navigation réduite et cartes compactes](docs/captures/compact.png)](docs/captures/compact.png) |

Le premier lancement utilise le thème sombre si aucune préférence n’existe. Cliquez sur le soleil ou la lune pour changer de thème. Les petites fenêtres replient la barre latérale et les cartes se placent en colonne lorsque la largeur le demande.

## Nouveautés de la 6.3

**Mises à jour → Vérifier → Installer** permet de passer à une nouvelle version directement dans PaqLift. Après autorisation du système, PaqLift télécharge le paquet, vérifie son empreinte et le plan APT, installe la mise à jour puis se relance. Le bouton **Installer** s’active seulement quand une nouvelle version est disponible.

Depuis la 6.1 ou la 6.2, utilisez le [paquet Debian](#installation) ou l’ancien bouton **Vérifier sur GitHub**. Le parcours en deux boutons sera disponible pour les mises à jour suivantes. Consultez les [notes de la 6.3](docs/release-6.3.0.md).

La [recherche des applications locales et le tri par date](docs/release-6.2.0.md) restent disponibles dans **Applications**.

## Installation

[Téléchargez PaqLift 6.3.0](https://github.com/Scowolf6/PaqLift/raw/refs/heads/main/distributions/6.3.0/PaqLift_6.3.0_all.deb) et ouvrez le fichier dans l’installateur de paquets de votre distribution. Dans le menu des applications, cherchez **PaqLift**. Pour tester sans modifier votre ordinateur, utilisez le mode *Démonstration*.

Pour vérifier le téléchargement, placez [le fichier .sha256](https://github.com/Scowolf6/PaqLift/raw/refs/heads/main/distributions/6.3.0/PaqLift_6.3.0_all.deb.sha256) à côté du paquet. Dans ce dossier, exécutez `sha256sum -c PaqLift_6.3.0_all.deb.sha256`.

### Installation ou mise à jour par APT

Vous pouvez passer directement de **PaqLift 6.2**, **PaqLift 6.1**, **PaqLift 6.0**, **PaqLift 5**, **PaqLift 4** ou **UninstallPro 3** à la version 6. Son paquet Debian conserve le nom `uninstallpro` pour permettre la mise à jour sans désinstallation préalable. Fermez l’ancienne fenêtre, puis ouvrez un terminal dans le dossier contenant le paquet de la version 6.3.0.

```bash
sudo apt install ./PaqLift_6.3.0_all.deb
paqlift --installer-icone
paqlift
```

**Retrouver l’icône** — Ouvrez le menu des applications et cherchez **PaqLift**. Sur le bureau, si nécessaire, faites un clic droit sur l’icône et choisissez *Autoriser le lancement*. Si le bureau masque les fichiers, utilisez le menu ou épinglez PaqLift au dock. Les favoris de la version 4 peuvent pointer vers son ancien lanceur. Remplacez-les par le nouveau.

**Depuis le ZIP Git** — Ouvrez un terminal dans le dossier extrait et lancez `sh ./installer.sh`. Le script vérifie l’empreinte du paquet, invoque APT, prépare l’icône dans votre session et ouvre PaqLift. N’utilisez `sudo` que pour la commande APT.

Pour construire le paquet depuis le dépôt, exécutez `./construire-deb.sh` puis `sudo apt install ./dist/PaqLift_6.3.0_all.deb`. La construction fonctionne sans privilèges. APT installe les dépendances nécessaires à l’interface.

| Pour… | Lancer |
| --- | --- |
| Découvrir l’application sur un inventaire fictif | `paqlift --demo` |
| Examiner son poste sans autoriser de modification | `paqlift --lecture-seule` |
| Ouvrir directement le catalogue APT | `paqlift --catalogue` |
| Choisir un thème | `paqlift --theme sombre`, `clair` ou `contraste` |
| Ouvrir les outils ou réparer l’icône | `paqlift --outils` |
| Vérifier l’installation sans démarrer Qt | `paqlift --diagnostic` |
| Choisir la langue | `paqlift --lang en` ou `paqlift --lang fr` |
| Simuler puis, si souhaité, autoriser une opération | `paqlift` |

Lancez PaqLift depuis votre session habituelle. L’interface n’a pas besoin de privilèges administrateur. Les modifications exigent la version installée. Les opérations système passent par polkit.

## Les outils

Ouvrez **Tous les outils** avec **Ctrl + T**.

![La partition système, les volumes APT, Snap et Flatpak et le classement par taille sur les données de démonstration.](docs/captures/stockage.png)

| Outil | Ce que vous pouvez faire |
| --- | --- |
| Stockage | Consulter l’espace libre sur la partition système et les logiciels les plus volumineux. |
| Snap et Flatpak | Filtrer les applications, vérifier leur source et préparer leur retrait si le gestionnaire est installé. |
| Historique | Relire les opérations et préparer une réinstallation depuis les sources disponibles. |
| Dossiers restants | Repérer les noms de dossiers correspondant à d’anciens logiciels et ouvrir leur emplacement. |
| Peu utilisés | Examiner le dernier indice d’activité sur 30, 60, 90 ou 180 jours. Les cas sans données restent inconnus. |
| Démarrage | Désactiver ou réactiver un lanceur XDG pour votre compte. |
| Projets locaux | Classer les projets par date ou par nom et consulter les pistes de désinstallation. |
| Mises à jour | Vérifier et installer une version depuis GitHub. Les options APT regroupent l’index local et le minuteur quotidien. |
| Icône du bureau | Créer ou réparer le raccourci personnel. |

| Applications hors APT | Historique des opérations |
| :---: | :---: |
| [![Applications Snap et Flatpak](docs/captures/sources.png)](docs/captures/sources.png) | [![Historique local en mode démonstration](docs/captures/historique.png)](docs/captures/historique.png) |

Les captures et l’animation utilisent des données fictives. Les commandes de mise à jour automatique sont désactivées par défaut. Elles nécessitent une [source APT configurée](docs/mises-a-jour.md) distribuant la prochaine version. Le projet ne configure aucun serveur à votre place.

## Du logiciel au plan de retrait

![Liste des applications APT, tri, sélection et fiche de Blender](docs/captures/applications.png)

1. **Retrouvez le bon paquet.** Ouvrez *Applications* ou *Paquets APT*. Utilisez **Ctrl + K** pour chercher dans tous les paquets et les lanceurs personnels. Les catégories sont regroupées dans la liste déroulante.
2. **Comparez les tailles.** Triez par volume et consultez la part de chaque logiciel dans le total installé connu.
3. **Examinez l’impact.** Cochez un ou plusieurs paquets. Simulez un retrait simple ou une purge. Les retraits supplémentaires sont signalés séparément.
4. **Décidez en connaissance de cause.** Enregistrez le plan ou annulez. Si vous confirmez, PaqLift recalcule le plan et compare les opérations avant l’appel à dpkg.

<p align="center"><img src="docs/captures/simulation.png" width="510" alt="Aperçu de trois retraits, dont deux paquets supplémentaires. Les opérations réelles sont désactivées en démonstration."></p>

### Nettoyage

Dans **Nettoyage**, le filtre **Dépendances** reprend les suggestions de la simulation APT. **Configurations** permet d’examiner les restes de paquets déjà retirés. **Vider le cache APT…** estime le volume des archives avant de proposer leur nettoyage. Les exports CSV reprennent la liste filtrée et sont enregistrés localement.

## Accessibilité

Utilisez **Alt + 0** pour revenir au tableau de bord, **Ctrl + F** pour chercher, les **flèches** pour parcourir, **Espace** pour cocher et **Ctrl + Entrée** pour simuler. **F1** ouvre l’aide. Le menu **Préférences** propose le français ou l’anglais, trois thèmes, une taille de texte de 100 à 200 % et la réduction des animations. Sur une petite fenêtre, la fiche s’ouvre avec **Entrée**.

| Gestion des applications | Contraste élevé et texte agrandi |
| :---: | :---: |
| [![Applications](docs/captures/applications.png)](docs/captures/applications.png) | [![Contraste élevé à 150 %](docs/captures/contraste.png)](docs/captures/contraste.png) |

## Périmètre et précautions

- La fenêtre principale regroupe les paquets APT et les applications du menu personnel. Les outils Snap et Flatpak sont facultatifs. Les installations manuelles et AppImage sont accessibles dans **Projets locaux**.
- Seul APT propose une simulation des dépendances. Snap et Flatpak affichent la cible, la source et les avertissements propres à leur format.
- Une réinstallation récupère la version proposée par le gestionnaire. Elle ne restaure ni la version initiale ni vos fichiers.
- Les raccourcis et les icônes dépendent du bureau installé. Une marque APT « manuel » peut venir de l’installation d’Ubuntu.
- La taille cumulée des paquets reste une estimation. Les fichiers personnels peuvent subsister après une purge.
- Un changement de plan ou la présence de certains composants sensibles bloque l’opération. Sauvegardez vos données importantes avant de désinstaller. Un export CSV ne permet pas de restaurer le système.

## Développement

Retrouvez [les branches par fonctionnalité](docs/branches.md) pour passer du code d’une fonctionnalité à ses tests. Les contributions partent de [`develop`](https://github.com/Scowolf6/PaqLift/tree/develop). La branche `main` reste la référence stable.

```bash
sudo apt install python3 python3-pyqt5 libqt5svg5 dpkg-dev desktop-file-utils python3-gi libglib2.0-bin
/usr/bin/python3 src/paqlift.py --demo
/usr/bin/python3 -m unittest discover -s tests -v
./construire-deb.sh
/usr/bin/python3 tools/verifier.py
/usr/bin/python3 tools/test-lanceur.py
```

Le code lancé depuis les sources reste en lecture seule. La suite de tests inclut un inventaire APT isolé et des interactions Qt hors écran. Voir [l’architecture et les vérifications](docs/architecture.md) et le [guide de contribution](CONTRIBUTING.md).

## Licence

PaqLift est distribué sous [GNU GPL version 3](LICENSE). Les icônes des logiciels visibles dans les captures proviennent du thème du bureau. Le paquet ne redistribue pas ces icônes tierces.

Projet de [**Scowolf**](https://github.com/Scowolf6). Consultez les [notes de version](docs/release-6.3.0.md), l’[historique](CHANGELOG.md) et les [consignes de sécurité](SECURITY.md).
