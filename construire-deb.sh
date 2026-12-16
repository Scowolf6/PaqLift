#!/bin/sh
# Construction locale, sans privilèges et sans téléchargement.
set -eu
umask 022
cd "$(dirname "$0")"
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
trap 'exit 1' HUP INT TERM
chmod 755 "$stage"
mkdir -p dist
version=$(awk '/^Version: / {print $2}' packaging/control)
out="dist/PaqLift_${version}_all.deb"
install -Dm644 packaging/control "$stage/DEBIAN/control"
install -Dm755 packaging/paqlift "$stage/usr/bin/paqlift"
ln -s paqlift "$stage/usr/bin/uninstallpro"
for script in paqlift catalogue transaction style widgets dialogs admin gate; do
    install -Dm644 "src/$script.py" "$stage/usr/lib/paqlift/$script.py"
done
chmod 755 "$stage/usr/lib/paqlift/admin.py" "$stage/usr/lib/paqlift/gate.py"
for px in 32 48 64 128 256 512; do
    install -Dm644 "assets/paqlift-$px.png" "$stage/usr/share/icons/hicolor/${px}x${px}/apps/paqlift.png"
done
for asset in paqlift-128.png check.svg down.svg; do
    install -Dm644 "assets/$asset" "$stage/usr/share/paqlift/$asset"
done
install -Dm644 packaging/uninstallpro.desktop "$stage/usr/share/applications/uninstallpro.desktop"
install -Dm644 packaging/org.paqlift.manage.policy "$stage/usr/share/polkit-1/actions/org.paqlift.manage.policy"
install -Dm644 packaging/copyright "$stage/usr/share/doc/uninstallpro/copyright"
install -Dm644 docs/guide.md "$stage/usr/share/doc/uninstallpro/README.md"
(
    cd "$stage"
    du -sk usr | awk '{print "Installed-Size: "$1}' >> DEBIAN/control
    find usr -type f -print0 | LC_ALL=C sort -z | xargs -0 md5sum > DEBIAN/md5sums
)
# Même horodatage pour toutes les machines, compression compatible avec dpkg 1.19.
export SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-1797379200}
find "$stage" -exec touch -h -d "@$SOURCE_DATE_EPOCH" {} +
dpkg-deb --build --root-owner-group -Zxz "$stage" "$out"
(cd dist && sha256sum "$(basename "$out")" > "$(basename "$out").sha256")
