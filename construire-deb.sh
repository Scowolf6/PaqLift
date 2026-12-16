#!/bin/sh
set -eu
cd "$(dirname "$0")"
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
cp -R packaging/. "$stage/"
mkdir -p "$stage/usr/share/uninstallpro" "$stage/usr/bin" "$stage/usr/share/icons/hicolor/256x256/apps"
cp src/*.py "$stage/usr/share/uninstallpro/"
chmod 755 "$stage/usr/share/uninstallpro/uninstall-helper.py"
cp assets/icon-256.png "$stage/usr/share/icons/hicolor/256x256/apps/uninstallpro.png"
printf '#!/bin/sh\nexec /usr/bin/python3 /usr/share/uninstallpro/uninstallpro.py "$@"\n' > "$stage/usr/bin/uninstallpro"
chmod 755 "$stage/usr/bin/uninstallpro"
dpkg-deb --build --root-owner-group "$stage" ./UninstallPro_3.0.0_all.deb
