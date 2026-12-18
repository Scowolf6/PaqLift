# PaqLift 7.0.0

18 décembre 2026 · [Paquet Debian](https://github.com/Scowolf6/PaqLift/raw/refs/heads/main/distributions/7.0.0/PaqLift_7.0.0_all.deb) · [Empreinte SHA-256](../distributions/7.0.0/PaqLift_7.0.0_all.deb.sha256)

## Retrouver une application

Ouvrez **Applications** ou pressez **Ctrl + K**. Tapez un nom puis comparez la source et l’identifiant avant de choisir. Une même application peut exister dans plusieurs formats, ou dans deux installations Flatpak distinctes. Le filtre **Sources → Doublons possibles** signale les noms proches après normalisation. Il laisse chaque installation en place.

![La grille des applications affiche la source sur chaque vignette et conserve la simulation à droite.](captures/grille.png)

- APT, Snap et Flatpak conservent leur propre mécanisme de gestion. Les cases à cocher concernent APT.
- PaqLift retrouve les lanceurs personnels, notamment CyberBot. Un reçu reconnu permet de vérifier les fichiers à retirer. Pour un simple raccourci, ouvrez **Tous les outils → Projets locaux**.
- Pour les AppImage reconnues et les exécutables personnels admissibles, la corbeille reçoit seulement le fichier confirmé. Un raccourci ou un profil peut subsister.
- Les commandes locales et les métadonnées Python et npm des emplacements pris en charge sont consultables par source. Les modules sont en lecture seule. PaqLift ne parcourt pas tous les environnements virtuels ni tous les projets du disque.

## Choisir sa vue et examiner les effets

Le tableau de bord affiche les dernières installations datées. **Par taille** revient au classement par volume. Les dates estimées portent le signe ≈. Les dates inconnues restent en fin de liste. Passez de la liste à la grille à côté de **Sources**. Les préférences proposent Menthe, Bleu et Iris, ainsi que le contraste élevé et la réduction des animations.

Sur un écran de portable, le bouton de simulation reste sous les informations défilantes. Sur une fenêtre étroite, ouvrez **Détails**. Le volume récupérable affiché pour un plan APT simple repose sur les tailles installées connues. Les données personnelles et les effets des scripts d’installation peuvent modifier le gain réel. Après un retrait réussi par APT, Snap ou Flatpak, un lien permet de contrôler les dossiers restants. PaqLift ne les efface pas automatiquement.

## Emporter une liste

Ouvrez **Tous les outils → Sauvegardes**. Enregistrez une liste JSON puis ouvrez-la sur le poste à comparer. Les entrées absentes peuvent être préparées une par une depuis les sources disponibles. Les noms des projets locaux et des AppImage servent de repères. Conservez les installateurs et sauvegardez vos données séparément. La liste ne contient ni les fichiers de profil ni les versions exactes à restaurer.

## Mettre à jour

Depuis PaqLift 6.3, ouvrez **Mises à jour → Vérifier → Installer** puis acceptez la demande du système. Pour installer le paquet téléchargé, ouvrez son dossier dans un terminal.

```bash
sudo apt install ./PaqLift_7.0.0_all.deb
paqlift --version
```

Le nom Debian reste `uninstallpro`. Vous pouvez activer l’avis de nouvelle version dans **Préférences**. L’avis consulte GitHub au démarrage et ne lance aucune installation.

Pour un autre logiciel, choisissez **Mises à jour → Mise à jour des applications → Rechercher les mises à jour**. APT utilise son index local. La recherche consulte Snap et Flatpak lorsqu’ils sont disponibles. Vérifiez la sélection puis confirmez la version proposée. Si plusieurs paquets APT doivent évoluer ensemble, ou si le gestionnaire ne confirme plus la cible, utilisez l’outil de votre distribution.

## Validation

- Vérification du contenu du paquet, de l’empreinte, du menu et du raccourci de bureau. Lancement Qt hors écran.
- Passage de 6.3.0 à 7.0.0 avec APT et dpkg dans une racine temporaire. Les dépendances y sont déclarées pour le test. Les copies installées ont des propriétaires adaptés à la session sans privilèges. Le contrôle du paquet d’origine est exécuté séparément par le client 6.3.
- Installation de CyberBot 0.14.0 dans un profil de test avec un chemin XDG personnalisé puis consultation en lecture seule.
- Vérification d’une mise à jour individuelle avec un dépôt APT local de test. Une empreinte incorrecte a bloqué la transaction avant dpkg.
- Snap, Flatpak, l’autorisation graphique et le téléchargement de mise à jour ont été testés avec des réponses simulées. Leur parcours complet reste à valider sur un bureau Ubuntu avec les gestionnaires installés.
