"""
What the ribosome meets before the start codon you intended.

A Level 1 transcription unit is a promoter, a coding sequence and a terminator
ligated together, and the ribosome scans the message from its 5' end. An ATG it
reaches BEFORE the real start can capture it: if that upstream ATG opens a
short reading frame, the ribosome translates a few residues, stops, and may
never reinitiate at the gene you cloned. The construct is correct in every
record and makes little protein.

Nothing in this tool looked for them. `analyze_coding_sequence` finds the start
codon and translates from it; what sits upstream was never read.

**Why this belongs to assembly rather than to a part.** Every hazard here can
be CREATED BY THE JOIN. A 4 bp fusion scar sits between two parts, and an ATG
straddling it exists in neither part alone — so no per-part check can ever see
it, and it appears for the first time in the assembled sequence. That is the
same shape as every defect found in this tool this week: the thing that only
exists at the junction.

**What this does not claim.** It ranks nothing and predicts no protein yield.
It reports what is there, says whether splicing removes it, and says whether
the join made it. Scoring how strongly an ATG competes for a scanning ribosome
needs a calibrated model; SpliceCraft ships one for plants and it is MIT, but
that is a separate piece of work and this does not pretend to do it.

A real limitation, stated because it changes how the output should be read:
the library has no 5'UTR or TSS part type, so the true transcript start is not
known. The leader is taken to run from the end of the last non-coding part
before the CDS to the start codon, and every result says so in `leader_from`.
"""

import re
from typing import Any, Dict, List, Optional

_ATG = re.compile('ATG')

# How far upstream of the start codon to look, with no transcription start site
# to go on. Plant 5'UTRs are mostly 50-150 bp; this is deliberately generous
# and still far short of a promoter part, which is the whole point.
MAX_LEADER = 200
_STOPS = ('TAA', 'TAG', 'TGA')


def _absolute_introns(boundaries: List[Dict[str, Any]]) -> List[Dict[str, int]]:
    """
    Intron windows in assembled coordinates.

    Part-relative annotations measure from the part's BODY, which excludes the
    leading 4 bp overhang; the first part keeps that overhang in the assembled
    sequence and every later part has it stripped. Same conversion
    `analyze_coding_sequence` uses, and it has to stay the same: a four-base
    disagreement here would silently move every intron.
    """
    out: List[Dict[str, int]] = []
    for index, part in enumerate(boundaries or []):
        body_offset = 4 if index == 0 else 0
        for annot in part.get('intron_annotations') or []:
            try:
                start = part['start_pos'] + body_offset + int(annot['start'])
                end = part['start_pos'] + body_offset + int(annot['end'])
            except (TypeError, ValueError, KeyError):
                continue
            if end > start:
                out.append({'start': start, 'end': end,
                            'name': annot.get('name') or 'intron'})
    return out


def _junctions(boundaries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Where one part ends and the next begins — every one of them a fusion scar."""
    out = []
    for a, b in zip(boundaries or [], (boundaries or [])[1:]):
        out.append({'at': a['end_pos'],
                    'between': (a.get('part_name'), b.get('part_name'))})
    return out


def junctions_of(boundaries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The fusion scars, for other screens that need to know where the joins are."""
    return _junctions(boundaries)


def _leader_start(boundaries: List[Dict[str, Any]], cds_start: int) -> Dict[str, Any]:
    """
    Where to start reading, and the honest name for it.

    Without a TSS the transcript start is unknown. The last non-coding part
    before the coding one is the nearest thing the library holds, and saying
    which assumption was used matters more than the assumption itself.
    """
    best = None
    for part in boundaries or []:
        ptype = str(part.get('part_type') or '')
        if ptype == 'Coding':
            continue
        # Which part the CDS starts in, not which part ends before it. Adjacent
        # MoClo parts SHARE their 4 bp scar, so a promoter whose 3' overhang is
        # AATG ends four bases PAST the ATG it hands over: the demo 35S runs
        # 0-520 while the start codon sits at 517. Testing `end_pos <=
        # cds_start` therefore found no promoter at all and the screen told the
        # reader there was no non-coding part before the CDS, with one plainly
        # on the same page.
        if part.get('start_pos', 0) < cds_start:
            best = part

    # Cap it. A promoter PART is not a leader: the demo 35S part is 520 bp and
    # a plant 5'UTR is nearer 50-150, so reading the whole part reported 6 to
    # 13 "upstream ATGs" on every ordinary working construct. Those sit in
    # promoter DNA upstream of the transcription start and are never in the
    # message, so every one of them is noise — and a screen that fires on
    # everything gets ignored, which is the one way this feature fails.
    floor = max(0, cds_start - MAX_LEADER)
    if best is not None and best['start_pos'] >= floor:
        return {'from': best['start_pos'],
                'leader_from': f"start of {best.get('part_name') or 'the part before the CDS'}",
                'note': 'no transcription start site is recorded; the leader is '
                        'taken from the last non-coding part before the CDS'}
    if best is not None:
        return {'from': floor,
                'leader_from': f"the {MAX_LEADER} bp before the start codon",
                'note': f"no transcription start site is recorded and "
                        f"{best.get('part_name') or 'the part before the CDS'} is "
                        f"{cds_start - best['start_pos']} bp long, so the leader was "
                        f"capped at {MAX_LEADER} bp rather than reading promoter "
                        f"sequence that is never transcribed"}
    return {'from': floor,
            'leader_from': f"the {MAX_LEADER} bp before the start codon",
            'note': 'no transcription start site and no non-coding part before '
                    'the CDS, so a fixed window upstream of the start codon was read'}


def upstream_atgs(
    sequence: str,
    cds_start: int,
    boundaries: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Every ATG the ribosome meets before `cds_start`, with what matters about it.

    Each entry carries:
      - ``position`` in the assembled sequence
      - ``in_frame_with_cds`` — an in-frame upstream ATG extends the protein's
        N terminus rather than competing with it, which is a different problem
      - ``opens_uorf`` and ``stop_position`` — whether it runs into a stop
        before the CDS. One that does is a classic uORF; one that does not
        reads through into the CDS out of frame
      - ``spans_junction`` and ``junction_between`` — the scar made this codon,
        so neither part carries it alone
      - ``removed_by_splicing`` and ``removed_by`` — it is in the DNA and NOT in
        the message. Reporting these as hazards is noise; the ribosome never
        meets them

    The split matters: a uATG screen that does not subtract spliced introns
    cries wolf on a construct that is fine.
    """
    seq = (sequence or '').upper()
    result: Dict[str, Any] = {
        'checked': False, 'upstream_atgs': [], 'removed_by_splicing': [],
        'junction_created': [], 'leader_from': None, 'note': None,
    }
    if not seq or not cds_start or cds_start <= 0 or cds_start > len(seq):
        return result

    leader = _leader_start(boundaries or [], cds_start)
    result['leader_from'] = leader['leader_from']
    result['note'] = leader['note']
    result['checked'] = True

    introns = _absolute_introns(boundaries or [])
    junctions = _junctions(boundaries or [])

    for match in _ATG.finditer(seq, leader['from'], cds_start):
        pos = match.start()
        if pos + 3 > cds_start:
            break

        spliced_out = next(
            (i for i in introns if i['start'] <= pos and pos + 3 <= i['end']), None)
        crossing = next(
            (j for j in junctions if pos < j['at'] <= pos + 2), None)

        stop_at = None
        for probe in range(pos, len(seq) - 2, 3):
            if seq[probe:probe + 3] in _STOPS:
                stop_at = probe
                break

        entry = {
            'position': pos,
            'distance_to_cds': cds_start - pos,
            'in_frame_with_cds': (cds_start - pos) % 3 == 0,
            'opens_uorf': stop_at is not None and stop_at < cds_start,
            'stop_position': stop_at,
            'spans_junction': crossing is not None,
            'junction_between': crossing['between'] if crossing else None,
            'removed_by_splicing': spliced_out is not None,
            'removed_by': spliced_out['name'] if spliced_out else None,
        }
        if entry['removed_by_splicing']:
            result['removed_by_splicing'].append(entry)
        else:
            result['upstream_atgs'].append(entry)
            if entry['spans_junction']:
                result['junction_created'].append(entry)
    return result


def warnings_for(found: Dict[str, Any]) -> List[str]:
    """
    The findings as sentences, for the `warnings` list the cassette and plasmid
    views already render.

    Ordered by what a person can act on: a codon the assembly itself created
    first, because that one is invisible in every part record and is usually
    fixed by changing an overhang choice.
    """
    out: List[str] = []
    if not found.get('checked'):
        return out

    made_here = found.get('junction_created') or []
    if made_here:
        where = '; '.join(
            f"position {e['position']} between {e['junction_between'][0]} and "
            f"{e['junction_between'][1]}" for e in made_here[:3])
        out.append(
            f"{len(made_here)} upstream ATG(s) are created by the fusion scars "
            f"themselves and appear in no individual part ({where}). A scanning "
            f"ribosome meets them before the start codon.")

    uorfs = [e for e in found.get('upstream_atgs', [])
             if e['opens_uorf'] and not e['spans_junction']]
    if uorfs:
        out.append(
            f"{len(uorfs)} upstream ATG(s) open a short reading frame that ends "
            f"before the coding sequence. These can capture a scanning ribosome "
            f"and reduce expression without changing the record.")

    readthrough = [e for e in found.get('upstream_atgs', [])
                   if not e['opens_uorf'] and not e['in_frame_with_cds']]
    if readthrough:
        out.append(
            f"{len(readthrough)} upstream ATG(s) run into the coding sequence out "
            f"of frame with no stop before it.")

    in_frame = [e for e in found.get('upstream_atgs', []) if e['in_frame_with_cds']]
    if in_frame:
        out.append(
            f"{len(in_frame)} upstream ATG(s) are IN FRAME with the coding "
            f"sequence, so translation from one would extend the protein's N "
            f"terminus rather than compete with it.")

    removed = found.get('removed_by_splicing') or []
    if removed:
        out.append(
            f"{len(removed)} further upstream ATG(s) are in the DNA but spliced "
            f"out of the message, so no ribosome meets them. They are not "
            f"counted above.")

    if out and found.get('note'):
        out.append(f"Upstream screen: {found['note']}.")
    return out


# ---------------------------------------------------------------------------
# How strong is this start codon's context?
#
# Up to here this module reports what is there. This ranks it, using the
# calibrated plant matrix vendored from SpliceCraft (MIT; see NOTICE) at
# app/services/vendor/splicecraft_kozak_model.py. The matrix is theirs; the
# code below is ours.
#
# Three things the model refuses to do, which this code preserves rather than
# papering over, because each refusal is the honest answer:
#
#   - no initiation RATE and no protein-yield number. It ranks contexts
#     against each other and says nothing about how much protein an ATG makes.
#   - no score for an ATG with fewer than 12 nt upstream. A shorter window
#     sums fewer log-odds terms and is not comparable to the calibration, so
#     the answer is None WITH A REASON, never a 0.0 that would read as neutral.
#   - no window past +4. Extending it scored better (0.791 vs 0.760) by
#     reading coding-versus-UTR base composition, which discriminates starts
#     without saying anything about initiation.
#
# A warning about the matrix itself, repeated from its own file because it
# looks like a bug and is not: it reads GC-rich upstream. It is a LOG-ODDS
# RATIO, not a frequency table. Real plant starts are A-rich upstream, but the
# upstream ATGs they are discriminated from are MORE AT-rich (0.593 vs 0.518),
# so the ratio tilts the other way. Do not "fix" it toward the consensus.
# ---------------------------------------------------------------------------

def initiation_context(sequence: str, atg_position: int) -> Dict[str, Any]:
    """
    Score an ATG's context against real plant start codons.

    Returns ``score`` (log-odds), ``percentile`` (stronger than this share of
    623 held-out real plant starts) and ``tier``. When the window is short,
    every one of those is None and ``reason`` says why.
    """
    from app.services.vendor.splicecraft_kozak_model import (
        INITIATION_PWM, KOZAK_MODEL_META, REAL_START_QUANTILES,
    )

    seq = (sequence or '').upper()
    up = KOZAK_MODEL_META['up']
    down = KOZAK_MODEL_META['down']
    out: Dict[str, Any] = {
        'score': None, 'percentile': None, 'tier': None, 'reason': None,
        'window': KOZAK_MODEL_META['window'],
        'model': 'SpliceCraft plant initiation matrix (MIT), '
                 + KOZAK_MODEL_META['source'],
        'refuses': 'no initiation rate and no protein-yield number: this ranks '
                   'contexts against each other',
    }

    start = atg_position - up
    end = atg_position + down
    if start < 0 or end > len(seq):
        out['reason'] = (
            f'needs {up} nt upstream and {down} downstream of the ATG; this one '
            f'has {atg_position} and {len(seq) - atg_position}. A shorter window '
            f'is not comparable to the calibration, so it is not scored.')
        return out

    window = seq[start:end]
    if len(window) != len(INITIATION_PWM):
        out['reason'] = 'window length does not match the matrix'
        return out

    score = 0.0
    for base, column in zip(window, INITIATION_PWM):
        if base not in column:
            out['reason'] = f'the window contains {base!r}, which is not A, C, G or T'
            return out
        score += column[base]

    out['score'] = round(score, 4)
    beaten = sum(1 for q in REAL_START_QUANTILES if score >= q)
    out['percentile'] = max(0, min(100, (beaten - 1) * 5))

    tiers = KOZAK_MODEL_META['tiers']
    if score >= tiers['strong']['cut']:
        out['tier'] = 'strong'
    elif score >= tiers['adequate']['cut']:
        out['tier'] = 'adequate'
    else:
        out['tier'] = 'weak'
    return out


def context_warnings(scored: Dict[str, Any]) -> List[str]:
    """
    Say something only when it is actionable.

    A weak start context is fixable by changing the leader, which is why the
    model's own metadata calls out a CDS poorer than 95% of real plant starts.
    A strong one needs no comment.
    """
    if not scored or scored.get('score') is None:
        return []
    if scored['tier'] == 'weak':
        return [
            f"The start codon's context is weaker than {100 - scored['percentile']}% "
            f"of real plant start codons (score {scored['score']}). This is "
            f"usually fixable by changing the leader sequence rather than the "
            f"coding sequence. Scored against the "
            f"{scored['window']} window of a plant initiation matrix; it ranks "
            f"contexts and does not predict protein yield."]
    return []
