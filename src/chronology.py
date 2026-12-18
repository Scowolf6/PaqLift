"""Date de la dernière installation, distincte d’une simple mise à jour."""
import gzip
import re
import zlib
from datetime import datetime
from pathlib import Path

from lang import t


def index_packages(data, root=Path("/var/log"), now=None, budget=32 * 1024 * 1024):
    """Parcourir les rotations les plus récentes en premier, sans journaliser les noms."""
    now = now or datetime.now()
    found = set()
    files = ["dpkg.log"] + [f"dpkg.log.{i}{ext}" for i in range(1, 13) for ext in ("", ".gz")]
    for name in files:
        path = root / name
        if budget <= 0:
            break
        latest = {}
        try:
            if path.is_symlink() or not path.is_file():
                continue
            opener = gzip.open if name.endswith(".gz") else open
            with opener(path, "rb") as stream:
                while budget > 0:
                    line = stream.readline(min(65536, budget))
                    if not line:
                        break
                    budget -= len(line)
                    parts = line.split(None, 5)
                    if len(parts) < 5 or parts[2] not in (b"install", b"remove", b"purge"):
                        continue
                    try:
                        key = data.resolve(parts[3].decode("ascii"))
                        if key in found or key not in data.entries or data.entries[key].residual:
                            continue
                        stamp = line[:19].decode("ascii")
                        if not re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", stamp):
                            continue
                        when = datetime.fromisoformat(stamp)
                    except (ValueError, UnicodeError):
                        continue
                    if when > now:
                        continue
                    latest[key] = when if parts[2] == b"install" else None
                # Une rotation tronquée ne permet pas de connaître son dernier événement.
                if budget <= 0 and stream.read(1):
                    break
        except (OSError, EOFError, zlib.error):
            continue
        for key, when in latest.items():
            data.entries[key].installed = when
        found.update(latest)


def date_text(item, short=False):
    if item.installed is None:
        return t("Date inconnue", "Date unknown")
    value = item.installed.strftime("%d/%m/%Y" if t("fr", "en") == "fr" else "%Y-%m-%d")
    if not short:
        value += item.installed.strftime(" · %H:%M")
    return ("≈ " if item.estimated else "") + value


def ordering(row, sort):
    """Toujours repousser les valeurs absentes en fin de liste."""
    if sort in (3, 4):
        d = row.installed
        seconds = d.toordinal()*86400 + d.hour*3600 + d.minute*60 + d.second if d else 0
        return d is None, -seconds if sort == 3 else seconds
    if sort in (1, 5):
        return row.kib is None, -(row.kib or 0) if sort == 1 else (row.kib or 0)
    raise ValueError(sort)
