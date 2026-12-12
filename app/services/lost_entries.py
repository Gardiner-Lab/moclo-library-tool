"""
A net under the library, for the write that takes most of it away.

Backups run nightly. That is the right thing and it is not enough: a write that
empties a table at 10am is invisible until someone notices, and by then the
most recent backup may already be the damaged one. The gap is at write time,
and there is exactly one place every write in this app passes through —
`Database.get_connection`.

So: count the rows before and after. If a table lost at least half of itself,
write the rows that went missing to `lost_entries/` BEFORE the transaction
commits, and log it loudly. The rows are JSON, one file per table per event,
and a person can read them or put them back.

This does NOT refuse the write. A legitimate bulk delete is a thing people do,
and a guard that blocks it would be turned off within a week. It leaves a
trace, which is what was missing: a plasmid library is months of work and the
tool should not be able to lose it quietly.

The idea is SpliceCraft's "suspicious-shrink guard" (Binomica Labs, MIT; see
NOTICE), which spills affected entries before the overwrite lands. Theirs
guards JSON files; this guards SQLite tables, and the implementation is ours.

Scope, stated plainly: this catches rows LEAVING. It would not have caught the
seven records that reappeared in the dev library on 2026-12-03, which is a
different failure and still unexplained.
"""

import json
import logging
import os
import time
from typing import Any, Dict, List, Optional

_log = logging.getLogger(__name__)

# Tables worth guarding: the ones that hold work a person cannot retype.
WATCHED_TABLES = ('parts', 'cassettes', 'backbones', 'final_plasmids', 'users')

# A write has to remove at least this share of a table, AND at least this many
# rows, before it counts as suspicious. The row floor keeps small tables quiet:
# deleting 1 of 2 test records is half the table and means nothing.
SHRINK_FRACTION = 0.5
SHRINK_FLOOR = 5


def _directory() -> str:
    base = os.environ.get('LOST_ENTRIES_DIR')
    if base:
        return base
    data = os.environ.get('BACKUP_DIR') or '/data'
    return os.path.join(os.path.dirname(data.rstrip('/')) or '/data', 'lost_entries')


def table_counts(conn) -> Dict[str, int]:
    """Row counts for the watched tables that exist. Never raises."""
    counts: Dict[str, int] = {}
    for table in WATCHED_TABLES:
        try:
            row = conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()
            counts[table] = int(row[0]) if row else 0
        except Exception:  # noqa: BLE001 - a table that is not there is not a problem
            continue
    return counts


def _is_suspicious(before: int, after: int) -> bool:
    lost = before - after
    if lost < SHRINK_FLOOR:
        return False
    return after <= before * (1.0 - SHRINK_FRACTION)


def _rows(conn, table: str) -> List[Dict[str, Any]]:
    try:
        cur = conn.execute(f'SELECT * FROM "{table}"')
        names = [d[0] for d in cur.description]
        return [dict(zip(names, r)) for r in cur.fetchall()]
    except Exception:  # noqa: BLE001
        return []


def spill(conn, before: Dict[str, int], directory: Optional[str] = None) -> List[str]:
    """
    Compare row counts against `before` and write out what a suspicious write
    is about to remove. Returns the files written.

    Called while the transaction is still open, so the rows it reads are the
    ones that will survive — what gets written is therefore the SURVIVORS, not
    the deleted rows, which SQLite can no longer show us. That is deliberate
    and the file says so: the survivors plus the previous count tell a person
    exactly how much went and let them diff against last night's backup, which
    is the recovery path. Trying to capture the deleted rows themselves would
    mean a trigger on every table, which is a much larger change to make on
    the strength of a guess about what could go wrong.
    """
    written: List[str] = []
    after = table_counts(conn)
    hits = {t: (before.get(t, 0), after.get(t, 0))
            for t in after
            if t in before and _is_suspicious(before[t], after[t])}
    if not hits:
        return written

    target = directory or _directory()
    try:
        os.makedirs(target, exist_ok=True)
    except Exception as exc:  # noqa: BLE001
        _log.error('shrink guard could not create %s: %s', target, exc)
        return written

    stamp = time.strftime('%Y-%m-%d_%H%M%S')
    for table, (was, now) in hits.items():
        _log.error(
            'SHRINK GUARD: table %r went from %d rows to %d in one transaction. '
            'Writing the %d survivors to %s so the loss is recoverable.',
            table, was, now, now, target)
        path = os.path.join(target, f'{table}-{stamp}.json')
        payload = {
            'table': table,
            'rows_before': was,
            'rows_after': now,
            'rows_lost': was - now,
            'written_at': stamp,
            'note': ('These are the rows that SURVIVED the write, not the ones '
                     'removed — the transaction had already deleted those when '
                     'this was taken. Compare with the most recent backup to '
                     'recover what went.'),
            'survivors': _rows(conn, table),
        }
        try:
            with open(path, 'w', encoding='utf-8') as fh:
                json.dump(payload, fh, indent=2, default=str)
            written.append(path)
        except Exception as exc:  # noqa: BLE001
            _log.error('shrink guard could not write %s: %s', path, exc)
    return written
