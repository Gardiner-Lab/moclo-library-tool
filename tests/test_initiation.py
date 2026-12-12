"""
What the ribosome meets before the start codon you intended.

The case that justifies doing this at assembly rather than per part is
`test_an_atg_made_by_the_fusion_scar_is_found`: that codon exists in neither
part, only in the join, so no check on a part could ever see it.
"""

from app.services.initiation import upstream_atgs, warnings_for


def boundaries(*parts):
    """parts: (name, type, start, end, introns)."""
    return [{'part_name': n, 'part_type': t, 'start_pos': s, 'end_pos': e,
             'intron_annotations': i or []} for n, t, s, e, i in parts]


def test_an_atg_made_by_the_fusion_scar_is_found():
    """
    The promoter ends ...CCA, the CDS begins TGG..., and the scar between them
    reads ATG across the join. Neither part contains it.
    """
    promoter = 'GGAG' + 'CCCCCCCCCCCCCCCCCCCA'       # 24, ends ...CCA
    cds = 'TGGCCCATGAAACCCGGGTAA'                      # starts TGG
    seq = promoter + cds
    cds_start = seq.index('ATGAAACCC')

    found = upstream_atgs(seq, cds_start,
                          boundaries(('pPROM', 'NonCodingPromoter', 0, len(promoter), []),
                                     ('CDS', 'Coding', len(promoter), len(seq), [])))

    made = found['junction_created']
    assert len(made) == 1, f"expected the scar ATG, got {found['upstream_atgs']}"
    # the A is the promoter's last base, the TG the CDS's first two
    assert made[0]['position'] == len(promoter) - 1
    assert made[0]['junction_between'] == ('pPROM', 'CDS')
    assert made[0]['spans_junction'] is True
    assert promoter.count('ATG') == 0 and cds[:3] != 'ATG'


def test_an_atg_inside_a_part_is_found_but_not_called_junction_made():
    promoter = 'GGAG' + 'CCCATGCCCCCCCCCCCCC'
    cds = 'CCCCATGAAACCCGGGTAA'
    seq = promoter + cds
    cds_start = seq.index('ATGAAACCC')
    found = upstream_atgs(seq, cds_start,
                          boundaries(('pPROM', 'NonCodingPromoter', 0, len(promoter), []),
                                     ('CDS', 'Coding', len(promoter), len(seq), [])))
    assert len(found['upstream_atgs']) == 1
    assert found['upstream_atgs'][0]['spans_junction'] is False
    assert found['junction_created'] == []


def test_an_atg_spliced_out_of_the_message_is_not_a_hazard():
    """
    It is in the DNA and not in the message, so no ribosome meets it. A screen
    that reports these cries wolf on a construct that is fine.
    """
    promoter = 'GGAG' + 'CCCCCCCCCCCCCCCCCCCC'   # 24
    intron = 'ATGCCCCCCGGGGGGGGGGG'               # carries an ATG at its start
    cds = 'CCCATGAAACCCGGGTAA'
    seq = promoter + intron + cds
    cds_start = seq.index('ATGAAACCC')

    bounds = boundaries(
        ('pPROM', 'NonCodingPromoter', 0, len(promoter), []),
        ('iINT', 'NonCodingIntron', len(promoter), len(promoter) + len(intron),
         [{'start': 0, 'end': len(intron), 'name': 'IV2'}]),
        ('CDS', 'Coding', len(promoter) + len(intron), len(seq), []))

    found = upstream_atgs(seq, cds_start, bounds)
    assert [e['position'] for e in found['upstream_atgs']] == []
    assert len(found['removed_by_splicing']) == 1
    assert found['removed_by_splicing'][0]['removed_by'] == 'IV2'

    said = ' '.join(warnings_for(found))
    assert 'spliced out of the message' in said
    assert 'not counted above' in said


def test_an_in_frame_upstream_atg_is_called_out_separately():
    """It extends the N terminus; it does not compete for the ribosome."""
    promoter = 'GGAG' + 'CCCCCCCCCCCCCCCCCCCC'
    cds = 'ATGCCCATGAAACCCGGGTAA'
    seq = promoter + cds
    cds_start = seq.index('ATGAAACCC')
    found = upstream_atgs(seq, cds_start,
                          boundaries(('pPROM', 'NonCodingPromoter', 0, len(promoter), []),
                                     ('CDS', 'Coding', len(promoter), len(seq), [])))
    hit = [e for e in found['upstream_atgs'] if e['in_frame_with_cds']]
    assert len(hit) == 1
    assert 'extend' in ' '.join(warnings_for(found))


def test_a_uorf_that_closes_before_the_cds_is_named_as_one():
    promoter = 'GGAG' + 'ATGCCCTAACCCCCCCCCC'
    cds = 'CCCATGAAACCCGGGTAA'
    seq = promoter + cds
    cds_start = seq.index('ATGAAACCC')
    found = upstream_atgs(seq, cds_start,
                          boundaries(('pPROM', 'NonCodingPromoter', 0, len(promoter), []),
                                     ('CDS', 'Coding', len(promoter), len(seq), [])))
    uorf = [e for e in found['upstream_atgs'] if e['opens_uorf']]
    assert len(uorf) == 1
    assert uorf[0]['stop_position'] < cds_start


def test_the_screen_says_which_leader_it_read():
    """
    There is no TSS in the library, so the leader is an assumption. Saying
    which one was used matters more than the assumption itself.
    """
    promoter = 'GGAG' + 'CCCCCCCCCCCCCCCCCCCC'
    cds = 'CCCATGAAACCCGGGTAA'
    seq = promoter + cds
    found = upstream_atgs(seq, seq.index('ATGAAACCC'),
                          boundaries(('pPROM', 'NonCodingPromoter', 0, len(promoter), []),
                                     ('CDS', 'Coding', len(promoter), len(seq), [])))
    assert found['leader_from'] == 'start of pPROM'
    assert 'no transcription start site' in found['note']


def test_nothing_to_screen_is_not_an_error():
    assert upstream_atgs('', 10, [])['checked'] is False
    assert upstream_atgs('ACGT' * 10, 0, [])['checked'] is False
    assert warnings_for({'checked': False}) == []


def test_a_clean_leader_says_nothing():
    """Silence when there is nothing to report; a screen that always warns is ignored."""
    promoter = 'GGAG' + 'CCCCCCCCCCCCCCCCCCCC'
    cds = 'CCCATGAAACCCGGGTAA'
    seq = promoter + cds
    found = upstream_atgs(seq, seq.index('ATGAAACCC'),
                          boundaries(('pPROM', 'NonCodingPromoter', 0, len(promoter), []),
                                     ('CDS', 'Coding', len(promoter), len(seq), [])))
    assert found['upstream_atgs'] == []
    assert warnings_for(found) == []


# ---------------------------------------------------------------------------
# Splice sites nobody meant to put there.
#
# The pair that matters removes a multiple of three: the protein stays in
# frame, runs near the right size and is antibody-positive, while quietly
# missing a piece. A western does not catch it.
# ---------------------------------------------------------------------------

from app.services.cryptic_splice import cryptic_pairs
from app.services.cryptic_splice import warnings_for as splice_warnings


def _unit_with_cryptic_intron(removed_len):
    """
    A stretch that reads as a plant intron: strong GTAAG donor, AT-rich body,
    pyrimidine tract, AG. Exactly `removed_len` bases from donor to acceptor.

    The filler carries no GT and no AG, so it adds no second donor or acceptor
    of its own.
    """
    head, tail = 'GTAAG', 'TTTTTTTCCAG'
    body_len = removed_len - len(head) - len(tail)
    assert body_len > 0, 'intron too short to build'
    body = ('ATTTATTTAA' * (body_len // 10 + 1))[:body_len]
    intron = head + body + tail
    assert len(intron) == removed_len
    return intron


def test_an_in_frame_cryptic_pair_is_reported_first_and_named_as_the_dangerous_one():
    intron = _unit_with_cryptic_intron(99)
    seq = 'ATGAAACCCGGG' + intron + 'CCCGGGTAA'
    found = cryptic_pairs(seq, 0, len(seq), [])

    assert found['checked'] is True
    in_frame = [p for p in found['pairs'] if p['in_frame']]
    assert in_frame, f"expected an in-frame pair, got {found['pairs'][:3]}"
    assert found['pairs'][0]['in_frame'], 'in-frame pairs are reported first'

    said = ' '.join(splice_warnings(found))
    assert 'multiple of three' in said
    assert 'western would not show it' in said


def test_a_gc_rich_body_is_not_called_a_plant_intron():
    """Plant intron recognition needs an AT-rich body; GC-rich is not spliced."""
    intron = 'GTAAG' + 'GCGCGCGCGC' * 8 + 'TTTTTTTCCAG'
    seq = 'ATGAAACCCGGG' + intron + 'CCCGGGTAA'
    found = cryptic_pairs(seq, 0, len(seq), [])
    assert found['pairs'] == []


def test_a_pair_too_short_to_splice_is_ignored():
    intron = 'GTAAG' + 'ATTTATTTAA' + 'TTTTTTTCCAG'
    seq = 'ATGAAACCCGGG' + intron + 'CCCGGGTAA'
    found = cryptic_pairs(seq, 0, len(seq), [])
    assert all(p['removes'] >= 60 for p in found['pairs'])


def test_a_clean_coding_sequence_reports_nothing():
    seq = 'ATG' + 'AAACCCGGG' * 30 + 'TAA'
    found = cryptic_pairs(seq, 0, len(seq), [])
    assert found['pairs'] == []
    assert splice_warnings(found) == []


def test_a_pair_spanning_a_fusion_scar_is_called_out():
    intron = _unit_with_cryptic_intron(99)
    seq = 'ATGAAACCCGGG' + intron + 'CCCGGGTAA'
    middle = 12 + len(intron) // 2
    junctions = [{'at': middle, 'between': ('pCDS-a', 'pCDS-b')}]
    found = cryptic_pairs(seq, 0, len(seq), junctions)
    crossing = [p for p in found['pairs'] if p['spans_junction']]
    assert crossing, 'the scar sits inside the pair'
    assert crossing[0]['junction_between'] == ('pCDS-a', 'pCDS-b')
    assert 'exist only in the assembled unit' in ' '.join(splice_warnings(found))


def test_the_screen_says_it_is_consensus_based():
    """
    Consensus strings are weak at this and the output must not read as a
    calibrated score, or a clean result gets taken for "nothing there".
    """
    intron = _unit_with_cryptic_intron(99)
    seq = 'ATGAAACCCGGG' + intron + 'CCCGGGTAA'
    found = cryptic_pairs(seq, 0, len(seq), [])
    assert found['screen'] == 'consensus'
    assert 'will miss real sites' in found['note']
    assert 'consensus-based' in ' '.join(splice_warnings(found))


# ---------------------------------------------------------------------------
# The calibrated start-context score.
#
# The matrix is vendored from SpliceCraft (MIT; see NOTICE and
# LICENSES/MIT-SpliceCraft.txt). These tests pin the three things the model
# refuses to do, because each refusal is the honest answer and each is the
# kind of thing a later change would quietly remove.
# ---------------------------------------------------------------------------

from app.services.initiation import context_warnings, initiation_context


def _around(atg_context):
    """Put a 16 nt window in a sequence with the ATG at offset 12."""
    assert len(atg_context) == 16
    return 'CCCCCCCCCC' + atg_context + 'CCCCCCCCCC', 10 + 12


def test_a_real_plant_start_consensus_scores_well():
    from app.services.vendor.splicecraft_kozak_model import KOZAK_MODEL_META
    seq, pos = _around(KOZAK_MODEL_META['real_start_consensus'])
    assert seq[pos:pos + 3] == 'ATG', 'the window puts the ATG at offset 12'
    scored = initiation_context(seq, pos)
    assert scored['score'] is not None
    assert 0 <= scored['percentile'] <= 100
    assert scored['tier'] in ('weak', 'adequate', 'strong')


def test_an_atg_too_close_to_the_start_is_not_scored_and_says_why():
    """
    None with a reason, never a 0.0 that would read as neutral. A shorter
    window sums fewer log-odds terms and is not comparable to the calibration.
    """
    scored = initiation_context('CCATGAAACCCGGG', 2)
    assert scored['score'] is None
    assert scored['percentile'] is None
    assert scored['tier'] is None
    assert 'not comparable to the calibration' in scored['reason']
    assert context_warnings(scored) == []


def test_the_model_refuses_to_predict_yield_and_says_so():
    from app.services.vendor.splicecraft_kozak_model import KOZAK_MODEL_META
    seq, pos = _around(KOZAK_MODEL_META['real_start_consensus'])
    scored = initiation_context(seq, pos)
    assert 'does not predict' not in str(scored.get('score'))
    assert 'ranks contexts' in scored['refuses']
    assert scored['window'] == '-12..+4', 'the window stops at +4 deliberately'


def test_an_ambiguous_base_in_the_window_is_refused_not_guessed():
    seq, pos = _around('AAAAAANCAACAATGG')
    scored = initiation_context(seq, pos)
    assert scored['score'] is None
    assert "'N'" in scored['reason']


def test_a_weak_context_is_reported_and_a_strong_one_is_not():
    """A screen that comments on every construct gets ignored."""
    from app.services.vendor.splicecraft_kozak_model import KOZAK_MODEL_META
    strong_seq, strong_pos = _around(KOZAK_MODEL_META['real_start_consensus'])
    strong = initiation_context(strong_seq, strong_pos)

    weak_seq, weak_pos = _around('TTTTTTTTTTTTATGT')
    weak = initiation_context(weak_seq, weak_pos)

    assert weak['score'] < strong['score'], 'a poly-T leader scores below the consensus'
    if weak['tier'] == 'weak':
        said = ' '.join(context_warnings(weak))
        assert 'changing the leader' in said
        assert 'does not predict protein yield' in said
    if strong['tier'] == 'strong':
        assert context_warnings(strong) == []


def test_the_vendored_matrix_is_intact():
    """
    Vendored data, not ours to drift. If this fails, someone hand-edited a
    file whose header says not to; regenerate it with SpliceCraft's own
    calibrate_kozak.py instead.
    """
    from app.services.vendor.splicecraft_kozak_model import (
        INITIATION_PWM, KOZAK_MODEL_META, REAL_START_QUANTILES,
    )
    assert len(INITIATION_PWM) == KOZAK_MODEL_META['up'] + KOZAK_MODEL_META['down']
    assert len(REAL_START_QUANTILES) == 21, '0th to 100th percentile in fives'
    assert REAL_START_QUANTILES == sorted(REAL_START_QUANTILES)
    assert all(set(col) == {'A', 'C', 'G', 'T'} for col in INITIATION_PWM)
    assert KOZAK_MODEL_META['n_genes_test'] == 623


# ---------------------------------------------------------------------------
# Noise control. Both of these were found by running the screens over the real
# library after 1.26.0 shipped, and both made the feature useless rather than
# wrong: a screen that fires on every ordinary construct gets ignored.
# ---------------------------------------------------------------------------

def test_the_leader_is_capped_so_a_promoter_part_is_not_read_as_a_5utr():
    """
    The demo 35S part is 520 bp; a plant 5'UTR is nearer 50-150. Reading the
    whole part reported 6 to 13 "upstream ATGs" on every working construct,
    all of them in promoter DNA that is never transcribed.
    """
    from app.services.initiation import MAX_LEADER

    promoter = 'GGAG' + ('CCCATGCCC' * 70)          # 634 bp, ATG every 9 bases
    cds = 'CCCATGAAACCCGGGTAA'
    seq = promoter + cds
    cds_start = seq.index('ATGAAACCC')
    bounds = boundaries(('p35S', 'NonCodingPromoter', 0, len(promoter), []),
                        ('CDS', 'Coding', len(promoter), len(seq), []))

    found = upstream_atgs(seq, cds_start, bounds)
    positions = [e['position'] for e in found['upstream_atgs']]
    assert positions, 'it still finds the ones inside the window'
    assert min(positions) >= cds_start - MAX_LEADER, 'nothing from beyond the cap'
    # The comparison that matters: how many it WOULD have reported reading the
    # whole promoter part, which is what 1.26.0 did.
    uncapped = seq.count('ATG', 0, cds_start)
    assert len(positions) < uncapped / 2, (
        f'{len(positions)} of {uncapped} - the cap has to cut most of them')
    assert 'capped at' in found['note'], 'and it says the window was capped'


def test_a_short_promoter_is_read_whole_and_says_so():
    """The cap is a ceiling, not a fixed window."""
    promoter = 'GGAG' + 'CCCATGCCCCCCCCCCCCC'
    cds = 'CCCATGAAACCCGGGTAA'
    seq = promoter + cds
    found = upstream_atgs(seq, seq.index('ATGAAACCC'),
                          boundaries(('pSHORT', 'NonCodingPromoter', 0, len(promoter), []),
                                     ('CDS', 'Coding', len(promoter), len(seq), [])))
    assert found['leader_from'] == 'start of pSHORT'
    assert 'capped' not in found['note']


def test_one_acceptor_per_donor_not_every_acceptor_in_range():
    """
    Pairing each donor with each acceptor turned 20 donors into 120 "pairs" on
    a real Level 2 cassette. A donor has one intron, not six.
    """
    intron = _unit_with_cryptic_intron(99)
    # three acceptors downstream of the same donor, all in range
    seq = ('ATGAAACCCGGG' + intron + 'ATTTATTTAT' * 3 + 'TTTTTTTCCAG'
           + 'ATTTATTTAT' * 3 + 'TTTTTTTCCAG' + 'CCCGGGTAA')
    found = cryptic_pairs(seq, 0, len(seq), [])

    donors = [p['donor'] for p in found['pairs']]
    assert len(donors) == len(set(donors)), 'a donor appears at most once'
    multi = [p for p in found['pairs'] if p.get('other_acceptors_in_range', 0) > 0]
    assert multi, 'and it still says how many others that donor could reach'


def test_a_long_list_is_cut_and_says_how_many_it_found():
    """A silent cut is not the honest shape; "showing N of M" is."""
    from app.services.cryptic_splice import MAX_REPORTED

    chunk = _unit_with_cryptic_intron(99)
    seq = 'ATGAAACCCGGG' + (chunk + 'ATTTATTTAA') * (MAX_REPORTED + 6) + 'CCCGGGTAA'
    found = cryptic_pairs(seq, 0, len(seq), [])
    if found['pairs_found'] > MAX_REPORTED:
        assert len(found['pairs']) == MAX_REPORTED
        assert found['truncated'] is True
        assert 'strongest of' in ' '.join(splice_warnings(found))


def test_the_promoter_is_found_even_though_it_ends_past_the_start_codon():
    """
    Adjacent MoClo parts share their 4 bp scar, so a promoter handing over an
    AATG overhang ends FOUR BASES PAST the ATG: the demo 35S runs 0-520 with
    the start codon at 517. Asking which part ends before the CDS found no
    promoter and told the reader there was none, with one on the same page.
    """
    promoter = 'GGAG' + 'CCCCCCCCCCCCCCCCCCC' + 'AATG'   # ends ON the ATG
    cds = 'AAACCCGGGTAA'
    seq = promoter + cds
    cds_start = len(promoter) - 3                        # the ATG of the shared AATG
    assert seq[cds_start:cds_start + 3] == 'ATG'

    found = upstream_atgs(seq, cds_start,
                          boundaries(('DEMO p35S', 'NonCodingPromoter', 0, len(promoter), []),
                                     ('CDS', 'Coding', len(promoter), len(seq), [])))
    assert 'DEMO p35S' in found['leader_from']
    assert 'no non-coding part' not in (found['note'] or '')
