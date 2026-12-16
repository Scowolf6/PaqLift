#!/bin/sh
# Prépare une publication locale. Aucun envoi ni changement de clé.
set -eu
umask 022
if [ "$#" -ne 3 ]; then
    echo "Usage : $0 paquet.deb empreinte-cle-gpg nouveau-dossier" >&2
    exit 2
fi
package=$(realpath "$1")
fingerprint=$2
destination=$3
printf '%s\n' "$fingerprint" | grep -Eq '^([a-fA-F0-9]{40}|[a-fA-F0-9]{64})$' || exit 2
test "$(dpkg-deb -f "$package" Package)" = uninstallpro
test "$(dpkg-deb -f "$package" Architecture)" = all
version=$(dpkg-deb -f "$package" Version)
printf '%s\n' "$version" | grep -Eq '^[A-Za-z0-9.~+-]+$' || exit 2
mkdir -- "$destination"
cd "$destination"
cp -- "$package" "PaqLift_${version}_all.deb"
export LC_ALL=C
dpkg-scanpackages . /dev/null > Packages
grep -q '^Package: uninstallpro$' Packages
gzip -9nc Packages > Packages.gz
{
    printf 'Origin: PaqLift\nLabel: PaqLift\nDate: %s\nSHA256:\n' "$(date -Ru)"
    for index in Packages Packages.gz; do
        hash=$(sha256sum "$index" | cut -d' ' -f1)
        printf ' %s %16s %s\n' "$hash" "$(stat -c %s "$index")" "$index"
    done
} > Release
gpg --export-options export-minimal --export "$fingerprint" > paqlift.gpg
test -s paqlift.gpg
gpg --local-user "$fingerprint" --digest-algo SHA256 --output InRelease --clearsign Release
gpg --no-default-keyring --keyring "$PWD/paqlift.gpg" --verify InRelease
echo "Dépôt signé prêt dans $PWD. Aucun fichier envoyé."
