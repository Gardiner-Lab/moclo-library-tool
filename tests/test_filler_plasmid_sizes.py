"""
A dummy is 23 bp of fusion sequence in a 4,368 bp plasmid. You pipette the
plasmid.

The reaction calculator was dosing MoClo fillers on their insert length:
dummies at 23 bp and the position-7 end-linker at 34 bp, which is ~190x too
little DNA for a dummy. The number had been correct one layer up — the Guide
Designer's own route asked `Part.plasmid_size()` — but the strategy frozen into
an assembled plasmid took `r.get('size') or r.get('sequence_length')`, and the
`size` column of every seeded filler was empty, so the insert length was served
to the calculator as though it were a plasmid.

These tests hold the three places that has to stay true: what the library
records for a filler, what an assembly freezes into its strategy, and what an
already-assembled plasmid serves to a reader.
"""
import json
import os
import tempfile

import pytest

import app.models.database
from app.models.backbone import Backbone
from app.models.database import get_database
from app.models.final_plasmid import FinalPlasmid
from app.models.part import Part
from app.models.user import User
from app.services.assembly import create_cassette
from app.services.plasmid_assembly import assemble_plasmid, _fragment_plasmid_size
from app.services.restriction_sites import build_moclo_acceptor


@pytest.fixture
def temp_db():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    os.environ["DATABASE_PATH"] = path
    app.models.database._db_instance = None
    db = get_database(path)
    db.initialize_schema()
    yield db
    if os.path.exists(path):
        os.unlink(path)
    app.models.database._db_instance = None


@pytest.fixture
def user(temp_db):
    return User.create(username="filler", password="password123")


def _dummy_part(user, name="Dummy position 1 (pICH54011)", size=4368):
    """A filler as the library holds one: 23 bp of fusion, a 4,368 bp plasmid."""
    return Part.create(
        name=name, part_type="NonCodingOther",
        sequence="TGCC" + "AGGATCACTTGA" + "CAATGCAGCAA"[-3:] + "GCAA",
        overhang_5prime="TGCC", overhang_3prime="GCAA",
        lab_source="MoClo toolkit", contributor=user.username,
        level="1", unit="Dummy", plasmid_id="pICH54011", size=size)


# --- what the library records -------------------------------------------------

def test_the_seeded_fillers_carry_their_real_plasmid_size():
    """
    The manifest is the only place these sizes live, and they are measured from
    the Addgene full sequences (dummies 4,368 bp; end-linkers 3,317-3,323 bp).
    A filler seeded without one is the bug.
    """
    base = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        'app', 'data', 'moclo_fillers')
    manifest = json.load(open(os.path.join(base, 'manifest.json'), encoding='utf-8'))
    entries = manifest['dummies'] + manifest['endlinkers']
    assert len(entries) == 14

    for entry in entries:
        sequence = open(os.path.join(base, entry['sequence_file']),
                        encoding='utf-8').read().strip()
        assert entry.get('size'), f"{entry['plasmid_id']} has no plasmid size"
        # The whole plasmid, not the fragment: the two differ by a hundredfold,
        # which is exactly how far the reaction was out.
        assert entry['size'] > len(sequence) * 50
        assert entry['size'] > 2000

    assert {e['size'] for e in manifest['dummies']} == {4368}
    assert {e['size'] for e in manifest['endlinkers']} == {3317, 3318, 3323}


def test_a_filler_already_in_the_library_is_repaired(user, tmp_path, monkeypatch):
    """
    Seeding only ever creates, so every library that already ran this tool holds
    sizeless fillers. They are repaired in place, and a size someone typed in by
    hand is not overwritten.
    """
    from app.init_db import _backfill_filler_sizes

    sizeless = _dummy_part(user, size=None)
    by_hand = Part.create(
        name="End-linker 7 (pICH50866)", part_type="NonCodingOther",
        sequence="TGCC" + "AGGATCACTTGACCAATGCAGGGA"[:26] + "GGGA",
        overhang_5prime="TGCC", overhang_3prime="GGGA",
        lab_source="MoClo toolkit", contributor=user.username,
        level="1", unit="EndLinker", plasmid_id="pICH50866", size=3300)

    _backfill_filler_sizes({
        'dummies': [{'plasmid_id': 'pICH54011', 'size': 4368}],
        'endlinkers': [{'plasmid_id': 'pICH50866', 'size': 3323}],
    })

    assert Part.get_by_id(sizeless.id).plasmid_size() == 4368
    assert Part.get_by_id(sizeless.id).plasmid_size_is_recorded() is True
    assert Part.get_by_id(by_hand.id).plasmid_size() == 3300


# --- what an assembly freezes -------------------------------------------------

def _level2(user, parts):
    cassette = create_cassette(name="L2 units", owner_id=user.id, parts=parts)
    acceptor = Backbone.create(
        name="pAGM4723", owner_id=user.id,
        sequence=build_moclo_acceptor("TGCC", "GGGA", enzyme="BpiI"),
        description="acceptor", restriction_sites=[],
        overhang_5prime="TGCC", overhang_3prime="GGGA",
        contributor=user.username, lab_source="lab")
    return assemble_plasmid(acceptor, [cassette], name="L2", owner_id=user.id)


def test_the_strategy_doses_a_dummy_on_its_plasmid_not_its_insert(user):
    dummy = _dummy_part(user)
    closer = Part.create(
        name="End-linker 7 (pICH50866)", part_type="NonCodingOther",
        sequence="GCAA" + "TTGACCAATGCAGTCAAGGATC" + "GGGA",
        overhang_5prime="GCAA", overhang_3prime="GGGA",
        lab_source="MoClo toolkit", contributor=user.username,
        level="1", unit="EndLinker", plasmid_id="pICH50866", size=3323)

    plasmid = _level2(user, [dummy, closer])
    fragments = {f['name']: f for f in plasmid.metadata['moclo_strategy']['fragments']}

    assert fragments[dummy.name]['size'] == 4368
    assert fragments[closer.name]['size'] == 3323
    # The insert lengths are still what they were; they are simply not the
    # number the reaction is worked out from.
    assert len(dummy.sequence) < 40 and len(closer.sequence) < 40
    for fragment in fragments.values():
        if fragment['role'] != 'insert':
            continue  # the test acceptor is a synthetic stub, not a real vector
        assert fragment['size'] > 2000, f"{fragment['name']} is sized as an insert"
        assert fragment['size_recorded'] is True


def test_a_part_with_no_recorded_size_is_estimated_and_says_so(user):
    """An estimate is still worth having — but never passed off as a fact."""
    unknown = _dummy_part(user, name="Dummy, size unknown", size=None)
    closer = Part.create(
        name="closer", part_type="NonCodingOther",
        sequence="GCAA" + "TTGACCAATGCAGTCAAGGATC" + "GGGA",
        overhang_5prime="GCAA", overhang_3prime="GGGA",
        lab_source="lab", contributor=user.username, level="1", size=3323)

    plasmid = _level2(user, [unknown, closer])
    fragments = {f['name']: f for f in plasmid.metadata['moclo_strategy']['fragments']}

    estimated = fragments["Dummy, size unknown"]
    assert estimated['size'] == len(unknown.sequence) + 2500
    assert estimated['size_recorded'] is False
    assert fragments['closer']['size_recorded'] is True


# --- what an already-assembled plasmid serves ---------------------------------

def test_a_strategy_frozen_before_the_fix_is_repaired_on_the_way_out(user):
    """
    The strategy is written into the plasmid record at assembly time, so the
    plasmids people already made carry 23 bp for ever unless the number is
    worked out again when it is read.
    """
    dummy = _dummy_part(user)
    plasmid = FinalPlasmid.create(
        name="made before the fix", owner_id=user.id, backbone_id="bb",
        cassette_ids=["c1"], assembled_sequence="ACGT" * 1000,
        metadata={'moclo_strategy': {'enzyme': 'BpiI', 'fragments': [
            {'name': 'pAGM4723', 'size': 4556, 'role': 'vector'},
            # Exactly what the old code froze: no part id, no flag, an insert
            # length in the place a plasmid size belongs.
            {'name': dummy.name, 'size': 23, 'role': 'insert'},
            {'name': 'End-linker 7 (pICH50866)', 'size': 34, 'role': 'insert'},
        ]}})

    served = plasmid.to_dict()['metadata']['moclo_strategy']['fragments']
    by_name = {f['name']: f for f in served}

    assert by_name[dummy.name]['size'] == 4368
    assert by_name[dummy.name]['size_recorded'] is True
    # The end-linker is no longer in this library, so its stored 34 bp can only
    # be an insert: estimated, and marked as an estimate rather than pipetted.
    assert by_name['End-linker 7 (pICH50866)']['size'] == 34 + 2500
    assert by_name['End-linker 7 (pICH50866)']['size_recorded'] is False
    assert by_name['pAGM4723']['size'] == 4556

    # The record itself is untouched: this is a read, not a migration.
    assert FinalPlasmid.get_by_id(plasmid.id).metadata[
        'moclo_strategy']['fragments'][1]['size'] == 23


def test_nothing_falls_back_to_an_insert_length_or_to_zero(user):
    """
    The two fallbacks that caused this: `or sequence_length`, which swapped the
    insert for the plasmid, and `or 0`, which dosed a fragment at nothing.
    """
    size, recorded = _fragment_plasmid_size(
        {'part_name': 'gone from the library', 'sequence_length': 23})
    assert size == 23 + 2500 and recorded is False

    assert _fragment_plasmid_size({'part_name': 'nothing known'}) == (None, False)

    # A row that has been through the rule is taken as it stands.
    assert _fragment_plasmid_size(
        {'name': 'x', 'size': 4368, 'size_recorded': True}) == (4368, True)
