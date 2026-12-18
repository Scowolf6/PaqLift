# PaqLift 6.3.0 · 18 décembre 2026

## Installer cette version

Fermez PaqLift. Téléchargez [PaqLift_6.3.0_all.deb](https://github.com/Scowolf6/PaqLift/raw/refs/heads/main/distributions/6.3.0/PaqLift_6.3.0_all.deb) et ouvrez un terminal dans le dossier du fichier.

```bash
sudo apt install ./PaqLift_6.3.0_all.deb
paqlift --version
```

La commande doit afficher `PaqLift 6.3.0`. Le nom Debian `uninstallpro` permet de remplacer les anciennes versions. Ouvrez PaqLift normalement depuis le menu Ubuntu.

## Les prochaines mises à jour

1. Cliquez sur **Mises à jour → Vérifier**. La fenêtre affiche la version proposée. Si vous êtes à jour, le bouton **Installer** reste désactivé.
2. Pour accepter cette version, cliquez sur **Installer** et autorisez la demande système. PaqLift ne vous demande jamais de saisir votre mot de passe dans son interface.
3. Gardez la fenêtre ouverte. La progression indique le téléchargement, les vérifications, l’installation et le contrôle de la nouvelle version. Seul PaqLift redémarre.

Si le téléchargement est interrompu, la version a changé ou l’autorisation est annulée, cliquez de nouveau sur **Vérifier**. Si APT est occupé, attendez la fin de l’opération en cours. En cas d’erreur de configuration de paquet, consultez le message d’APT avant de réessayer. Une erreur de relance après installation se résout en rouvrant PaqLift depuis le menu.

## Limites

La recherche utilise le dépôt GitHub public de PaqLift. La mise à jour intégrée exige une connexion HTTPS directe, le compte système `_apt`, une installation Debian fonctionnelle et un agent polkit. Le plan est refusé si d’autres paquets doivent changer. Dans ce cas, ouvrez le .deb avec APT et vérifiez le plan proposé.

Le mode lecture seule autorise la vérification. Le mode démonstration reste hors ligne. Le [minuteur facultatif](mises-a-jour.md) conserve son fonctionnement avec les dépôts APT configurés.
