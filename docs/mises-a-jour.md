# Distribuer les mises à jour de PaqLift

## Pour les utilisateurs

Le paquet téléchargeable fonctionne seul. Pour mettre à jour manuellement, téléchargez le nouveau .deb puis installez-le avec APT. Le champ `Package` doit rester `uninstallpro` et la version doit augmenter.

**Outils et stockage → Mises à jour** consulte les index APT locaux. Le minuteur facultatif `paqlift-update.timer` demande une autorisation d’administration lors de son activation. Il planifie un contrôle quotidien pour l’ordinateur. Pour le désactiver, rouvrez cette même page. La consultation manuelle et le minuteur se limitent au paquet `uninstallpro`. Tout plan qui prévoit d’autres modifications est écarté.

Le minuteur n’ajoute aucune clé, n’active aucune source et ne lance aucune mise à niveau générale. L’actualisation des index est confiée à Ubuntu. Si aucune source APT ne publie PaqLift, l’indication « Aucune version plus récente dans l’index local » ne renseigne pas sur les fichiers proposés sur GitHub.

## Canal GitHub à partir de la version 6.1

Le bouton **Vérifier sur GitHub** consulte sur demande le fichier distributions/latest.json de la branche main. Publiez le numéro de version, le SHA-256 et le paquet correspondant dans le même commit. Le contrôle de l’empreinte détecte un fichier incohérent. Comme les deux fichiers ont la même origine, cela ne fournit pas la garantie indépendante d’une signature APT. Ubuntu prend en charge l’installation du fichier téléchargé.

## Pour le mainteneur

L’archive Git contient la préparation d’un dépôt APT plat. Aucun hôte, compte de publication ou secret n’est livré. Vous pouvez rester sur les téléchargements manuels.

### 1. Préparer et signer

Installez les outils `dpkg-dev` et `gnupg` sur la machine de publication. Utilisez une clé de signature dédiée dont vous maîtrisez la sauvegarde et la révocation. La clé privée reste hors du projet. Vérifiez la version dans `packaging/control` et `src/style.py`, puis exécutez les tests et construisez le paquet.

Le troisième argument du script doit être un dossier inexistant. Remplacez le second argument par l’empreinte complète de votre clé.

```bash
./construire-deb.sh
/usr/bin/python3 tools/verifier.py
gpg --list-secret-keys --fingerprint
sh tools/depot-apt.sh dist/PaqLift_6.0.0_all.deb EMPREINTE_COMPLETE ../paqlift-apt-6.0.0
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
