# Les branches de PaqLift

[Voir toutes les branches](https://github.com/Scowolf6/PaqLift/branches) · [Comparer `main` et `develop`](https://github.com/Scowolf6/PaqLift/compare/main...develop) · [Comprendre l’architecture](architecture.md)

La branche [`main`](https://github.com/Scowolf6/PaqLift/tree/main) contient la version stable et sa documentation. La branche [`develop`](https://github.com/Scowolf6/PaqLift/tree/develop) réunit les changements à vérifier avant la prochaine version.

## Évolutions de PaqLift 7

| Branche | Périmètre | Tests |
| --- | --- | --- |
| [feature/catalogue-unifie](https://github.com/Scowolf6/PaqLift/tree/feature/catalogue-unifie) | Recherche multi-source, doublons, grille et affichage adaptatif | [Sources](../tests/test_sources.py) et [interface](../tests/test_v7.py) |
| [feature/sauvegarde-entretien](https://github.com/Scowolf6/PaqLift/tree/feature/sauvegarde-entretien) | Listes JSON, réinstallation et contrôle des dossiers | [Sauvegardes](../tests/test_backup.py) |
| [feature/actualisation-logiciels](https://github.com/Scowolf6/PaqLift/tree/feature/actualisation-logiciels) | Mises à jour individuelles et avis de version | [Mises à jour](../tests/test_software.py) |

## Mise à jour intégrée depuis la 6.3

La branche [`feature/mise-a-jour-integree`](https://github.com/Scowolf6/PaqLift/tree/feature/mise-a-jour-integree) réunit [les boutons et la progression](../src/updateview.py), [la vérification du paquet](../src/selfupdate.py), [les tests d’interface](../tests/test_updateview.py) et [les cas de refus](../tests/test_selfupdate.py).

## Applications et tri depuis la version 6.2

- [`feature/tri-installation`](https://github.com/Scowolf6/PaqLift/tree/feature/tri-installation) contient la [lecture des journaux dpkg](../src/chronology.py) et les [tests des dates et des tris](../tests/test_chronology.py).
- [`feature/applications-locales`](https://github.com/Scowolf6/PaqLift/tree/feature/applications-locales) ajoute les [lanceurs personnels](../src/localapps.py), la [vérification des reçus](../src/receipts.py) et les [tests de conservation des fichiers](../tests/test_localapps.py).

## Exemple de revue en deux minutes

1. Ouvrez [la comparaison de la simulation APT](https://github.com/Scowolf6/PaqLift/compare/main...feature/simulation-apt). Le test sélectionne Blender et l’une de ses extensions. Le total attendu reste de 411 Mio, même si Blender apparaît deux fois.
2. Dans [le catalogue](../src/catalogue.py), cherchez la fonction `simulate`. Elle déduplique la sélection et sépare les dépendances supplémentaires.
3. Retrouvez ce test dans [les fichiers de `develop`](https://github.com/Scowolf6/PaqLift/tree/develop/tests). La seconde vérification couvre le refus d’une purge qui toucherait une application installée.

Les fonctionnalités de la version 6 existaient déjà dans l’[historique d’origine](https://github.com/Scowolf6/PaqLift/commits/4dec93ec1145b4ee4453c1f0ad085b2f50446fc9). Chaque branche ci-dessous ajoute deux tests ciblés sur un domaine. Elle conserve le projet complet pour qu’on puisse toujours le lancer. Les six premiers commits et les étiquettes de version restent inchangés.

## Gérer les logiciels

| Domaine et branche | Code | Vérification |
|---|---|---|
| Catalogue et recherche<br>[`feature/catalogue-recherche`](https://github.com/Scowolf6/PaqLift/tree/feature/catalogue-recherche) | [`catalogue.py`](../src/catalogue.py) | [Filtrer par taille, architecture et marque APT](https://github.com/Scowolf6/PaqLift/blob/feature/catalogue-recherche/tests/test_catalogue_recherche.py) |
| Simulation et purge APT<br>[`feature/simulation-apt`](https://github.com/Scowolf6/PaqLift/tree/feature/simulation-apt) | [`catalogue.py`](../src/catalogue.py) · [`transaction.py`](../src/transaction.py) | [Éviter les doublons et refuser une purge qui touche un autre paquet](https://github.com/Scowolf6/PaqLift/blob/feature/simulation-apt/tests/test_simulation_apt.py) |
| Cache APT<br>[`feature/nettoyage-cache`](https://github.com/Scowolf6/PaqLift/tree/feature/nettoyage-cache) | [`transaction.py`](../src/transaction.py) | [Revalider le cache après renommage ou disparition des archives](https://github.com/Scowolf6/PaqLift/blob/feature/nettoyage-cache/tests/test_nettoyage_cache.py) |
| Réinstallation APT<br>[`feature/reinstallation`](https://github.com/Scowolf6/PaqLift/tree/feature/reinstallation) | [`market.py`](../src/market.py) | [Vérifier la cible multiarchitecture et les dépendances du plan](https://github.com/Scowolf6/PaqLift/blob/feature/reinstallation/tests/test_reinstallation.py) |
| Applications Snap<br>[`feature/snap`](https://github.com/Scowolf6/PaqLift/tree/feature/snap) | [`market.py`](../src/market.py) | [Vérifier la révision et le canal du Snap avant le retrait](https://github.com/Scowolf6/PaqLift/blob/feature/snap/tests/test_snap.py) |
| Applications Flatpak<br>[`feature/flatpak`](https://github.com/Scowolf6/PaqLift/tree/feature/flatpak) | [`market.py`](../src/market.py) | [Distinguer les branches, les sources et les installations Flatpak](https://github.com/Scowolf6/PaqLift/blob/feature/flatpak/tests/test_flatpak.py) |

## Comprendre l’activité du PC

| Domaine et branche | Code | Vérification |
|---|---|---|
| Tableau de bord<br>[`feature/tableau-de-bord`](https://github.com/Scowolf6/PaqLift/tree/feature/tableau-de-bord) | [`dashboard.py`](../src/dashboard.py) · [`metrics.py`](../src/metrics.py) | [Contrôler les 90 jours du graphique, y compris le 29 février](https://github.com/Scowolf6/PaqLift/blob/feature/tableau-de-bord/tests/test_tableau_de_bord.py) |
| Occupation du disque<br>[`feature/stockage`](https://github.com/Scowolf6/PaqLift/tree/feature/stockage) | [`insights.py`](../src/insights.py) | [Classer les 25 applications les plus lourdes sans gonfler les totaux](https://github.com/Scowolf6/PaqLift/blob/feature/stockage/tests/test_stockage.py) |
| Historique local<br>[`feature/historique`](https://github.com/Scowolf6/PaqLift/tree/feature/historique) | [`insights.py`](../src/insights.py) | [Conserver le contexte des opérations et limiter le journal à 2 000 entrées](https://github.com/Scowolf6/PaqLift/blob/feature/historique/tests/test_historique.py) |
| Fichiers résiduels<br>[`feature/residus`](https://github.com/Scowolf6/PaqLift/tree/feature/residus) | [`insights.py`](../src/insights.py) | [Écarter les retraits échoués et les applications réinstallées](https://github.com/Scowolf6/PaqLift/blob/feature/residus/tests/test_residus.py) |
| Fréquence d’utilisation<br>[`feature/utilisation`](https://github.com/Scowolf6/PaqLift/tree/feature/utilisation) | [`insights.py`](../src/insights.py) | [Distinguer les usages rares, récents et inconnus au seuil de 30 jours](https://github.com/Scowolf6/PaqLift/blob/feature/utilisation/tests/test_utilisation.py) |

## Utiliser et configurer PaqLift

| Domaine et branche | Code | Vérification |
|---|---|---|
| Démarrage de session<br>[`feature/demarrage`](https://github.com/Scowolf6/PaqLift/tree/feature/demarrage) | [`startup.py`](../src/startup.py) | [Respecter la priorité des préférences utilisateur au démarrage](https://github.com/Scowolf6/PaqLift/blob/feature/demarrage/tests/test_demarrage.py) |
| Mises à jour de PaqLift<br>[`feature/mises-a-jour`](https://github.com/Scowolf6/PaqLift/tree/feature/mises-a-jour) | [`updates.py`](../src/updates.py) | [Revalider la version de départ et la disponibilité de la mise à jour](https://github.com/Scowolf6/PaqLift/blob/feature/mises-a-jour/tests/test_mises_a_jour.py) |
| Icône et lanceur de bureau<br>[`feature/lanceur`](https://github.com/Scowolf6/PaqLift/tree/feature/lanceur) | [`desktop.py`](../src/desktop.py) | [Préserver un raccourci valide et rétablir son droit d’exécution](https://github.com/Scowolf6/PaqLift/blob/feature/lanceur/tests/test_lanceur.py) |
| Export CSV<br>[`feature/export-csv`](https://github.com/Scowolf6/PaqLift/tree/feature/export-csv) | [`dialogs.py`](../src/dialogs.py) | [Préserver les accents et neutraliser les formules de tableur](https://github.com/Scowolf6/PaqLift/blob/feature/export-csv/tests/test_export_csv.py) |
| Accessibilité et langues<br>[`feature/accessibilite`](https://github.com/Scowolf6/PaqLift/tree/feature/accessibilite) | [`graph.py`](../src/graph.py) · [`lang.py`](../src/lang.py) | [Tester le clavier et les descriptions du graphique en français et en anglais](https://github.com/Scowolf6/PaqLift/blob/feature/accessibilite/tests/test_accessibilite.py) |

## Vérifier une branche localement

Dans une copie du dépôt, après avoir installé les [dépendances de développement](../README.md#développement), enregistrez vos changements en cours puis lancez ces commandes.

```bash
git switch develop
git log --graph --oneline --decorate --all -n 40
QT_QPA_PLATFORM=offscreen /usr/bin/python3 -m unittest discover -s tests -p 'test_simulation_apt.py' -v
QT_QPA_PLATFORM=offscreen /usr/bin/python3 -m unittest discover -s tests -v
```

Pour reproduire le cas de Blender dans l’interface, lancez `/usr/bin/python3 src/paqlift.py --demo`. Choisissez Blender et ouvrez l’aperçu. Vérifiez la liste des dépendances puis fermez la fenêtre. Le mode démonstration utilise des données fictives.

## Pour la suite

Créez une branche courte par changement depuis `develop`. Par exemple, une option de tri dans le catalogue peut vivre sur `feature/tri-par-version`. Une correction du raccourci de bureau peut vivre sur `fix/icone-bureau`. Ouvrez une demande d’intégration vers `develop` et vérifiez les tests. Pour préparer une version, comparez ensuite `develop` à `main`.

Les branches de ce tableau servent de repères pour la revue de la version 6. Si une branche est retirée plus tard, remplacez son lien par celui du commit intégré. Les nouvelles branches de travail peuvent être supprimées après intégration. Voir [le guide de contribution](../CONTRIBUTING.md) et [la procédure de publication](publication.md).
