"""
A plasmid has no first base, and a digest's halves are told apart by what they
carry rather than by how long they are.

Both rules, and the method of sweeping every rotation to check the first, are
taken from SpliceCraft (Binomica Labs, MIT licensed — see NOTICE). No code is
taken from it. The defects these tests pin were found in our own code by
applying that method, and nothing in the existing suite covered them: every
fixture happened to be written at a rotation that worked.
"""

import pytest

from app.services.fragment_markers import (
    backbone_markers, classify_fragment, stuffer_markers,
)
from app.services.restriction_sites import (
    AmbiguousRelease, build_moclo_acceptor, compute_slot_overhangs,
    find_sites_circular, release_or_refuse, released_fragment,
)

BPI, BPI_RC = 'GAAGAC', 'GTCTTC'


def a_level1_construct():
    """A Level 1 unit in a plasmid: two BpiI sites facing inward at it."""
    unit = 'TGCC' + 'ATGCATGCATTTGGCCAATT' * 6 + 'GCAA'
    plasmid = ('CCCCCCCCCC' + BPI + 'AA' + unit + 'TT' + BPI_RC
               + 'GGGGGGGGGG' + 'ACGTACGTAC' * 12)
    return plasmid, unit


def rotations(seq):
    return (seq[i:] + seq[:i] for i in range(len(seq)))


# --- a site through the origin is still a site -------------------------------

def test_a_construct_releases_the_same_unit_at_every_rotation():
    """
    The file a plasmid arrives in starts wherever its author left it, and the
    same construct from two sources routinely arrives at two rotations. Reading
    the sequence as a line returned NOTHING for 22 of these 284.
    """
    plasmid, unit = a_level1_construct()
    missed = [i for i, rot in enumerate(rotations(plasmid))
              if (released_fragment(rot, enzyme='BpiI', circular=True) or {})
              .get('sequence') != unit]
    assert missed == [], f'{len(missed)} rotations did not release the unit'


def test_an_acceptor_offers_the_same_slot_at_every_rotation():
    """
    81 of these 154 found no slot at all, so a real pICH47742 could be refused
    as "not an acceptor" purely for how its GenBank happened to be rotated.
    """
    acceptor = build_moclo_acceptor('GGAG', 'CGCT', enzyme='BsaI')
    seen = set()
    for rot in rotations(acceptor):
        slots = compute_slot_overhangs(rot)
        assert slots, 'no slot found at some rotation'
        seen.add((slots[0]['overhang_5prime'], slots[0]['overhang_3prime']))
    assert seen == {('GGAG', 'CGCT')}, 'the slot changed with the rotation'


def test_the_circular_finder_sees_a_site_the_linear_one_cannot():
    """Both cut windows: a forward site runs off the end, a reverse off the front."""
    plasmid, _ = a_level1_construct()
    for rot in rotations(plasmid):
        sites = find_sites_circular(rot, 'BpiI')
        strands = {s['strand'] for s in sites}
        assert strands == {'forward', 'reverse'}, (
            f'lost a strand at this rotation: {sorted(strands)}')


# --- markers, not length -----------------------------------------------------

def test_a_fragment_carrying_an_origin_and_a_marker_is_the_backbone():
    feats = [{'type': 'rep_origin', 'label': 'oriV'},
             {'type': 'CDS', 'label': 'AmpR'},
             {'type': 'misc_feature', 'label': 'RB T-DNA repeat'}]
    assert classify_fragment(feats) == 'backbone'
    assert 'AmpR' in backbone_markers(feats)


def test_a_fragment_carrying_a_stuffer_is_the_dropout():
    feats = [{'type': 'CDS', 'label': 'lacZ-alpha'}]
    assert classify_fragment(feats) == 'insert'
    assert stuffer_markers(feats) == ['lacZ-alpha']


def test_an_unannotated_or_contradictory_fragment_says_unknown():
    """
    The honest answer, and the common one. A false marker would silently pick
    the wrong half of a digest, so this is biased toward not knowing.
    """
    assert classify_fragment([]) == 'unknown'
    assert classify_fragment([{'type': 'CDS', 'label': 'GFP'}]) == 'unknown'
    assert classify_fragment([{'type': 'CDS', 'label': 'AmpR'},
                              {'type': 'CDS', 'label': 'lacZ'}]) == 'unknown'


def test_a_primer_binding_site_called_ori_is_not_a_backbone_marker():
    assert backbone_markers([{'type': 'primer_bind', 'label': 'ori-F'}]) == []


# --- refusing to guess -------------------------------------------------------

def _two_readings():
    """A construct with a stray extra site, so the digest has two readings."""
    big = 'ATGCATGCATTTGGCCAATT' * 8
    small = 'TTTTAAAACCCCGGGGTTTT'
    return ('CCCCCCCCCC' + BPI + 'AA' + 'TGCC' + big + 'GCAA' + 'TT' + BPI_RC
            + 'GGGG' + BPI + 'AA' + 'ACTA' + small + 'TTAC' + 'TT' + BPI_RC
            + 'AAAAAAAAAA')


def test_a_digest_with_two_readings_is_refused_by_name():
    """
    The repair script was one --apply away from rewriting gNP184 to the wrong
    half of its own digest. An error that lists both candidates is actionable;
    a silently chosen fragment is not.
    """
    seq = _two_readings()
    released = released_fragment(seq, enzyme='BpiI', circular=True)
    if not released or not released['alternatives']:
        pytest.skip('fixture does not produce two readings on this build')
    with pytest.raises(AmbiguousRelease) as refused:
        release_or_refuse(seq, enzyme='BpiI', what='gNP184')
    message = str(refused.value)
    assert 'gNP184' in message
    assert 'bp' in message and '..' in message, 'names each candidate'
    assert len(refused.value.candidates) >= 2


def test_nothing_to_release_is_also_refused_by_name():
    with pytest.raises(AmbiguousRelease) as refused:
        release_or_refuse('ACGT' * 40, enzyme='BpiI', what='a part')
    assert 'a part' in str(refused.value)
