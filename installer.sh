#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ "$(id -u)" -eq 0 ]; then
    echo "Lancez ce script avec votre compte habituel. Il demandera sudo pour APT." >&2
    exit 1
fi
if [ ! -f dist/PaqLift_6.0.0_all.deb ]; then
    sh ./construire-deb.sh
fi
(cd dist && sha256sum -c PaqLift_6.0.0_all.deb.sha256)
sudo apt install ./dist/PaqLift_6.0.0_all.deb
/usr/bin/paqlift --installer-icone || echo "Le menu Applications reste disponible."
exec /usr/bin/paqlift
