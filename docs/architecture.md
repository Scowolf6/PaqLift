# Architecture et vérifications

## Répartition des responsabilités

| Module | Responsabilité |
| --- | --- |
| `src/catalogue.py` | Lecture dpkg, marques APT, raccourcis du bureau, filtres, données fictives et simulation |
| `src/sources.py` | Regroupement par source, découverte locale et repérage des noms similaires |
| `src/backup.py` | Liste JSON, validation des identifiants et comparaison avec l’inventaire |
| `src/software.py` | Sélection d’une mise à jour et nouvelle vérification de la cible |
| `src/notices.py` | Consultation facultative du manifeste au lancement, avec temporisation |
| `src/dashboard.py` | Cartes interactives, classement par date ou taille et occupation du disque |
| `src/metrics.py` | Mesures du disque et agrégation journalière de dpkg |
| `src/graph.py` | Courbe vectorielle, graduations, survol et clavier |
| `src/paqlift.py` | Fenêtre principale, actions, préférences et tâches d’arrière-plan |
| `src/widgets.py` et `src/style.py` | Composants Qt, libellés d’accessibilité, thèmes et icônes |
| `src/dialogs.py` | Confirmation, export, aide et préférences |
| `src/transaction.py` | Vérification des plans et préparation de la commande administrative |
| `src/updateview.py` | Vérification manuelle, progression et relance dans la session graphique |
| `src/releases.py` | Accès HTTPS au dépôt public et contrôle du manifeste |
| `src/selfupdate.py` | Vérification du paquet et de la version, simulation et installation par APT |
| `src/admin.py` | Assistant installé, invoqué par pkexec |
| `src/gate.py` | Comparaison finale dans le protocole APT avant dpkg |

La liste exploite le modèle de données de Qt. Le traitement de l’inventaire et les simulations s’exécutent dans un fil de travail tandis que les widgets restent dans le fil graphique. Les préférences de thème, de zoom et de mouvement sont enregistrées par QSettings. PaqLift ne comporte aucun service de télémétrie.

## Déroulement d’une demande

1. L’interface lit les états `installed` et `config-files`. Le nom binaire et l’architecture permettent de distinguer des variantes d’un même paquet. Une liste incomplète de marques ou de dépendances produit un avertissement.
2. L’utilisateur choisit des paquets. La simulation APT s’exécute sans élévation. PaqLift distingue les retraits demandés des retraits supplémentaires. La taille cumulée utilise le champ `Installed-Size` de dpkg, en Kio.
3. La fenêtre refuse l’application en cas de marque essentielle, protégée ou bloquée, pour plusieurs composants de session, en présence d’une opération inattendue ou si la simulation ne couvre pas toute la sélection.
4. Après confirmation explicite, pkexec appelle uniquement l’assistant installé. L’interface ne lit pas le mot de passe. L’assistant relit l’inventaire et refait la simulation avec des commandes fixes. Il compare une empreinte de l’action, de la sélection et des noms, versions et architectures.
5. Avant dpkg, le point de contrôle `DPkg::Pre-Install-Pkgs` compare à nouveau les lignes d’opération du protocole v3. Un format inconnu ou une liste divergente déclenche un refus. Le nettoyage du cache est une opération indépendante qui vérifie le chemin APT standard et l’état des archives complètes.
6. L’interface signale le résultat et relit l’inventaire. Un échec ultérieur de dpkg peut laisser des changements partiels. PaqLift ne fournit aucune restauration transactionnelle.

Les simulations APT ne verrouillent pas la base des paquets. La comparaison supplémentaire vise les changements entre aperçu et exécution. Elle ne garantit ni le succès des scripts de maintenance des paquets, ni le bon fonctionnement ultérieur de tous les logiciels.

## Outils disponibles depuis la version 5

- `desktop.py` résout le répertoire XDG, vérifie le lanceur installé et gère la copie par utilisateur. Le script `packaging/paqlift` traite aussi les diagnostics et les échecs précoces de Qt.
- `workshop.py` présente huit vues. Les lectures longues utilisent le même fil de travail que l’inventaire. Le mode démo emploie des données fictives et la lecture seule interdit les actions.
- `market.py` construit les commandes Snap et Flatpak à partir d’identifiants validés et d’une nouvelle lecture de la liste. Les actions Snap passent par polkit. Flatpak s’exécute dans la session utilisateur et délègue les permissions au gestionnaire. Les réinstallations APT comparent les résultats de deux simulations.
- `insights.py` calcule les volumes, extrait les indices d’usage et assemble les événements du journal SQLite et de dpkg. La recherche de résidus est bornée en temps et en nombre de fichiers.
- `startup.py` vérifie l’empreinte des lanceurs avant une écriture atomique dans les préférences XDG de la session.
- `updates.py` vérifie le candidat APT, rejette tout plan concernant d’autres paquets et limite les actions systemd au minuteur fourni. L’activation est explicite. Le [guide de diffusion](mises-a-jour.md) décrit la source nécessaire.
- `lang.py` sélectionne la langue au démarrage. Les sorties techniques des gestionnaires restent dans leur langue d’origine.

## Gestion par source en version 7

Les clés du catalogue multi-source restent distinctes des arguments de commande. Seules les entrées dpkg entrent dans les sélections APT. Les métadonnées Python, npm et XDG sont lues sans exécuter les logiciels. La comparaison des titres fournit un indice à examiner. Une liste JSON sert à proposer des réinstallations individuelles avec les mêmes contrôles que l’historique.

Pour une mise à niveau APT individuelle, le processus administrateur relit dpkg, simule le plan, compare les opérations puis demande la version exacte. Le point de contrôle vérifie le paquet, l’architecture et les versions sous verrou. Snap vérifie la révision proposée. Flatpak vérifie la portée, le dépôt et le commit. En cas de format inconnu, la proposition peut être absente ou refusée.

## Affichage de la version 6

La lecture de l’inventaire, des journaux et des volumes s’exécute dans le fil de travail. Le nouveau tableau de bord utilise QPainter et des boutons Qt. Le tracé ignore les dates antérieures au premier journal disponible. La lecture se limite à 90 jours et à 32 Mio de données. Les entrées dpkg de statut ne sont pas comptabilisées comme des opérations.

Le tableau de bord, la liste des paquets et les outils réagissent à la largeur disponible et au zoom. Le menu se replie, les deux zones du bas se superposent sur les écrans étroits, puis les trois cartes du haut passent aussi en colonne. Les données restent lisibles en texte, même si les lueurs sont désactivées en contraste élevé.

## Vérifications de la version 6.0.0

- Vues Qt redimensionnées de 420 × 560 à 1 920 × 1 080. Essais du zoom à 200 %, des thèmes et des raccourcis, de la navigation entre cartes, liste et outils, des journaux absents et des périodes incomplètes.
- Suite locale sous Debian 13, Python 3.13 et Qt 5.15. Les tests d’interface emploient la plateforme Qt hors écran.
- Inventaire éphémère avec dépendances fictives. Les outils réels dpkg-query, apt-mark et apt-get sont utilisés pour la lecture et la simulation.
- Validation de la détection de la mise à jour 5.0.0 vers 6.0.0 par APT avec dépendances simulées. Contrôle du remplacement des fichiers par dpkg dans une racine temporaire, avec des copies adaptées aux droits de l’utilisateur de test.
- Vérification du protocole v3 sur des retraits fictifs, avec arrêt avant toute modification de paquets réels.
- Contrôle des icônes et des deux raccourcis avec GIO. Le test relocalise leurs chemins dans une extraction temporaire et lance Qt en démonstration hors écran.
- Tests des formats Snap et Flatpak avec sorties simulées. Test du démarrage avec des lanceurs isolés, puis de la réversibilité des modifications.
- La compatibilité du mécanisme des mises à jour avec un index local signé a été vérifiée lors de la version 5. La version 6 conserve ce mécanisme.

Le fonctionnement réel de Snap, Flatpak, du minuteur systemd et de la signature par la clé du mainteneur reste à valider. Les opérations exigeant une session polkit et un bureau Ubuntu complet, ainsi que l’utilisation avec Orca, restent à confirmer sur ces environnements.

## Recette en machine virtuelle

1. Créer un instantané d’une session graphique Ubuntu dotée d’un agent polkit. Vérifier le lancement des deux commandes après mise à jour.
2. Tester la recherche par accent, la navigation au clavier, le thème contrasté, le zoom et l’annonce de la sélection par Orca.
3. En mode lecture seule, vérifier l’absence de bouton d’autorisation. Examiner l’export CSV et le plan texte.
4. Sur des paquets d’essai jetables, comparer le plan à APT, annuler l’authentification et vérifier que l’inventaire est inchangé. Tester ensuite le cas accepté et la purge des configurations d’essai.
5. Vérifier la recherche PaqLift dans le menu et le lancement depuis le Bureau. Tester la langue et l’affichage compact.
6. Installer des applications d’essai Snap et Flatpak. Contrôler la portée, le retrait, l’historique et la réinstallation. Comparer les traces d’usage avec et sans activités enregistrées.
7. Activer et désactiver le minuteur avec une source APT de test. Vérifier aussi le cas où la source est absente.
8. Restaurer l’instantané et consigner les versions de l’environnement dans le rapport.

## Références

- [Simulation et opérations apt-get](https://manpages.debian.org/bookworm/apt/apt-get.8.fr.html)
- [Configuration et protocole des points de contrôle APT](https://manpages.debian.org/bookworm/apt/apt.conf.5.en.html)
- [PyQt et ses licences](https://www.riverbankcomputing.com/software/pyqt/)
