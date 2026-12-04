"""
Splice sites nobody meant to put there.

A plant cell splices the message before it translates it. If an assembled
transcription unit happens to contain a donor and an acceptor at plausible
spacing, the cell can excise the sequence between them — removing part of your
coding sequence from the mature mRNA while the plasmid, the colony PCR and the
sequencing read all look perfect.

The case that matters most is a pair whose removal is a MULTIPLE OF THREE. The
rest of the protein stays in frame, so the construct expresses, runs at close
to the right size, and is antibody-positive. It is simply missing a piece. A
western blot does not catch that; this does.

**Why this belongs to assembly.** A donor or acceptor can be created by a 4 bp
fusion scar, and a pair can be created by a join bringing two halves into
range of each other. Neither is visible in any part on its own.

What this is, said plainly
--------------------------
A CONSENSUS screen, not a calibrated model, and consensus strings are weak at
this. SpliceCraft makes the point precisely: `GTRAG` does not match `GGTAAC`,
a donor its trained plant matrix scores at 1.5x threshold. A matrix would rank
these properly; it ships one for plants, MIT licensed, and adopting it is its
own piece of work.

So this is deliberately tuned for FEW, STRONG hits rather than complete
coverage: a bare GT/AG scan over a 2 kb unit returns hundreds of pairs and is
worse than useless. Every candidate must clear all four of:

  - a donor matching GT plus the plant consensus around it
  - an acceptor with a pyrimidine tract in front of it
  - a spacing in the range plant introns actually occupy
  - an intron body that is AT-rich, which is how a plant cell recognises an
    intron at all

Output says `screen: 'consensus'` so nobody reads it as a calibrated score, and
a clean result means "nothing obvious", never "nothing".
"""

import re
from typing import Any, Dict, List, Optional

# Plant 5' donor: the exon ends, then GT opens the intron. GTAAG is the strong
# form; GTA and GTG cover most real ones.
_DONOR = re.compile(r'(?=(GT[AG]AG))')
_DONOR_WEAK = re.compile(r'(?=(GT[AG]))')

# 3' acceptor: a pyrimidine tract, then AG closes the intron.
_ACCEPTOR = re.compile(r'(?=([CT]{5,}[ACGT]{0,8}AG))')

# Plant introns are short. Arabidopsis sits around 100 bp; below 50 the
# spliceosome does not engage, and a very long one is not what a cryptic pair
# inside a CDS looks like.
MIN_INTRON = 60
MAX_INTRON = 500

# Plant intron recognition depends on the body being AT-rich relative to its
# exons. A GC-rich stretch between a GT and an AG is not spliced.
MIN_AT_FRACTION = 0.60

# A long list is read as noise and then ignored, so the screen reports the
# strongest few and says how many it found. "Showing N of M" is the honest
# shape; a silent cut is not.
MAX_REPORTED = 10


def _at_fraction(seq: str) -> float:
    if not seq:
        return 0.0
    return (seq.count('A') + seq.count('T')) / len(seq)


def _junction_at(junctions: List[Dict[str, Any]], start: int, end: int):
    """The fusion scar inside this window, if one is there."""
    return next((j for j in junctions if start < j['at'] < end), None)


def cryptic_pairs(
    sequence: str,
    cds_start: Optional[int] = None,
    cds_end: Optional[int] = None,
    junctions: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Donor/acceptor pairs that could excise sequence from the mature message.

    Scanned over the coding region only: a pair in the terminator removes
    nothing anyone cares about, and widening the window is how a screen like
    this becomes noise.

    Each pair carries ``removes``, ``in_frame`` (the dangerous kind),
    ``spans_junction``, and ``strength`` — 'strong' when the donor matches the
    full GT[AG]AG consensus, 'possible' otherwise.
    """
    seq = (sequence or '').upper()
    out: Dict[str, Any] = {
        'screen': 'consensus', 'checked': False, 'pairs': [],
        'note': ('a consensus screen, not a calibrated model: it reports few '
                 'strong candidates and will miss real sites a trained matrix '
                 'would find'),
    }
    if not seq:
        return out

    lo = max(0, cds_start if cds_start is not None else 0)
    hi = min(len(seq), cds_end if cds_end is not None else len(seq))
    if hi - lo < MIN_INTRON:
        return out
    out['checked'] = True

    region = seq[lo:hi]
    junctions = junctions or []

    strong_donors = {m.start() + lo for m in _DONOR.finditer(region)}
    donors = sorted(strong_donors | {m.start() + lo
                                     for m in _DONOR_WEAK.finditer(region)})
    acceptors = sorted(
        {m.start(1) + len(m.group(1)) + lo for m in _ACCEPTOR.finditer(region)})

    for d in donors:
        for a in acceptors:
            removed = a - d
            if removed < MIN_INTRON or removed > MAX_INTRON:
                continue
            body = seq[d:a]
            if _at_fraction(body) < MIN_AT_FRACTION:
                continue
            crossing = _junction_at(junctions, d, a)
            out['pairs'].append({
                'donor': d,
                'acceptor': a,
                'removes': removed,
                'in_frame': removed % 3 == 0,
                'at_fraction': round(_at_fraction(body), 3),
                'strength': 'strong' if d in strong_donors else 'possible',
                'spans_junction': crossing is not None,
                'junction_between': crossing['between'] if crossing else None,
            })

    # ONE acceptor per donor, not every acceptor in range.
    #
    # Pairing each donor with each acceptor turned 21 donors into 121 "pairs"
    # on a Level 2 cassette, 5.8 per donor, which is the noise this screen was
    # supposed to avoid. A donor has one intron, not six: keep the acceptor
    # that makes the shortest one, which is the one the spliceosome is most
    # likely to take, and say how many others that donor could reach so the
    # count is not quietly hidden.
    by_donor: Dict[int, Dict[str, Any]] = {}
    reach: Dict[int, int] = {}
    for pair in out['pairs']:
        d = pair['donor']
        reach[d] = reach.get(d, 0) + 1
        if d not in by_donor or pair['removes'] < by_donor[d]['removes']:
            by_donor[d] = pair
    for d, pair in by_donor.items():
        pair['other_acceptors_in_range'] = reach[d] - 1

    pairs = sorted(by_donor.values(),
                   key=lambda p: (not p['in_frame'],
                                  p['strength'] != 'strong', p['donor']))
    out['donors_considered'] = len(reach)
    out['pairs'] = pairs[:MAX_REPORTED]
    out['pairs_found'] = len(pairs)
    out['truncated'] = len(pairs) > MAX_REPORTED
    return out


def warnings_for(found: Dict[str, Any]) -> List[str]:
    """The findings as sentences, for the `warnings` list already rendered."""
    out: List[str] = []
    if not found.get('checked') or not found.get('pairs'):
        return out

    pairs = found['pairs']
    in_frame = [p for p in pairs if p['in_frame']]
    made_here = [p for p in pairs if p['spans_junction']]

    if in_frame:
        first = in_frame[0]
        out.append(
            f"{len(in_frame)} possible cryptic splice pair(s) would remove a "
            f"multiple of three bases from the message (the first removes "
            f"{first['removes']} bp at {first['donor']}..{first['acceptor']}). "
            f"The protein would stay in frame and run near the right size, so a "
            f"western would not show it. Worth checking by hand.")

    out_of_frame = [p for p in pairs if not p['in_frame']]
    if out_of_frame:
        out.append(
            f"{len(out_of_frame)} further possible cryptic splice pair(s) would "
            f"shift the reading frame.")

    if made_here:
        out.append(
            f"{len(made_here)} of these pair(s) span a fusion scar, so they "
            f"exist only in the assembled unit and in no individual part.")

    if found.get('truncated'):
        out.append(
            f"Showing the {len(pairs)} strongest of {found.get('pairs_found')} "
            f"candidate pairs.")
    out.append(
        "Cryptic splice screen is consensus-based: it reports few strong "
        "candidates and will miss real sites a calibrated matrix would find.")
    return out
