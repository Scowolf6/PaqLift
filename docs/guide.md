# Prendre en main PaqLift

PaqLift 4.0 remplace UninstallPro 3.0. Le paquet conserve le nom technique `uninstallpro` pour que dpkg reconnaisse la mise à jour. Le menu des applications affiche **PaqLift**. L’ancienne commande fonctionne toujours.

## Installation et mise à jour

Fermez l’ancienne fenêtre. Ouvrez un terminal dans le dossier qui contient le fichier téléchargé et vérifiez le plan proposé par APT avant de confirmer.

~~~bash
sudo apt install ./PaqLift_4.0.0_all.deb
dpkg-query -W uninstallpro
paqlift --version
~~~

La version attendue est **4.0.0**. L’installation peut télécharger les dépendances Qt. Si le menu conserve l’ancien nom, déconnectez puis rouvrez votre session. Lancez l’interface avec votre compte habituel. Une session graphique avec agent polkit est nécessaire pour les modifications.

## Essayer sans risque de retrait

- **Démonstration** avec `paqlift --demo`. Explorez l’inventaire fictif, ouvrez Blender et simulez son retrait. Deux extensions fictives apparaissent en tête de liste. Aucun accès à APT n’est nécessaire.
- **Lecture seule** avec `paqlift --lecture-seule`. Consultez vos paquets réels et simulez un retrait. Les actions administratives sont indisponibles.
- **Mode normal** avec `paqlift`. Seule la version installée propose de valider une opération. Polkit gère l’authentification.

## Examiner un retrait

1. Recherchez un logiciel dans **Applications** ou ouvrez **Tous les paquets**. La recherche porte sur la catégorie active et ignore les accents.
2. Ouvrez la fiche avec **Entrée**. Pour un retrait groupé, cochez chaque paquet. Les coches ont priorité sur la ligne surlignée. Un filtre peut en masquer certaines. **Voir la sélection** permet de les relire. Changer de catégorie les réinitialise.
3. Gardez **Purger les configurations** décoché pour conserver les configurations système gérées par dpkg. Cochez cette option pour demander leur purge. Elle ne garantit pas l’effacement des données personnelles.
4. Lancez la simulation. Les paquets supplémentaires figurent en premier. Vérifiez chaque nom et consultez **Sortie APT**. La taille affichée additionne les tailles installées connues. L’espace récupéré peut différer.
5. En cas de doute, annulez. Sinon, cochez la confirmation et autorisez l’opération dans la fenêtre système. Ne fermez pas la session pendant le traitement. Une opération interrompue peut avoir modifié une partie des paquets.

L’inventaire et les plans exportés restent sur votre ordinateur. Ils peuvent révéler les logiciels installés. Relisez-les avant tout partage. Ils ne constituent pas une sauvegarde ou un mécanisme d’annulation.

## Nettoyage

- **Dépendances** regroupe les paquets signalés par la simulation du nettoyage automatique d’APT. Vérifiez chaque paquet. Pour traiter tout le groupe, cliquez sur **Tout cocher** puis simulez le retrait. La limite est de 512 paquets par lot.
- **Configurations** regroupe les paquets déjà retirés pour lesquels dpkg signale des configurations restantes. La purge est alors la seule action proposée.
- **Cache APT** indique la taille des archives .deb complètes. Le nettoyage supprime aussi les téléchargements partiels. Les programmes installés restent en place. Le nettoyage est limité au chemin APT standard.
- **Manuels** reflète la marque d’installation APT. Ubuntu peut avoir préinstallé ces paquets.

## Accessibilité

Ouvrez **Accessibilité** pour changer le thème, agrandir le texte de 100 à 200 % ou réduire les animations. Les préférences sont enregistrées avec Qt dans les paramètres de votre compte. Sur un écran étroit, le menu réunit les catégories et le bouton **Détails** ouvre la fiche.

| Raccourci | Fonction |
| --- | --- |
| Tab / Maj + Tab | Parcourir les commandes |
| Ctrl + F | Rechercher |
| Alt + 1 à 8 | Ouvrir une catégorie |
| Ctrl + M | Ouvrir ou fermer le menu compact |
| Flèches / Espace | Parcourir et cocher |
| Ctrl + A dans la liste | Cocher les résultats |
| Entrée / Ctrl + Entrée | Ouvrir les détails / simuler |
| Échap | Fermer le dialogue, vider la recherche ou décocher |
| F5 / Ctrl + E | Actualiser / exporter les résultats |
| Ctrl + , | Ouvrir les préférences |
| Ctrl + + / Ctrl + − / Ctrl + 0 | Agrandir / réduire / réinitialiser |
| F1 | Lire l’aide |

## En cas de problème

- **Inventaire partiel** — lisez l’avertissement et relancez avec F5. Si un raccourci manque, cherchez le nom du paquet dans **Tous les paquets**.
- **Opération bloquée** — un paquet protégé, un changement inattendu, un avertissement APT ou un état incomplet peut empêcher la validation. Examinez le détail avant une nouvelle tentative.
- **APT occupé** — patientez jusqu’à la fin des mises à jour. Laissez les fichiers de verrouillage en place.
- **Lecture seule inattendue** — vérifiez que vous ouvrez l’application installée depuis le menu et que pkexec ainsi qu’un agent d’authentification sont disponibles.
- **Raccourcis de lanceur** — les noms et icônes sont lus dans les raccourcis système. Une initiale colorée remplace une icône introuvable. Une seule entrée est présentée par paquet.

Le périmètre couvre les paquets Debian connus de dpkg. Les applications Snap, Flatpak et AppImage disposent de leur propre mécanisme d’installation.
