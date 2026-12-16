# PaqLift 4.0.0 — Voir les effets d’un retrait APT

UninstallPro devient PaqLift. La nouvelle interface met en évidence les paquets qu’APT prévoit de retirer en plus de votre sélection.

- Explorez votre inventaire par catégorie et comparez la taille des paquets.
- Enregistrez une simulation ou exportez les résultats d’une recherche en CSV.
- Choisissez un thème clair, sombre ou très contrasté et agrandissez le texte jusqu’à 200 %.
- Découvrez l’application sur des données fictives ou consultez votre poste en lecture seule.

## Installer ou mettre à jour

Téléchargez le paquet et son fichier de contrôle dans un même dossier. Fermez l’ancienne version si elle est ouverte.

```bash
sha256sum -c PaqLift_4.0.0_all.deb.sha256
sudo apt install ./PaqLift_4.0.0_all.deb
paqlift --demo
```

Le paquet s’appelle toujours `uninstallpro` dans dpkg. Vous pouvez ensuite lancer **PaqLift** depuis le menu ou avec `paqlift`.

## Points à connaître

Le logiciel gère les paquets APT et dpkg. Une purge ne garantit pas la suppression des données personnelles. Le mot de passe est demandé par le système pour les modifications. Les tests locaux portent sur des inventaires isolés et l’interface Qt hors écran. Le parcours complet avec polkit sur Ubuntu reste à valider.
