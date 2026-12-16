# Contribuer à PaqLift

Les contributions peuvent concerner le code, la documentation, les traductions, la lisibilité des écrans ou l’expérience au clavier.

## Avant de commencer

1. Vérifiez les tickets existants. Décrivez le résultat attendu et donnez un exemple reproductible en mode démo.
2. Créez une branche à partir de `main`. Gardez une seule modification fonctionnelle par demande d’intégration.
3. Installez les dépendances indiquées dans le README et travaillez avec `/usr/bin/python3`.

## Vérifications locales

```bash
/usr/bin/python3 -m unittest discover -s tests -v
desktop-file-validate packaging/paqlift.desktop
./construire-deb.sh
/usr/bin/python3 tools/verifier.py
/usr/bin/python3 tools/test-lanceur.py
(cd dist && sha256sum -c PaqLift_6.0.0_all.deb.sha256)
```

Pour une modification d’interface, vérifiez les trois thèmes, la navigation avec Tab, Entrée et Espace, le zoom à 200 % et une fenêtre de 800 × 600. Lancez `/usr/bin/python3 tools/captures.py` pour reproduire les captures à partir de données fictives. L’option `--gif` utilise FFmpeg. Les icônes varient selon le thème local.

Pour une modification de la gestion des paquets, ajoutez un test de refus en plus du cas nominal. Ne lancez jamais de retrait sur la machine du contributeur ou dans le workflow partagé. Les essais qui exigent polkit et dpkg doivent se faire sur une machine virtuelle jetable avec des paquets factices.

## Demande d’intégration

Indiquez ce qui change, comment le reproduire et les vérifications effectuées. Ne joignez aucun identifiant, journal brut, inventaire personnel ou capture de votre poste. Les changements acceptés suivent la licence GPL v3 du projet.
