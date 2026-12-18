# Préparer une version de PaqLift

Le projet est maintenu dans [Scowolf6/PaqLift](https://github.com/Scowolf6/PaqLift). Le code et les fichiers de construction sont sous GPL-3.0-only.

## Vérifier une construction

Depuis une copie propre de la version 7.0.0, exécutez les commandes ci-dessous.

```bash
/usr/bin/python3 -m unittest discover -s tests -v
desktop-file-validate packaging/paqlift.desktop
./construire-deb.sh
/usr/bin/python3 tools/verifier.py
/usr/bin/python3 tools/test-lanceur.py
(cd dist && sha256sum -c PaqLift_7.0.0_all.deb.sha256)
```

Le dossier local `dist/` reste hors du suivi Git. Le répertoire [distributions/7.0.0](../distributions/7.0.0) contient le paquet de référence et son empreinte. Le [guide d’architecture](architecture.md) détaille les vérifications sur une machine virtuelle.

## Préparer la version suivante

1. Mettez à jour le numéro de version, les métadonnées de construction et le journal des changements.
2. Contrôlez les essais automatisés, la mise à jour depuis une version précédente et l’interface graphique sur les systèmes visés. Utilisez des paquets de test en machine virtuelle pour le parcours administrateur.
3. Créez une nouvelle distribution dans son propre répertoire. Mettez à jour les liens de téléchargement et les notes de version.
4. Vérifiez que le code correspondant est accessible. Conservez les versions publiées et leur empreinte d’origine.

Pour distribuer les mises à jour depuis une source APT signée, consultez le [guide de mises à jour](mises-a-jour.md).
