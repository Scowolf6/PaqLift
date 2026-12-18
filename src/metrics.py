"""Résumé local du disque et du journal dpkg, lu hors du fil graphique."""
from __future__ import annotations

import gzip
import shutil
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

DAYS = 90
EVENTS = {"install", "upgrade", "remove", "purge"}


@dataclass(frozen=True)
class Snapshot:
    today: date
    # Du jour le plus ancien au plus récent. None signale un historique absent.
    activity: tuple
    disk: Optional[tuple]
    partial: bool = False


def daily_counts(root, today):
    """Lire uniquement les dates et types d'opérations. Garder un budget de lecture."""
    beginning = today - timedelta(days=DAYS - 1)
    totals = [0] * DAYS
    oldest = None
    partial = False
    budget = 32 * 1024 * 1024
    for filename in ("dpkg.log", "dpkg.log.1", "dpkg.log.2.gz",
                     "dpkg.log.3.gz", "dpkg.log.4.gz"):
        path = root/filename
        if not path.is_file() or path.is_symlink():
            continue
        try:
            opener = gzip.open if filename.endswith(".gz") else open
            with opener(path, "rb") as stream:
                day = stamp = None
                while budget > 0:
                    line = stream.readline(65536)
                    if not line:
                        break
                    budget -= len(line)
                    if len(line) < 21:
                        continue
                    if line[:10] != stamp:
                        try:
                            day = date.fromisoformat(line[:10].decode("ascii"))
                        except ValueError:
                            continue
                        stamp = line[:10]
                    if day > today:
                        continue
                    if oldest is None or day < oldest:
                        oldest = day
                    if day >= beginning:
                        fields = line.split(None, 3)
                        if len(fields) == 4 and fields[2].decode("ascii", "replace") in EVENTS:
                            totals[(day-beginning).days] += 1
        except (OSError, EOFError, ValueError):
            partial = True
        if budget <= 0:
            partial = True
            break
        if oldest and oldest < beginning:
            break
    missing = DAYS if not oldest else max(0, (oldest-beginning).days)
    return tuple([None]*missing + totals[missing:]), partial


def snapshot(demo=False, today=None, directory=Path("/var/log")):
    today = today or date.today()
    if demo:
        # Données illustratives, exclusivement pour le mode de démonstration.
        pattern = (5, 7, 6, 9, 11, 8, 6, 9, 10, 8, 11, 14, 13, 15, 12,
                   9, 10, 8, 7, 11, 14, 13, 16, 15, 17, 14, 13, 15, 12, 14)
        return Snapshot(today, pattern[7:]+pattern[:7]+pattern[17:]+pattern[:17]+pattern,
                        (256*1024**2, 156*1024**2, 100*1024**2))
    try:
        disk = tuple(value//1024 for value in shutil.disk_usage("/"))
    except OSError:
        disk = None
    stats, limited = daily_counts(directory, today)
    return Snapshot(today, stats, disk, limited)


def inventory():
    from catalogue import scan
    from chronology import index_packages
    from localapps import attach
    data = scan()
    attach(data)
    index_packages(data)
    return data, snapshot()
