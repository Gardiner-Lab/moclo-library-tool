"""
Two small rules, each of which had already gone wrong once.

A number that is a guess says so, and it says so from ONE place: the
`n + 2500` plasmid approximation was written out in two files, free to drift
apart the way the four splices did.

And a write that takes most of the library away leaves a trace. The shrink
guard is SpliceCraft's idea (Binomica Labs, MIT; see NOTICE), for SQLite
tables rather than JSON files.
"""

import json
import os

import pytest

from app.services.lost_entries import (
    SHRINK_FLOOR, spill, table_counts,
)
from app.services.plasmid_size import (
    PlasmidSize, approximate_from_insert, plasmid_size,
)


class _Part:
    def __init__(self, sequence='', size=None):
        self.sequence = sequence
        self.size = size


# --- the number says whether it is known -------------------------------------

def test_a_recorded_size_is_reported_as_recorded():
    answer = plasmid_size(_Part('ACGT' * 40, size=1978))
    assert answer == PlasmidSize(1978, True)
    assert not answer.approximate


def test_a_linked_plasmid_beats_the_guess():
    """Parts made before `size` was recorded have none; the link repairs them."""
    answer = plasmid_size(_Part('ACGT' * 40), linked_size=1978)
    assert answer == PlasmidSize(1978, True)


def test_an_approximated_size_says_it_is_approximated():
    """
    A 141 bp guide module read as a 2.6 kb plasmid is how this was found. The
    number is still useful to the reaction calculator; presenting it as a fact
    is what was wrong.
    """
    answer = plasmid_size(_Part('A' * 141))
    assert answer.size == 141 + 2500
    assert answer.recorded is False
    assert answer.approximate is True


def test_something_already_plasmid_sized_is_not_padded():
    assert approximate_from_insert(5000) == 5000
    assert approximate_from_insert(1999) == 1999 + 2500


def test_nothing_to_go_on_is_not_a_number():
    assert plasmid_size(_Part('')) == PlasmidSize(None, False)


def test_the_rule_lives_in_exactly_one_place():
    """Two copies of one rule is how the splices drifted."""
    import subprocess
    out = subprocess.run(
        ['grep', '-rn', '2500', '--include=*.py', 'app/'],
        capture_output=True, text=True).stdout
    offenders = [ln for ln in out.splitlines()
                 if 'services/plasmid_size.py' not in ln
                 and not ln.split(':', 2)[-1].strip().startswith('#')]
    assert offenders == [], f'the approximation is written out again in:\n' + '\n'.join(offenders)


def test_the_browser_does_not_keep_its_own_copy_of_the_rule():
    """
    The guard only looked at Python, and three hand-written copies of
    `n >= 2000 ? n : n + 2500` grew in the page scripts meanwhile. The server
    resolves a plasmid size and says whether it is recorded; a page shows that
    answer or asks the person, and never invents a number of its own.
    """
    import subprocess
    out = subprocess.run(
        ['grep', '-rn', '2500', '--include=*.js', '--include=*.html', 'app/'],
        capture_output=True, text=True).stdout
    offenders = [ln for ln in out.splitlines()
                 if '/vendor/' not in ln
                 and not ln.split(':', 2)[-1].strip().startswith(('//', '*', '<!--'))]
    assert offenders == [], ('the approximation is written out again in the browser:\n'
                             + '\n'.join(offenders))


def test_the_model_and_the_designer_agree():
    """They used to hold separate copies of the same arithmetic."""
    from app.models.part import Part
    part = Part(id='x', name='n', part_type='Coding', sequence='A' * 141,
                overhang_5prime='AAAA', overhang_3prime='TTTT',
                lab_source='lab', contributor='c')
    from app.services.crispr_design import _part_plasmid_size as designer_size
    assert part.plasmid_size() == designer_size(part)
    assert part.plasmid_size_is_recorded() is False


# --- the net under the library ------------------------------------------------

def _make(conn, table, n):
    conn.execute(f'CREATE TABLE IF NOT EXISTS {table} (id TEXT, body TEXT)')
    conn.executemany(f'INSERT INTO {table} VALUES (?, ?)',
                     [(str(i), f'row {i}') for i in range(n)])


def test_a_write_that_empties_a_table_leaves_a_trace(tmp_path, monkeypatch):
    import sqlite3
    conn = sqlite3.connect(':memory:')
    _make(conn, 'parts', 40)
    before = table_counts(conn)
    assert before['parts'] == 40

    conn.execute('DELETE FROM parts WHERE CAST(id AS INTEGER) >= 3')
    written = spill(conn, before, directory=str(tmp_path))

    assert len(written) == 1
    saved = json.loads(open(written[0], encoding='utf-8').read())
    assert saved['table'] == 'parts'
    assert saved['rows_before'] == 40 and saved['rows_after'] == 3
    assert saved['rows_lost'] == 37
    assert len(saved['survivors']) == 3, 'what is left, so it can be diffed'
    assert 'SURVIVED' in saved['note'], 'the file is honest about what it holds'


def test_an_ordinary_delete_is_not_flagged(tmp_path):
    import sqlite3
    conn = sqlite3.connect(':memory:')
    _make(conn, 'parts', 40)
    before = table_counts(conn)
    conn.execute('DELETE FROM parts WHERE id = "1"')
    assert spill(conn, before, directory=str(tmp_path)) == []
    # Nothing spilled. (tmp_path is shared with other fixtures, so look for
    # OUR files rather than an empty directory.)
    assert [f for f in os.listdir(tmp_path) if f.endswith('.json')] == []


def test_a_small_table_losing_half_is_not_flagged(tmp_path):
    """Deleting 1 of 2 test records is half the table and means nothing."""
    import sqlite3
    conn = sqlite3.connect(':memory:')
    _make(conn, 'parts', SHRINK_FLOOR)
    before = table_counts(conn)
    conn.execute('DELETE FROM parts WHERE id = "0"')
    assert spill(conn, before, directory=str(tmp_path)) == []


def test_the_guard_never_breaks_the_write(tmp_path):
    """A guard that can fail a legitimate write would be switched off."""
    import sqlite3
    conn = sqlite3.connect(':memory:')
    _make(conn, 'parts', 40)
    before = table_counts(conn)
    conn.execute('DELETE FROM parts WHERE CAST(id AS INTEGER) >= 3')
    # An unwritable target must not raise out of the transaction.
    assert spill(conn, before, directory='/proc/nonexistent/nope') == []
