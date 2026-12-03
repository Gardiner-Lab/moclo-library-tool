"""
Tests for the cassette -> backbone (Level 1 -> Level 2) Golden Gate engine.

These check the biology of the join: the 4 bp fusion scars are kept exactly once
and the Type IIS recognition sites are removed from the product.
"""
import os
import tempfile

import pytest

from app.models.database import get_database
import app.models.database
from app.models.user import User
from app.models.part import Part
from app.models.backbone import Backbone
from app.services.assembly import create_cassette
from app.services.plasmid_assembly import (
    assemble_plasmid, simulate_assembly, AssemblyError, backbone_slots,
)
from app.services.restriction_sites import (
    build_moclo_acceptor, compute_slot_overhangs, reverse_complement,
)

SITES = ("GGTCTC", "GAGACC", "GAAGAC", "GTCTTC", "CGTCTC", "GAGACG")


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
    return User.create(username="pa", password="password123")


def _l1_cassette(user, oh5, oh3, tag="c"):
    a = Part.create(name=f"{tag}-pro", part_type="NonCodingPromoter",
                    sequence=oh5 + "TATTAACCGG" * 4 + "AATG",
                    overhang_5prime=oh5, overhang_3prime="AATG",
                    lab_source="pa", contributor=user.username, level="0")
    b = Part.create(name=f"{tag}-term", part_type="NonCodingTerminator",
                    sequence="AATG" + "TTGGCCAATT" * 4 + oh3,
                    overhang_5prime="AATG", overhang_3prime=oh3,
                    lab_source="pa", contributor=user.username, level="0")
    return create_cassette(name=f"{tag}-L1", owner_id=user.id, parts=[a, b])


def _acceptor(user, oh5, oh3, enzyme="BpiI", name="acc"):
    seq = build_moclo_acceptor(oh5, oh3, enzyme=enzyme)
    return Backbone.create(name=name, owner_id=user.id, sequence=seq,
                           description="acceptor", restriction_sites=[],
                           overhang_5prime=oh5, overhang_3prime=oh3,
                           contributor=user.username, lab_source="pa")


def _count_sites(seq):
    seq = seq.upper()
    return {s: seq.count(s) for s in SITES}


def test_slot_detection_reads_overhangs_from_sequence(user):
    bb = _acceptor(user, "GGAG", "CGCT", enzyme="BpiI")
    slots = compute_slot_overhangs(bb.sequence)
    assert len(slots) == 1
    assert slots[0]["overhang_5prime"] == "GGAG"
    assert slots[0]["overhang_3prime"] == "CGCT"
    assert slots[0]["enzyme"] == "BpiI"
    # excision window contains both recognition motifs, not the overhangs
    window = bb.sequence[slots[0]["excise_start"]:slots[0]["excise_end"]]
    assert "GAAGAC" in window and "GTCTTC" in window
    assert bb.sequence[:slots[0]["excise_start"]].endswith("GGAG")
    assert bb.sequence[slots[0]["excise_end"]:].startswith("CGCT")


def test_single_cassette_join_is_faithful(user):
    cas = _l1_cassette(user, "GGAG", "CGCT")
    bb = _acceptor(user, "GGAG", "CGCT", enzyme="BpiI")
    slot = compute_slot_overhangs(bb.sequence)[0]

    pl = assemble_plasmid(bb, [cas], name="p", owner_id=user.id)
    prod = pl.assembled_sequence
    body = cas.assembled_sequence

    # exact Golden Gate product
    assert prod == bb.sequence[:slot["excise_start"]] + body[4:-4] + bb.sequence[slot["excise_end"]:]
    # the whole cassette, with both scars, appears exactly once
    assert prod.count(body) == 1
    # no Type IIS recognition site remains
    assert all(v == 0 for v in _count_sites(prod).values())
    # backbone arms preserved
    assert prod.startswith(bb.sequence[:slot["excise_start"] - 4])
    assert prod.endswith(bb.sequence[slot["excise_end"] + 4:])
    assert pl.metadata["moclo_level"] == 2


def test_reverse_orientation_join_is_faithful(user):
    # cassette whose forward overhangs only match the slot when reverse-complemented
    oh5, oh3 = "GGAG", "CGCT"
    cas = _l1_cassette(user, reverse_complement(oh3), reverse_complement(oh5))
    bb = _acceptor(user, oh5, oh3, enzyme="BpiI")
    slot = compute_slot_overhangs(bb.sequence)[0]

    pl = assemble_plasmid(bb, [cas], name="p", owner_id=user.id)
    prod = pl.assembled_sequence
    rc_body = reverse_complement(cas.assembled_sequence)

    assert pl.metadata["orientations"] == ["reverse"]
    assert prod == bb.sequence[:slot["excise_start"]] + rc_body[4:-4] + bb.sequence[slot["excise_end"]:]
    assert all(v == 0 for v in _count_sites(prod).values())


def test_seven_cassettes_chain_into_one_slot(user):
    J = ["GGAG", "AATG", "AGGT", "TTCG", "ACTA", "GCAA", "TCGC", "CGCT"]
    cassettes = [_l1_cassette(user, J[i], J[i + 1], tag=f"c{i+1}") for i in range(7)]
    bb = _acceptor(user, "GGAG", "CGCT", enzyme="BpiI")
    slot = compute_slot_overhangs(bb.sequence)[0]

    pl = assemble_plasmid(bb, cassettes, name="multi", owner_id=user.id)
    prod = pl.assembled_sequence

    # chained insert = c0 + c1[4:] + ... (each internal scar once)
    chained = cassettes[0].assembled_sequence
    for c in cassettes[1:]:
        chained += c.assembled_sequence[4:]
    assert prod == bb.sequence[:slot["excise_start"]] + chained[4:-4] + bb.sequence[slot["excise_end"]:]
    assert all(v == 0 for v in _count_sites(prod).values())
    for c in cassettes:
        assert c.assembled_sequence[4:-4] in prod


def test_non_chaining_cassettes_are_rejected(user):
    c1 = _l1_cassette(user, "GGAG", "AATG", tag="x1")
    c2 = _l1_cassette(user, "AGGT", "CGCT", tag="x2")   # 5' AGGT != c1 3' AATG
    bb = _acceptor(user, "GGAG", "CGCT", enzyme="BpiI")
    with pytest.raises(AssemblyError):
        assemble_plasmid(bb, [c1, c2], name="bad", owner_id=user.id)


def test_incompatible_cassette_is_rejected(user):
    cas = _l1_cassette(user, "GGAG", "TTAA")            # 3' TTAA != slot CGCT
    bb = _acceptor(user, "GGAG", "CGCT", enzyme="BpiI")
    with pytest.raises(AssemblyError):
        assemble_plasmid(bb, [cas], name="bad", owner_id=user.id)


def test_simulate_matches_assembly_length(user):
    cas = _l1_cassette(user, "GGAG", "CGCT")
    bb = _acceptor(user, "GGAG", "CGCT", enzyme="BpiI")
    sim = simulate_assembly(bb, [cas])
    pl = assemble_plasmid(bb, [cas], name="p", owner_id=user.id)
    assert sim["success"]
    assert sim["expected_length"] == len(pl.assembled_sequence)


def test_bsai_level1_acceptor_gives_level_1(user):
    cas = _l1_cassette(user, "GGAG", "CGCT")            # body has no BsaI sites
    bb = _acceptor(user, "GGAG", "CGCT", enzyme="BsaI")
    pl = assemble_plasmid(bb, [cas], name="p", owner_id=user.id)
    assert pl.metadata["moclo_level"] == 1
    assert all(v == 0 for v in _count_sites(pl.assembled_sequence).values())


# --- Reaction-calculator sizes -------------------------------------------------
# A part's `size` is the size of the PLASMID it is supplied in, which is what the
# reaction calculator needs (you pipette the whole plasmid; 1 mol plasmid = 1 mol
# insert). The Level 1 guide unit the CRISPR tool builds stores only the released
# insert as its `sequence`, so with `size` unset the calculator fell back to an
# "insert + 2500 bp" guess and reported a Level 1 size that did not match the
# Level 1 construct.

def _guide_l1_plasmid(user, name="gp"):
    from app.services.plasmid_assembly import assemble_level1_guide_plasmid
    bb = _acceptor(user, "GGAG", "CGCT", enzyme="BsaI", name=f"{name}-acc")
    array = "GGAG" + "TATTAACCGGTTAACCGGAT" * 6 + "CGCT"
    return assemble_level1_guide_plasmid(
        backbone=bb, array_sequence=array, position=1, name=name,
        owner_id=user.id, l2_overhang_5prime="TGCC", l2_overhang_3prime="GCAA",
    )


def test_guide_l1_part_records_the_full_plasmid_size(user):
    pl = _guide_l1_plasmid(user, name="gp-size")
    part = Part.get_by_id(pl.metadata["created_part_id"])

    assert part is not None
    # The stored size is the whole Level 1 plasmid, not the released insert.
    assert part.size == len(pl.assembled_sequence)
    assert part.size > len(part.sequence)


def test_part_plasmid_size_prefers_the_linked_plasmid_over_a_guess(user):
    """A part saved before `size` was stored is repaired from its linked plasmid."""
    from app.services.crispr_design import _part_plasmid_size

    pl = _guide_l1_plasmid(user, name="gp-legacy")
    part = Part.get_by_id(pl.metadata["created_part_id"])

    part.size = None                      # the legacy state: size never stored
    assert _part_plasmid_size(part) == len(pl.assembled_sequence)
    # ...and not the old insert-plus-backbone guess.
    assert _part_plasmid_size(part) != len(part.sequence) + 2500


def test_a_cassette_fills_in_a_part_size_its_snapshot_never_recorded(user):
    """
    The reaction calculator in the browser reads the cassette's frozen parts
    snapshot. Cassettes assembled before the size was recorded hold none, so
    the calculator guessed a size that did not match the Level 1 construct.
    """
    from app.models.cassette import Cassette

    pl = _guide_l1_plasmid(user, name="gp-snapshot")
    part = Part.get_by_id(pl.metadata["created_part_id"])
    other = _guide_l1_plasmid(user, name="gp-snapshot-2")
    part2 = Part.get_by_id(other.metadata["created_part_id"])
    cassette = Cassette.create(
        name="legacy cassette", owner_id=user.id, part_ids=[part.id, part2.id],
        assembled_sequence=part.sequence, level="2",
        # The legacy snapshot: a part_id, and no size.
        parts_metadata=[{"part_id": part.id, "part_name": part.name, "size": None},
                        {"part_id": part2.id, "part_name": part2.name, "size": None}],
    )

    served = Cassette.get_by_id(cassette.id).to_dict()["parts_metadata"][0]

    assert served["size"] == len(pl.assembled_sequence)
    assert served["size"] != len(part.sequence) + 2500
    # What the snapshot did record is untouched.
    assert served["part_name"] == part.name


def test_a_cassette_keeps_a_size_its_snapshot_did_record(user):
    """A snapshot that has a size is served exactly as it was taken."""
    from app.models.cassette import Cassette

    pl = _guide_l1_plasmid(user, name="gp-kept")
    part = Part.get_by_id(pl.metadata["created_part_id"])
    other = _guide_l1_plasmid(user, name="gp-kept-2")
    part2 = Part.get_by_id(other.metadata["created_part_id"])
    cassette = Cassette.create(
        name="recorded cassette", owner_id=user.id, part_ids=[part.id, part2.id],
        assembled_sequence=part.sequence, level="2",
        parts_metadata=[{"part_id": part.id, "part_name": part.name, "size": 1234},
                        {"part_id": part2.id, "part_name": part2.name, "size": 1234}],
    )

    served = Cassette.get_by_id(cassette.id).to_dict()["parts_metadata"][0]

    assert served["size"] == 1234


def test_deleting_a_plasmid_keeps_the_size_on_the_parts_cut_from_it(user):
    """
    Parts are in their own database and keep the id of the plasmid they came
    from, so deleting a plasmid leaves them pointing at nothing. The size has
    to be kept on the part, or the reaction calculator falls back to a guess.
    """
    pl = _guide_l1_plasmid(user, name="gp-deleted")
    part = Part.get_by_id(pl.metadata["created_part_id"])
    real_size = len(pl.assembled_sequence)
    # The legacy state: the size was never recorded on the part itself.
    from app.models.parts_database import get_parts_database
    with get_parts_database().get_connection() as conn:
        conn.execute("UPDATE parts SET size = NULL WHERE id = ?", (part.id,))
    assert Part.get_by_id(part.id).size is None

    pl.delete()

    kept = Part.get_by_id(part.id)
    assert kept.size == real_size
    assert kept.plasmid_size() == real_size
    assert kept.plasmid_size() != len(kept.sequence) + 2500


def test_a_plasmid_says_which_parts_were_cut_from_it(user):
    """Before deleting a plasmid, the page asks what depends on it, to warn about."""
    pl = _guide_l1_plasmid(user, name="gp-dependents")
    part = Part.get_by_id(pl.metadata["created_part_id"])

    named = pl.dependent_parts()

    assert [p["id"] for p in named] == [part.id]
    assert named[0]["name"] == part.name


def test_a_plasmid_nothing_was_cut_from_lists_no_dependents(user):
    """Nothing to warn about when no part points at the plasmid."""
    from app.models.parts_database import get_parts_database

    pl = _guide_l1_plasmid(user, name="gp-no-dependents")
    # The part it made no longer names this plasmid, so nothing points at it.
    with get_parts_database().get_connection() as conn:
        conn.execute("UPDATE parts SET plasmid_id = NULL WHERE plasmid_id = ?", (pl.id,))

    assert pl.dependent_parts() == []


# A part's `contributor` is a username everywhere it is written, and the parts API compares it
# against the session username to decide who may edit or delete. Assembly stored the owner's
# id instead, so an assembled part showed a bare UUID as its contributor and its own owner was
# refused by the delete check -- which, unlike the edit check, has no admin bypass.

def test_an_assembled_part_records_its_contributor_by_name_not_id(user):
    pl = _guide_l1_plasmid(user, name="gp-contrib")
    part = Part.get_by_id(pl.metadata["created_part_id"])

    assert part.contributor == user.username
    assert part.contributor != user.id, 'a bare id is shown raw on screen and fails the owner check'


def test_an_owner_id_is_resolved_to_a_name_for_both_places_assembly_stores_one(user):
    """
    assemble_plasmid() is the other caller, but it only cuts a part when the assembled plasmid
    carries two sites of the NEXT enzyme, which a minimal fixture acceptor does not -- so the
    shared resolver is pinned directly, including its fallbacks.
    """
    from app.services.plasmid_assembly import _contributor_name

    assert _contributor_name(user.id) == user.username
    # An id with no user behind it is kept rather than lost, so an assembly never fails here.
    assert _contributor_name("no-such-user") == "no-such-user"
    assert _contributor_name(None) is None


def test_the_owner_of_an_assembled_part_can_delete_it(client, user):
    """
    The end the user actually hit: a 403 saying "you can only delete parts you uploaded" on a
    part they did upload, because the stored contributor was an id and the check wants a name.
    """
    pl = _guide_l1_plasmid(user, name="gp-del")
    part_id = pl.metadata["created_part_id"]

    assert client.post('/api/auth/login',
                       json={'username': user.username, 'password': 'password123'}).status_code == 200
    r = client.delete(f'/api/parts/{part_id}')
    assert r.status_code == 200, r.get_data(as_text=True)[:300]
    assert Part.get_by_id(part_id) is None


# --- The Level 1 part that feeds Level 2 ---------------------------------------
# A finished Level 1 plasmid is registered as a part so it can be used at Level 2.
# That part must be the fragment a BpiI digest RELEASES -- the transcription unit
# between the two inward-facing sites -- and not the whole circular plasmid: the
# plasmid carries its own BpiI recognition sites and its Level 1 backbone, and
# both were then spliced into the Level 2 product.

ARM_5 = 'AGCGTCAGGCACTGTGCCTGACGATCAGTACGGCAT'
ARM_3 = 'ATGCCGTACTGATCGTCAGGCACAGTGCCTGACGCT'


def _l1_acceptor(user, l0_oh5, l0_oh3, l2_oh5, l2_oh3, name="l1acc"):
    """
    A Level 1 acceptor wired like pICH47751: a BsaI slot that takes Level 0 parts,
    wrapped in an inward-facing BpiI pair that releases the finished unit with the
    Level 2 position overhangs for Level 2 assembly.
    """
    core = build_moclo_acceptor(l0_oh5, l0_oh3, enzyme="BsaI", arm_5="", arm_3="")
    seq = (ARM_5 + "GAAGAC" + "AA" + l2_oh5 + core + l2_oh3 + "TT" + "GTCTTC" + ARM_3)
    return Backbone.create(name=name, owner_id=user.id, sequence=seq,
                           description="level 1 acceptor", restriction_sites=[],
                           overhang_5prime=l0_oh5, overhang_3prime=l0_oh3,
                           contributor=user.username, lab_source="pa")


def _l1_plasmid(user, l0_oh5, l0_oh3, l2_oh5, l2_oh3, tag):
    cas = _l1_cassette(user, l0_oh5, l0_oh3, tag=tag)
    bb = _l1_acceptor(user, l0_oh5, l0_oh3, l2_oh5, l2_oh3, name=f"{tag}-l1acc")
    pl = assemble_plasmid(bb, [cas], name=f"{tag}-L1plasmid", owner_id=user.id)
    return pl, cas


def test_the_level_1_part_is_the_released_insert_not_the_whole_plasmid(user):
    pl, cas = _l1_plasmid(user, "GGAG", "CGCT", "TGCC", "GCAA", tag="u1")
    assert pl.metadata["moclo_level"] == 1

    part = Part.get_by_id(pl.metadata["created_part_id"])
    assert part is not None

    # What BpiI releases: the Level 2 overhangs around the assembled unit.
    assert part.sequence == "TGCC" + cas.assembled_sequence + "GCAA"
    assert part.overhang_5prime == "TGCC"
    assert part.overhang_3prime == "GCAA"
    # No recognition site travels into the next level with the insert.
    assert _count_sites(part.sequence)["GAAGAC"] == 0
    assert _count_sites(part.sequence)["GTCTTC"] == 0
    # The backbone stayed behind.
    assert len(part.sequence) < len(pl.assembled_sequence)
    assert ARM_5 not in part.sequence
    # The reaction calculator still needs the size of the plasmid it is supplied in.
    assert part.size == len(pl.assembled_sequence)


def test_level_2_product_keeps_no_bpii_site(user):
    pl1, cas1 = _l1_plasmid(user, "GGAG", "CGCT", "TGCC", "GGTA", tag="p1")
    pl2, cas2 = _l1_plasmid(user, "GGAG", "CGCT", "GGTA", "GCAA", tag="p2")
    u1 = Part.get_by_id(pl1.metadata["created_part_id"])
    u2 = Part.get_by_id(pl2.metadata["created_part_id"])

    l2_cassette = create_cassette(name="l2-units", owner_id=user.id, parts=[u1, u2])
    bb = _acceptor(user, "TGCC", "GCAA", enzyme="BpiI", name="l2acc")
    l2 = assemble_plasmid(bb, [l2_cassette], name="l2", owner_id=user.id)

    assert l2.metadata["moclo_level"] == 2
    assert _count_sites(l2.assembled_sequence)["GAAGAC"] == 0
    assert _count_sites(l2.assembled_sequence)["GTCTTC"] == 0
    # The exact Golden Gate product: the two units chained on their shared GGTA
    # fusion site, with nothing of either Level 1 backbone.
    slot = compute_slot_overhangs(bb.sequence)[0]
    chained = u1.sequence + u2.sequence[4:]
    assert l2.assembled_sequence == (
        bb.sequence[:slot["excise_start"]] + chained[4:-4] + bb.sequence[slot["excise_end"]:]
    )
    # Both units' bodies are there (the fixture gives them the same body, so the
    # shared sequence appears once per unit and no more).
    assert l2.assembled_sequence.count(cas1.assembled_sequence[4:-4]) == 2


# --- The Guide Designer's Level 0 modules --------------------------------------
# The same defect, found by the rule above once it was enforced on the way into
# the library: the Level 0 guide-module part was given the whole circular module
# plasmid (~2 kb of toolkit vector) while declaring TGCA..AAAC — the overhangs
# the guide OLIGOS are ordered with, not the module's array fusion sites. The
# part is the fragment BsaI releases, and its overhangs are that fragment's.

def test_a_level_0_guide_module_is_the_released_insert(user):
    from app.services.crispr_design import build_level0_part_payload
    from app.services.restriction_sites import find_moclo_sites

    payload = build_level0_part_payload(
        guide="GATTACAGATTACAGATTAC", name="g1", position=1,
        promoter="TaU3p", backbone_flavor="improved", lab_source="pa",
    )

    seq = payload["sequence"]
    assert seq.startswith(payload["overhang_5prime"])
    assert seq.endswith(payload["overhang_3prime"])
    # The guide itself travels in the released module.
    assert "GATTACAGATTACAGATTAC" in seq
    # Only the module, not the vector it came in.
    assert len(seq) < 500 < payload["module_length"]
    # Nothing BsaI can cut: the two sites stayed on the module plasmid.
    assert find_moclo_sites(seq, enzyme="BsaI", include_reverse=True) == []
    # You pipette the whole module plasmid, so that is the size recorded.
    assert payload["size"] == payload["module_length"]
    # The oligo-ordering overhangs are NOT the part's fusion sites.
    assert payload["overhang_5prime"] != "TGCA" or payload["overhang_3prime"] != "AAAC"


def test_the_stored_module_and_the_array_piece_are_the_same_bases(user):
    """
    The array builder already chained the released inserts; only the stored part
    kept the whole module. Both read the same digest now, so a module in the
    library is the piece that goes into the array.
    """
    from app.services.crispr_design import (
        assemble_level1_guide_cassette, build_level0_part_payload,
    )

    guide = "GATTACAGATTACAGATTAC"
    payload = build_level0_part_payload(
        guide=guide, name="g1", position=1, promoter="TaU3p",
        backbone_flavor="improved", lab_source="pa",
    )
    l1 = assemble_level1_guide_cassette(
        guides=[guide], promoter="TaU3p", backbone_flavor="improved",
        l1_acceptor="pICH47742",
    )

    assert payload["sequence"] in l1["sequence"]


# --- Each fusion scar exactly once -------------------------------------------
# The CRISPR designer spliced the assembled array into the acceptor WHOLE, while
# the retained backbone already carries both 4 bp fusion scars. Every Level 1
# guide plasmid therefore came out 8 bp long, reading GGAGGGAG and CGCTCGCT at
# its two junctions. That is the size discrepancy reported against the designer:
# the main assembly path had always inserted cassette_seq[4:-4], and this one
# path did not.

def test_guide_l1_plasmid_writes_each_fusion_scar_once(user):
    bb = _acceptor(user, "GGAG", "CGCT", enzyme="BsaI", name="scar-acc")
    slot = compute_slot_overhangs(bb.sequence)[0]
    array = "GGAG" + "TATTAACCGGTTAACCGGAT" * 6 + "CGCT"

    from app.services.plasmid_assembly import assemble_level1_guide_plasmid
    pl = assemble_level1_guide_plasmid(
        backbone=bb, array_sequence=array, position=1, name="scar",
        owner_id=user.id, l2_overhang_5prime="TGCC", l2_overhang_3prime="GCAA",
    )
    prod = pl.assembled_sequence

    # Exactly what Golden Gate gives: retained backbone, array body, each scar once.
    assert prod == (bb.sequence[:slot["excise_start"]] + array[4:-4]
                    + bb.sequence[slot["excise_end"]:])
    assert len(prod) == len(bb.sequence) - slot["insertion_length"] + len(array) - 8
    assert "GGAGGGAG" not in prod, "the 5' scar was written twice"
    assert "CGCTCGCT" not in prod, "the 3' scar was written twice"
    # No recognition sequence survives the assembly.
    assert all(v == 0 for v in _count_sites(prod).values())


def test_an_array_that_does_not_match_the_slot_keeps_its_own_ends(user):
    """
    Trimming 4 bp from each end unconditionally would hide a mismatched insert.
    When the array's ends are not the scars this backbone retains, nothing is
    trimmed, so the product is visibly wrong rather than quietly 8 bp short.
    """
    bb = _acceptor(user, "GGAG", "CGCT", enzyme="BsaI", name="mismatch-acc")
    array = "TTAA" + "TATTAACCGGTTAACCGGAT" * 6 + "AAGG"   # neither end is a scar

    from app.services.plasmid_assembly import assemble_level1_guide_plasmid
    pl = assemble_level1_guide_plasmid(
        backbone=bb, array_sequence=array, position=1, name="mismatch",
        owner_id=user.id, l2_overhang_5prime="TGCC", l2_overhang_3prime="GCAA",
    )
    assert "GGAGTTAA" in pl.assembled_sequence


def test_a_part_serves_its_two_sizes_under_their_own_names(user):
    """
    One bare `size` was read as whichever size the reader expected, and for a
    guide module the two differ by a factor of fourteen. Both are served, each
    named for what it is.
    """
    pl = _guide_l1_plasmid(user, name="gp-named")
    served = Part.get_by_id(pl.metadata["created_part_id"]).to_dict()

    assert served["part_size"] == len(served["sequence"])
    assert served["plasmid_size"] == len(pl.assembled_sequence)
    assert served["plasmid_size"] > served["part_size"]
    # The old names still mean what they always meant.
    assert served["length"] == served["part_size"]
    assert served["size"] == served["plasmid_size"]


def test_an_estimated_plasmid_size_says_it_is_estimated(user):
    """
    With no size and no linked plasmid the size is an approximation. The record
    must say so, or the guess is read as a measurement.
    """
    part = Part.create(
        name="orphan-module", part_type="NonCodingOther",
        sequence="GGAG" + "ATGCATGCAT" * 10 + "CGCT",
        overhang_5prime="GGAG", overhang_3prime="CGCT",
        lab_source="pa", contributor=user.username,
    )
    served = Part.get_by_id(part.id).to_dict()

    assert served["plasmid_size_recorded"] is False
    assert served["plasmid_size"] == served["part_size"] + 2500

    linked = _guide_l1_plasmid(user, name="gp-recorded")
    known = Part.get_by_id(linked.metadata["created_part_id"]).to_dict()
    assert known["plasmid_size_recorded"] is True


# ---------------------------------------------------------------------------
# One splice
#
# The CRISPR designer's Level 1 step used to carry its own copy of the splice.
# It kept the insert's own 4 bp fusion overhangs, so every guide plasmid wrote
# each scar twice and came out 8 bp too long, while the cassette path next to it
# had always been right. Two implementations of one operation, drifting because
# nothing made them agree. These tests make them agree.
# ---------------------------------------------------------------------------

def test_there_is_one_splice(user):
    """
    No second way to join an insert to a backbone. The bug lived in a duplicate;
    a new duplicate should fail here rather than in someone's sequencing run.
    """
    import inspect
    from app.services import plasmid_assembly as pa

    source = inspect.getsource(pa)
    assert source.count('def splice_into_slot') == 1
    # The slicing that drops an insert's own overhangs belongs to that function
    # alone. Anywhere else it is a second splice wearing a different name.
    # Exactly two places drop a 4 bp overhang pair, and both are named,
    # documented primitives: the splice, and the Level 1 released insert.
    # A third occurrence is a duplicate growing back.
    assert source.count('[4:-4]') == 2, 'only the two primitives trim'
    assert '[4:-4]' in inspect.getsource(pa.splice_into_slot)
    assert '[4:-4]' in inspect.getsource(pa.released_level1_insert)
    assert 'splice_into_slot(' in inspect.getsource(pa._insert_cassette_at_slot)
    assert 'splice_into_slot(' in inspect.getsource(pa.assemble_level1_guide_plasmid)


def test_both_paths_splice_the_same_insert_identically(user):
    """
    The same array into the same acceptor, once through the guide path and once
    through the cassette path, is the same molecule. It was 8 bp different.
    """
    from app.services.plasmid_assembly import splice_into_slot, _insert_cassette_at_slot

    bb = _acceptor(user, "GGAG", "CGCT", enzyme="BsaI", name="same-acc")
    slot = compute_slot_overhangs(bb.sequence)[0]
    array = "GGAG" + "TATTAACCGGTTAACCGGAT" * 6 + "CGCT"

    class _AsCassette:
        assembled_sequence = array

    through_guide, _ = splice_into_slot(bb.sequence, array, slot)
    through_cassette = _insert_cassette_at_slot(bb.sequence, _AsCassette(), slot)
    assert through_guide == through_cassette


def test_an_insert_that_does_not_fit_the_slot_keeps_its_own_ends(user):
    """
    Trimming 4 bp off each end regardless would hide a mismatch, which is the
    one thing a cloning tool must not do quietly.
    """
    from app.services.plasmid_assembly import splice_into_slot

    bb = _acceptor(user, "GGAG", "CGCT", enzyme="BsaI", name="wrong-acc")
    slot = compute_slot_overhangs(bb.sequence)[0]
    stranger = "TTTT" + "TATTAACCGGTTAACCGGAT" * 6 + "AAAA"

    assembled, trimmed = splice_into_slot(bb.sequence, stranger, slot)
    assert trimmed == 0
    assert stranger in assembled, 'kept whole, so the mismatch is visible'


def test_a_guide_plasmid_names_a_cassette_that_exists(user):
    """
    It used to record 'guide-array-pos1', an id matching no row, so the guide
    unit could never be picked on the Plasmid Assembly page (which offers
    Cassettes) and the library held plasmids pointing at nothing.
    """
    from app.models.cassette import Cassette
    from app.services.plasmid_assembly import assemble_level1_guide_plasmid

    bb = _acceptor(user, "GGAG", "CGCT", enzyme="BsaI", name="reg-acc")
    array = "GGAG" + "TATTAACCGGTTAACCGGAT" * 6 + "CGCT"
    mods = [
        Part.create(name=f"reg-L0-{i}", part_type="NonCodingOther",
                    sequence="GGAG" + "TATTAACCGG" * 3 + "CGCT",
                    overhang_5prime="GGAG", overhang_3prime="CGCT",
                    lab_source="pa", contributor=user.username, level="0")
        for i in (1, 2)
    ]

    pl = assemble_level1_guide_plasmid(
        backbone=bb, array_sequence=array, position=1, name="reg",
        owner_id=user.id, l2_overhang_5prime="TGCC", l2_overhang_3prime="GCAA",
        level0_part_ids=[m.id for m in mods],
    )

    assert len(pl.cassette_ids) == 1
    registered = Cassette.get_by_id(pl.cassette_ids[0])
    assert registered is not None, 'the cassette it names is in the library'
    assert registered.assembled_sequence.upper() == array
    for m in mods:
        assert m.id in registered.part_ids, 'and it remembers what it was built from'


def test_a_single_guide_design_says_why_it_has_no_cassette_row(user):
    """
    Cassette.create requires two parts and a one-module array has one, so the
    nominal id survives for this case. It should not be silent about that.
    """
    from app.services.plasmid_assembly import assemble_level1_guide_plasmid

    bb = _acceptor(user, "GGAG", "CGCT", enzyme="BsaI", name="solo-acc")
    array = "GGAG" + "TATTAACCGGTTAACCGGAT" * 6 + "CGCT"
    solo = Part.create(name="solo-L0", part_type="NonCodingOther",
                       sequence="GGAG" + "TATTAACCGG" * 3 + "CGCT",
                       overhang_5prime="GGAG", overhang_3prime="CGCT",
                       lab_source="pa", contributor=user.username, level="0")

    pl = assemble_level1_guide_plasmid(
        backbone=bb, array_sequence=array, position=1, name="solo",
        owner_id=user.id, l2_overhang_5prime="TGCC", l2_overhang_3prime="GCAA",
        level0_part_ids=[solo.id],
    )
    assert 'single Level 0 module' in pl.metadata['cassette_record']


def test_a_multigene_plasmid_names_the_cassettes_it_was_built_from(user):
    """
    Chaining three cassettes for a one-slot acceptor built a synthetic insert
    with id 'id1+id2+id3' that was never written down, and recorded THAT.
    """
    from app.models.cassette import Cassette

    a = _l1_cassette(user, "GGAG", "GTCA", tag="m1")
    b = _l1_cassette(user, "GTCA", "TAGC", tag="m2")
    c = _l1_cassette(user, "TAGC", "CGCT", tag="m3")
    bb = _acceptor(user, "GGAG", "CGCT", enzyme="BpiI", name="multi-acc")

    pl = assemble_plasmid(backbone=bb, cassettes=[a, b, c],
                          name="multi", owner_id=user.id)

    assert pl.cassette_ids == [a.id, b.id, c.id]
    for cid in pl.cassette_ids:
        assert Cassette.get_by_id(cid) is not None, f'{cid} resolves'


def test_the_level_1_unit_is_not_named_L1_L1(user):
    """The designer names its plasmid '<base>_L1'; appending again read _L1_L1."""
    from app.services.plasmid_assembly import l1_unit_name

    assert l1_unit_name("CRISPR_4g_L1") == "CRISPR_4g_L1_unit"
    assert l1_unit_name("CRISPR_4g") == "CRISPR_4g_L1_unit"
    assert "_L1_L1" not in l1_unit_name("CRISPR_4g_L1")


def test_a_guide_unit_is_not_filed_as_coding(user):
    """
    A tRNA-sgRNA array transcribes guide RNA and has no reading frame. Calling
    it Coding disagreed with its own Level 0 modules and is the mislabel that
    sends a digest after the wrong enzyme.
    """
    pl = _guide_l1_plasmid(user, name="gp-type")
    part = Part.get_by_id(pl.metadata["created_part_id"])

    assert part.part_type == "NonCodingOther"
    assert part.level == "1"
    assert part.name.endswith("_L1_unit")
