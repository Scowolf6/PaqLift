<div align="center">
  <img src="assets/paqlift-256.png" alt="" width="104">
  <h1>PaqLift</h1>
  <p><strong>Découvrez ce qu’APT va retirer avant de confirmer.</strong></p>
  <p>Ubuntu et Debian · Python et Qt · Version 4.0.0 · GPL v3</p>
  <p><a href="#installation">Installer</a> · <a href="docs/guide.md">Guide</a> · <a href="#accessibilité">Accessibilité</a> · <a href="CONTRIBUTING.md">Contribuer</a> · <a href="CHANGELOG.md">Nouveautés</a></p>
</div>

![PaqLift en mode démonstration. La liste des applications affiche Blender et sa fiche de 374 Mio.](docs/captures/applications.png)

Supprimer une bibliothèque peut entraîner le retrait d’autres logiciels. PaqLift montre d’abord les paquets supplémentaires qu’APT prévoit de retirer. Vous pouvez examiner la liste, enregistrer le plan ou annuler sans saisir votre mot de passe.

<details>
<summary>Voir la démonstration animée de 11 secondes</summary>

![Recherche de Blender, simulation, vérification de deux dépendances fictives, tri par taille et passage au thème sombre](docs/captures/visite.gif)

Dans l’exemple fictif, le retrait de Blender entraînerait celui de deux extensions. La fenêtre les place en tête de liste et affiche une estimation de 411 Mio. Le mode démonstration interdit toute modification.
</details>

## Installation

PaqLift succède à **UninstallPro**. Son paquet Debian conserve le nom `uninstallpro` pour permettre la mise à jour sans désinstallation préalable. Fermez l’ancienne fenêtre, puis ouvrez un terminal dans le dossier contenant le paquet de la version 4.0.0.

```bash
sudo apt install ./PaqLift_4.0.0_all.deb
paqlift --demo
```

Pour construire le paquet depuis le dépôt, exécutez `./construire-deb.sh` puis `sudo apt install ./dist/PaqLift_4.0.0_all.deb`. La construction fonctionne sans privilèges. APT installe les dépendances nécessaires à l’interface.

| Pour… | Lancer |
| --- | --- |
| Découvrir l’application sur un inventaire fictif | `paqlift --demo` |
| Examiner son poste sans autoriser de modification | `paqlift --lecture-seule` |
| Simuler puis, si souhaité, autoriser une opération | `paqlift` |

Lancez PaqLift depuis votre session habituelle. L’interface n’a pas besoin de privilèges administrateur. Les opérations réelles exigent la version installée et un agent graphique polkit.

## Du logiciel au plan de retrait

1. **Retrouvez le bon paquet.** Cherchez un nom, une description ou une architecture. Ouvrez *Tous les paquets* si le programme ne fournit aucun lanceur.
2. **Comparez les tailles.** Triez par volume et consultez la part de chaque logiciel dans le total installé connu.
3. **Examinez l’impact.** Cochez un ou plusieurs paquets. Simulez un retrait simple ou une purge. Les retraits supplémentaires sont signalés séparément.
4. **Décidez en connaissance de cause.** Enregistrez le plan ou annulez. Si vous confirmez, PaqLift recalcule le plan et compare les opérations avant l’appel à dpkg.

<p align="center"><img src="docs/captures/simulation.png" width="510" alt="Aperçu de trois retraits, dont deux paquets supplémentaires. Les opérations réelles sont désactivées en démonstration."></p>

### Nettoyage

La rubrique **Dépendances** reprend les suggestions de la simulation APT. **Configurations** permet d’examiner les restes de paquets déjà retirés. **Cache APT** estime le volume des archives avant de proposer leur nettoyage. Les exports CSV reprennent la liste filtrée et sont enregistrés localement.

## Accessibilité

Utilisez **Ctrl + F** pour chercher, les **flèches** pour parcourir, **Espace** pour cocher et **Ctrl + Entrée** pour simuler. **F1** ouvre l’aide. Le menu **Accessibilité** propose trois thèmes, une taille de texte de 100 à 200 % et la réduction des animations. Sur une petite fenêtre, la fiche s’ouvre avec **Entrée**.

| Thème sombre | Contraste élevé et texte agrandi |
| :---: | :---: |
| [![Thème sombre](docs/captures/sombre.png)](docs/captures/sombre.png) | [![Contraste élevé à 150 %](docs/captures/contraste.png)](docs/captures/contraste.png) |

## Périmètre et précautions

- Le catalogue couvre APT et dpkg. Snap, Flatpak, AppImage et les installations manuelles hors dpkg ne sont pas recensés.
- Les raccourcis et les icônes dépendent du bureau installé. Une marque APT « manuel » peut venir de l’installation d’Ubuntu.
- La taille cumulée des paquets reste une estimation. Les fichiers personnels peuvent subsister après une purge.
- Un changement de plan ou la présence de certains composants sensibles bloque l’opération. Sauvegardez vos données importantes avant de désinstaller. Un export CSV ne permet pas de restaurer le système.

## Développement

```bash
sudo apt install python3 python3-pyqt5 libqt5svg5 dpkg-dev desktop-file-utils
/usr/bin/python3 src/paqlift.py --demo
/usr/bin/python3 -m unittest discover -s tests -v
./construire-deb.sh
```

Le code lancé depuis les sources reste en lecture seule. La suite de tests inclut un inventaire APT isolé et des interactions Qt hors écran. Voir [l’architecture et les vérifications](docs/architecture.md) et le [guide de contribution](CONTRIBUTING.md).

## Licence

PaqLift est distribué sous [GNU GPL version 3](LICENSE). Les icônes des logiciels visibles dans les captures proviennent du thème du bureau. Le paquet ne redistribue pas ces icônes tierces.

Projet de **Scowolf**.
