# Préparer le dépôt GitHub et la version 5.0.0

L’archive de livraison contient le dossier caché `.git`. La branche `main` contient PaqLift 5.0.0. Le travail précédemment nommé `paqlift-en-cours` est déjà intégré à son historique. Les tags disponibles sont `v5.0.0`, `v4.0.0` et `uninstallpro-v3.0.0`.

## 1. Vérifier les fichiers

Décompressez le ZIP avec `unzip` et ouvrez le dossier `PaqLift-5.0.0` dans un terminal. Évitez de créer un nouveau dépôt à l’intérieur de ce dossier.

```bash
git status
git log --oneline -4
git tag
git remote -v
(cd dist && sha256sum -c PaqLift_5.0.0_all.deb.sha256)
```

Le dépôt fourni est autonome. La commande `git remote -v` ne doit afficher aucune destination sur une extraction neuve. Le dossier local `dist/` est exclu des commits. Le paquet est destiné aux fichiers de la release.

## 2. Relier le bon compte

Créez un dépôt vide nommé **PaqLift** sur le compte GitHub souhaité, ou reprenez le dépôt utilisé pour la première archive. Pour un dépôt neuf, laissez les options README, licence et fichier gitignore décochées puisque le projet les fournit déjà.

Copiez l’URL de clonage du dépôt cible. Remplacez `TON_COMPTE` et le nom du dépôt si nécessaire.

```bash
git remote add origin https://github.com/TON_COMPTE/PaqLift.git
git remote -v
git fetch origin
git branch -r
```

Avec plusieurs comptes, utilisez l’URL SSH correspondant à votre clé ou vérifiez le compte actif de votre gestionnaire d’identifiants. Ne placez pas de jeton dans l’URL. Si `origin` existe déjà, vérifiez sa destination avant de poursuivre.

## 3. Choisir la méthode d’envoi

### Dépôt vide ou ancienne branche main issue du premier ZIP

Si `origin/main` existe, `git merge-base --is-ancestor origin/main main && echo "Historique compatible"` doit confirmer que l’historique local prolonge celui du serveur. Dans ce cas, ou si le dépôt est vide, les commandes suivantes envoient le code et le tag de la version.

```bash
git push -u origin main
git push origin v5.0.0
```

Pour inclure les deux tags historiques, utilisez `git push origin v4.0.0 uninstallpro-v3.0.0`.

### Dépôt déjà rempli avec un autre historique

Préservez le contenu existant. Pour examiner le projet dans une branche distincte, choisissez un nom encore libre et lancez `git push origin main:refs/heads/import-paqlift-5`. Si les historiques n’ont aucun ancêtre commun, le plus simple pour un projet autonome est de créer un dépôt vide dédié. Évitez tout envoi forcé.

## 4. Soigner la présentation

- **Description suggérée** — Gestionnaire de logiciels Ubuntu avec aperçu APT, Snap, Flatpak, suivi du stockage et démarrage de session.
- **Sujets suggérés** — `ubuntu`, `debian`, `apt`, `snap`, `flatpak`, `python`, `pyqt5`, `linux-desktop`, `accessibility`, `package-manager`.
- **Visuel** — La capture `docs/captures/applications.png` montre le logiciel en mode démo. Le logo carré est dans `assets/paqlift-512.png`.
- **Signalements** — Activez le signalement privé des vulnérabilités si votre dépôt le permet. Les modèles de tickets et de demandes d’intégration sont déjà inclus.
- **Auteur** — Le paquet utilise une adresse technique non distribuable afin de préserver la vie privée du mainteneur. Pour les futures versions, vous pouvez la remplacer dans `packaging/control` par votre contact public. Toute modification du paquet exige une nouvelle construction et une nouvelle empreinte.
- **Licence** — La version fournie porte la licence GPL-3.0-only. Vérifiez vos droits sur le code et les visuels avant de rendre le dépôt public.

## 5. Préparer la release

Si GitHub Actions est activé, le workflow lance les tests et prépare un paquet sur Ubuntu. Il ne publie aucune release. Contrôlez le résultat de la suite et terminez la recette en machine virtuelle indiquée dans [l’architecture](architecture.md).

Dans **Releases**, créez un brouillon associé au tag `v5.0.0`. Utilisez le titre **PaqLift 5.0.0 — Un lanceur accessible et huit outils pour Ubuntu** et les [notes préparées](release-5.0.0.md). Ajoutez `PaqLift_5.0.0_all.deb` et `PaqLift_5.0.0_all.deb.sha256` issus de la même construction. Gardez le brouillon ou indiquez une préversion pendant la validation sur Ubuntu. Vous décidez de la publication et de sa visibilité.

Les fichiers d’une release sont téléchargeables manuellement. Pour proposer à vos utilisateurs une source APT signée, consultez le [guide de mises à jour](mises-a-jour.md).
