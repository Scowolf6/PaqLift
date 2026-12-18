#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ "$(id -u)" -eq 0 ]; then
    echo "Lancez ce script avec votre compte habituel. Il demandera sudo pour APT." >&2
    exit 1
fi
version=$(awk '/^Version: / {print $2}' packaging/control)
package="PaqLift_${version}_all.deb"
if [ ! -f "dist/$package" ]; then
    sh ./construire-deb.sh
fi
(cd dist && sha256sum -c "$package.sha256")
sudo apt install "./dist/$package"
/usr/bin/paqlift --installer-icone || echo "Le menu Applications reste disponible."
exec /usr/bin/paqlift
