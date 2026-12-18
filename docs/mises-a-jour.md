# Distribuer les mises à jour de PaqLift

## Pour les utilisateurs

Dans PaqLift 6.3 ou ultérieur, ouvrez **Mises à jour**, cliquez sur **Vérifier** et lisez le numéro de version proposé. Cliquez sur **Installer** pour accepter le téléchargement et l’installation. L’autorisation passe par polkit. PaqLift affiche la progression, contrôle la version avec dpkg et redémarre dans votre session.

Pour passer de la 6.1 ou de la 6.2 à la 7.0, utilisez **Vérifier sur GitHub → Télécharger** et confirmez dans l’installateur Ubuntu, ou exécutez `sudo apt install ./PaqLift_7.0.0_all.deb` dans le dossier du fichier. Fermez ensuite l’ancienne fenêtre et relancez PaqLift.

Depuis la version 7, **Préférences → Signaler les mises à jour de PaqLift** active une lecture du manifeste au démarrage. Le réglage est facultatif. Le bouton **Mise à jour des applications** concerne les autres logiciels et ne modifie ni le canal GitHub ni le minuteur de PaqLift.

## Fonctionnement du canal GitHub

- La recherche manuelle consulte `distributions/latest.json` sur la branche `main` de `Scowolf6/PaqLift`. La fenêtre transmet les numéros de version et l’empreinte attendue au programme installé après le clic sur **Installer**.
- Le programme vérifie la version installée et refuse les retours en arrière ou un paquet bloqué. Le processus de téléchargement abandonne ses privilèges pour le compte `_apt`, relit le manifeste et récupère le .deb depuis l’adresse HTTPS fixée par PaqLift. Une redirection ou un changement de version interrompt l’opération.
- La vérification couvre l’empreinte SHA-256, le nom `uninstallpro`, la version et l’architecture `all`. APT simule la mise à niveau. Un contrôle avant dpkg vérifie de nouveau les actions et le contenu de l’archive. Le dossier temporaire est nettoyé à la fin du traitement.
- Le dépôt GitHub fournit à la fois le paquet et l’empreinte. Le contrôle détecte une incohérence entre les deux. La confiance dépend du dépôt et de la connexion HTTPS. Pour une signature indépendante du canal de téléchargement, configurez un dépôt APT signé.

## Options APT

**Afficher les options APT** consulte les index locaux. Le minuteur facultatif `paqlift-update.timer` est désactivé par défaut et vérifie ces index une fois par jour. Il n’effectue aucune recherche sur GitHub. Il ne modifie ni les sources ni les clés. L’actualisation des index reste confiée au système.

## Pour le mainteneur

Conservez le nom Debian `uninstallpro` et augmentez la version dans `packaging/control` et `src/style.py`. Publiez le .deb, son empreinte et `distributions/latest.json` dans le même commit. Vérifiez le paquet de la branche stable et la mise à niveau depuis la version précédente.

L’archive Git contient la préparation d’un dépôt APT plat. Aucun hôte, compte de publication ou secret n’est livré. Vous pouvez rester sur les téléchargements manuels.

### 1. Préparer et signer

Installez les outils `dpkg-dev` et `gnupg` sur la machine de publication. Utilisez une clé de signature dédiée dont vous maîtrisez la sauvegarde et la révocation. La clé privée reste hors du projet. Vérifiez la version dans `packaging/control` et `src/style.py`, puis exécutez les tests et construisez le paquet.

Le troisième argument du script doit être un dossier inexistant. Remplacez le second argument par l’empreinte complète de votre clé.

```bash
./construire-deb.sh
/usr/bin/python3 tools/verifier.py
gpg --list-secret-keys --fingerprint
sh tools/depot-apt.sh dist/PaqLift_7.0.0_all.deb EMPREINTE_COMPLETE ../paqlift-apt-7.0.0
```

Le script vérifie le nom technique et l’architecture du paquet, prépare `Packages`, `Packages.gz` et `Release`, génère `InRelease`, exporte la clé publique `paqlift.gpg` puis vérifie la signature. En cas d’échec, laissez le dossier incomplet hors ligne. Déployez exclusivement les fichiers publics du dossier produit sur l’hébergement HTTPS que vous avez choisi. Publiez l’empreinte de la clé par un canal indépendant.

### 2. Configurer une machine de test

Après validation de l’empreinte avec `gpg --show-keys --fingerprint paqlift.gpg`, copiez la clé publique dans un trousseau dédié. Effectuez les premiers essais dans une machine virtuelle.

```bash
sudo install -d -m 0755 /etc/apt/keyrings
sudo install -m 0644 paqlift.gpg /etc/apt/keyrings/paqlift.gpg
```

Exemple de contenu du fichier `/etc/apt/sources.list.d/paqlift.list`, avec une adresse fictive à remplacer par celle du répertoire contenant `InRelease`.

```text
deb [signed-by=/etc/apt/keyrings/paqlift.gpg] https://exemple.invalid/paqlift/ ./
```

```bash
sudo apt update
apt-cache policy uninstallpro
apt-get -s --only-upgrade install uninstallpro
```

Vérifiez l’origine, la version et la liste exacte des modifications. Refusez toute erreur de signature. N’activez le minuteur que si la source est celle que vous souhaitez utiliser. Les changements de dépendances peuvent nécessiter une installation manuelle.

### 3. Vérifier la planification

```bash
systemctl list-timers paqlift-update.timer
journalctl -u paqlift-update.service --no-pager -n 40
```

Si la source est retirée, désactivez d’abord le minuteur dans PaqLift. Utilisez ensuite les réglages des sources logicielles d’Ubuntu pour désactiver cette adresse.
