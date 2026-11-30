"""
Restriction site finder for MoClo assembly.

This module provides functions to find and analyze restriction enzyme
sites used in MoClo assembly (BsaI, BpiI/BbsI, BsmBI).
"""

import re
from typing import List, Dict, Any, Optional, Tuple


# MoClo restriction enzyme recognition sequences
MOCLO_ENZYMES = {
    'BsaI': {
        'recognition': 'GGTCTC',
        'cut_pattern': 'GGTCTC(N)1/5',  # Cuts 1 base on top strand, 5 on bottom
        'overhang_length': 4
    },
    'BpiI': {  # Also known as BbsI
        'recognition': 'GAAGAC',
        'cut_pattern': 'GAAGAC(N)2/6',  # Cuts 2 bases on top strand, 6 on bottom
        'overhang_length': 4
    },
    'BsmBI': {
        'recognition': 'CGTCTC',
        'cut_pattern': 'CGTCTC(N)1/5',  # Cuts 1 base on top strand, 5 on bottom
        'overhang_length': 4
    }
}

# Nucleotides between the recognition sequence and the 4 bp overhang (top strand).
_ENZYME_SPACER = {'BsaI': 1, 'BsmBI': 1, 'BpiI': 2}


def find_moclo_sites(
    sequence: str,
    enzyme: str = 'BsaI',
    include_reverse: bool = True
) -> List[Dict[str, Any]]:
    """
    Find all MoClo restriction sites in a sequence.
    
    Args:
        sequence: DNA sequence to search
        enzyme: Enzyme name ('BsaI', 'BpiI', or 'BsmBI')
        include_reverse: Whether to search reverse complement
        
    Returns:
        List of site dictionaries with:
            - enzyme: Enzyme name
            - position: Position in sequence (0-indexed)
            - strand: 'forward' or 'reverse'
            - recognition_site: Recognition sequence
            - overhang_5prime: 5' overhang after digestion
            - overhang_3prime: 3' overhang after digestion
            
    Raises:
        ValueError: If enzyme is not recognized
    """
    if enzyme not in MOCLO_ENZYMES:
        raise ValueError(f"Unknown enzyme: {enzyme}. Must be one of {list(MOCLO_ENZYMES.keys())}")
    
    enzyme_info = MOCLO_ENZYMES[enzyme]
    recognition = enzyme_info['recognition']
    
    sites = []
    sequence = sequence.upper()
    
    # Find forward strand sites
    sites.extend(_find_sites_on_strand(sequence, enzyme, recognition, 'forward'))
    
    # Find reverse strand sites
    if include_reverse:
        reverse_comp = reverse_complement(sequence)
        reverse_sites = _find_sites_on_strand(reverse_comp, enzyme, recognition, 'reverse')
        
        # Adjust positions for reverse strand
        for site in reverse_sites:
            site['position'] = len(sequence) - site['position'] - len(recognition)
        
        sites.extend(reverse_sites)
    
    # Sort by position
    sites.sort(key=lambda x: x['position'])
    
    return sites


def _find_sites_on_strand(
    sequence: str,
    enzyme: str,
    recognition: str,
    strand: str
) -> List[Dict[str, Any]]:
    """
    Find restriction sites on a single strand.
    
    Args:
        sequence: DNA sequence
        enzyme: Enzyme name
        recognition: Recognition sequence
        strand: 'forward' or 'reverse'
        
    Returns:
        List of site dictionaries
    """
    sites = []
    
    # Find all occurrences of recognition sequence
    for match in re.finditer(recognition, sequence):
        position = match.start()
        
        # Calculate overhangs
        overhangs = _calculate_overhangs(sequence, position, enzyme, strand)
        
        if overhangs:
            # Store the overhang - for both forward and reverse, we now get the same value
            # which represents the overhang sequence at this cut site
            site = {
                'enzyme': enzyme,
                'position': position,
                'strand': strand,
                'recognition_site': recognition,
                'overhang_5prime': overhangs[0],
                'overhang_3prime': overhangs[1]
            }
            sites.append(site)
    
    return sites


def _calculate_overhangs(
    sequence: str,
    position: int,
    enzyme: str,
    strand: str
) -> Optional[Tuple[str, str]]:
    """
    Calculate the 4bp overhangs created after enzyme digestion.
    
    For BsaI: GGTCTC N^NNNN (cuts after recognition + 1bp)
    For BpiI: GAAGAC NN^NNNN (cuts after recognition + 2bp)
    For BsmBI: CGTCTC N^NNNN (cuts after recognition + 1bp)
    
    Args:
        sequence: DNA sequence
        position: Position of recognition site
        enzyme: Enzyme name
        strand: 'forward' or 'reverse'
        
    Returns:
        Tuple of (5' overhang, 3' overhang) or None if insufficient sequence
    """
    enzyme_info = MOCLO_ENZYMES[enzyme]
    recognition = enzyme_info['recognition']
    
    # Determine cut position offset
    if enzyme == 'BsaI' or enzyme == 'BsmBI':
        cut_offset = 1  # Cuts 1 base after recognition
    elif enzyme == 'BpiI':
        cut_offset = 2  # Cuts 2 bases after recognition
    else:
        return None
    
    # Calculate positions
    rec_end = position + len(recognition)
    cut_pos = rec_end + cut_offset
    overhang_end = cut_pos + 4
    
    # Check if we have enough sequence
    if overhang_end > len(sequence):
        return None
    
    # Extract overhang sequence
    overhang = sequence[cut_pos:overhang_end]
    
    if len(overhang) != 4:
        return None
    
    if strand == 'forward':
        # For forward strand, the overhang sequence after the cut is the 3' overhang
        # This overhang will be on the 5' side of the insertion site
        return (overhang, overhang)
    else:
        # For reverse strand, reverse complement the overhang
        # This overhang will be on the 3' side of the insertion site
        overhang_rc = reverse_complement(overhang)
        return (overhang_rc, overhang_rc)


def identify_cassette_slots(sites: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Identify cassette insertion slots from restriction sites.
    
    A cassette slot consists of two restriction sites that flank
    an insertion region. The sites should be in opposite orientations.
    
    Args:
        sites: List of restriction site dictionaries
        
    Returns:
        List of slot dictionaries with:
            - slot_number: Slot identifier (1, 2, 3, ...)
            - site_5prime: 5' restriction site
            - site_3prime: 3' restriction site
            - expected_overhang_5prime: Expected 5' overhang for cassette
            - expected_overhang_3prime: Expected 3' overhang for cassette
            - insertion_start: Start position for insertion
            - insertion_end: End position for insertion
    """
    if len(sites) < 2:
        return []
    
    slots = []
    slot_number = 1
    
    # Group sites into pairs
    # In MoClo, sites typically come in pairs flanking insertion regions
    i = 0
    while i < len(sites) - 1:
        site1 = sites[i]
        site2 = sites[i + 1]
        
        # Check if sites are in opposite orientations (typical for MoClo)
        if site1['strand'] != site2['strand']:
            # This is likely a cassette slot
            slot = _create_slot_from_sites(site1, site2, slot_number)
            if slot:  # Only add if slot creation succeeded
                slots.append(slot)
                slot_number += 1
            i += 2  # Skip both sites
        else:
            i += 1
    
    return slots


def _create_slot_from_sites(
    site1: Dict[str, Any],
    site2: Dict[str, Any],
    slot_number: int
) -> Optional[Dict[str, Any]]:
    """
    Create a cassette slot from two restriction sites.
    
    In MoClo, a cassette insertion slot is formed by two restriction sites
    in opposite orientations. The forward site creates the 5' overhang,
    and the reverse site creates the 3' overhang.
    
    Args:
        site1: First restriction site
        site2: Second restriction site
        slot_number: Slot identifier
        
    Returns:
        Slot dictionary or None if overhangs cannot be determined
    """
    # Determine which site is 5' and which is 3' based on position
    if site1['position'] < site2['position']:
        site_5prime = site1
        site_3prime = site2
    else:
        site_5prime = site2
        site_3prime = site1
    
    # Calculate insertion region
    rec_site = site_5prime.get('recognition_site')
    if rec_site:
        rec_len = len(rec_site)
    else:
        # Fall back to enzyme recognition length from MOCLO_ENZYMES
        enzyme = site_5prime.get('enzyme', 'BsaI')
        rec_len = len(MOCLO_ENZYMES.get(enzyme, {}).get('recognition', 'GGTCTC'))
    insertion_start = site_5prime['position'] + rec_len
    insertion_end = site_3prime['position']
    
    # Determine expected overhangs for cassette based on strand orientation
    # For MoClo Golden Gate assembly:
    # - The 5' site (typically reverse strand) provides the 5' overhang for the cassette
    # - The 3' site (typically forward strand) provides the 3' overhang for the cassette
    # 
    # For reverse strand sites: use overhang_5prime (the overhang on the 5' side after digestion)
    # For forward strand sites: use overhang_3prime (the overhang on the 3' side after digestion)
    
    # Get the correct overhang from each site based on its strand
    if site_5prime['strand'] == 'reverse':
        overhang_5prime_val = site_5prime.get('overhang_5prime', 'NNNN')
    else:
        overhang_5prime_val = site_5prime.get('overhang_3prime', 'NNNN')
    
    if site_3prime['strand'] == 'forward':
        overhang_3prime_val = site_3prime.get('overhang_3prime', 'NNNN')
    else:
        overhang_3prime_val = site_3prime.get('overhang_5prime', 'NNNN')
    
    # If we don't have valid overhangs, return None
    if not overhang_5prime_val or not overhang_3prime_val:
        return None
    
    # Validate overhangs are 4 bases
    if len(overhang_5prime_val) != 4 or len(overhang_3prime_val) != 4:
        return None
    
    return {
        'slot_number': slot_number,
        'site_5prime': site_5prime,
        'site_3prime': site_3prime,
        'expected_overhang_5prime': overhang_5prime_val,
        'expected_overhang_3prime': overhang_3prime_val,
        'insertion_start': insertion_start,
        'insertion_end': insertion_end,
        'insertion_length': insertion_end - insertion_start
    }


def get_insertion_overhangs(
    sequence: str,
    site: Dict[str, Any]
) -> Tuple[str, str]:
    """
    Get the overhangs at an insertion site after digestion.
    
    Args:
        sequence: DNA sequence
        site: Restriction site dictionary
        
    Returns:
        Tuple of (5' overhang, 3' overhang)
    """
    enzyme = site['enzyme']
    position = site['position']
    strand = site['strand']
    
    overhangs = _calculate_overhangs(sequence, position, enzyme, strand)
    
    if overhangs:
        return overhangs
    
    return ('NNNN', 'NNNN')


def reverse_complement(sequence: str) -> str:
    """
    Get the reverse complement of a DNA sequence.
    
    Args:
        sequence: DNA sequence
        
    Returns:
        Reverse complement sequence
    """
    complement = {
        'A': 'T', 'T': 'A', 'C': 'G', 'G': 'C',
        'R': 'Y', 'Y': 'R', 'S': 'S', 'W': 'W',
        'K': 'M', 'M': 'K', 'B': 'V', 'V': 'B',
        'D': 'H', 'H': 'D', 'N': 'N'
    }
    
    return ''.join(complement.get(base, base) for base in reversed(sequence.upper()))


def annotate_sites_in_sequence(
    sequence: str,
    sites: List[Dict[str, Any]]
) -> str:
    """
    Create an annotated sequence showing restriction sites.
    
    Args:
        sequence: DNA sequence
        sites: List of restriction sites
        
    Returns:
        Annotated sequence string with sites marked
    """
    if not sites:
        return sequence
    
    # Create a list to build annotated sequence
    result = []
    last_pos = 0
    
    for site in sorted(sites, key=lambda x: x['position']):
        pos = site['position']
        rec_len = len(site['recognition_site'])
        
        # Add sequence before site
        result.append(sequence[last_pos:pos])
        
        # Add annotated site
        result.append(f"[{site['enzyme']}:{sequence[pos:pos+rec_len]}]")
        
        last_pos = pos + rec_len
    
    # Add remaining sequence
    result.append(sequence[last_pos:])
    
    return ''.join(result)


def validate_moclo_backbone(
    sequence: str,
    enzyme: str = 'BsaI',
    min_sites: int = 2
) -> Tuple[bool, str, List[Dict[str, Any]]]:
    """
    Validate that a sequence is suitable as a MoClo backbone.
    
    Args:
        sequence: DNA sequence to validate
        enzyme: Expected restriction enzyme
        min_sites: Minimum number of sites required
        
    Returns:
        Tuple of (is_valid, message, sites)
    """
    try:
        sites = find_moclo_sites(sequence, enzyme)
        
        if len(sites) < min_sites:
            return (
                False,
                f"Insufficient {enzyme} sites found. Expected at least {min_sites}, found {len(sites)}",
                sites
            )
        
        # Check if sites can form cassette slots
        slots = identify_cassette_slots(sites)
        
        if not slots:
            return (
                False,
                f"Found {len(sites)} {enzyme} sites but they don't form valid cassette insertion slots",
                sites
            )
        
        return (
            True,
            f"Valid MoClo backbone with {len(slots)} cassette slot(s)",
            sites
        )
        
    except Exception as e:
        return (False, f"Validation error: {str(e)}", [])


def build_moclo_acceptor(
    overhang_5prime: str,
    overhang_3prime: str,
    enzyme: str = 'BsaI',
    stuffer: Optional[str] = None,
    arm_5: str = 'AGCGTCAGGCACTGTGCCTGACGATCAGTACGGCAT',
    arm_3: str = 'ATGCCGTACTGATCGTCAGGCACAGTGCCTGACGCT',
) -> str:
    """
    Build a minimal, correctly wired MoClo acceptor sequence for one slot.

    The two Type IIS sites are convergent (recognition sequences point inward at
    the dropout) and spaced so that digestion removes the dropout and both
    recognition sequences, leaving the backbone terminating in
    ``overhang_5prime`` and ``overhang_3prime``. ``compute_slot_overhangs`` reads
    this layout back exactly.

    Layout (5' -> 3'):
        arm_5  overhang_5prime  spacer  <rev recognition>  stuffer
        <fwd recognition>  spacer  overhang_3prime  arm_3
    """
    if enzyme not in MOCLO_ENZYMES:
        raise ValueError(f"Unknown enzyme: {enzyme}")
    rec = MOCLO_ENZYMES[enzyme]['recognition']
    rec_rc = reverse_complement(rec)
    spacer = 'A' * _ENZYME_SPACER[enzyme]
    if stuffer is None:
        stuffer = 'TGACT' * 12  # generic dropout placeholder, no Type IIS sites
    return (
        arm_5
        + overhang_5prime.upper()
        + spacer + rec_rc            # reverse-strand site, cuts toward the dropout
        + stuffer.upper()
        + rec + spacer               # forward-strand site, cuts toward the dropout
        + overhang_3prime.upper()
        + arm_3
    )


def compute_slot_overhangs(
    sequence: str,
    enzyme: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Find convergent Type IIS site pairs in a MoClo acceptor and return, for each
    slot, the exact excision window and the two 4 bp fusion overhangs the insert
    must present.

    This models Golden Gate faithfully: a MoClo acceptor carries, per slot, an
    upstream site on the reverse strand and a downstream site on the forward
    strand, both pointing inward at a dropout. Digestion removes the dropout and
    both recognition sequences, leaving the backbone terminating in two 4 bp
    overhangs. The insert ligates between them, so the final product is
    ``backbone[:excise_start] + insert_body + backbone[excise_end:]`` with each
    overhang present exactly once and no recognition site left behind.

    Each slot dict contains:
      - ``slot_number``, ``enzyme``
      - ``overhang_5prime`` / ``overhang_3prime`` (fusion scars; the insert's
        5' and 3' overhangs must equal these, or their reverse complements for a
        reverse-orientation insert)
      - ``excise_start`` / ``excise_end`` (half-open window to cut out; also
        exposed as ``insertion_start`` / ``insertion_end`` /
        ``insertion_length`` and ``expected_overhang_5prime`` /
        ``expected_overhang_3prime`` for older callers)
    """
    seq = (sequence or '').upper()
    candidates = [enzyme] if enzyme else ['BsaI', 'BpiI', 'BsmBI']

    for enz in candidates:
        if enz not in MOCLO_ENZYMES:
            continue
        spacer = _ENZYME_SPACER[enz]
        sites = sorted(
            find_moclo_sites(seq, enzyme=enz, include_reverse=True),
            key=lambda s: s['position']
        )

        slots = []
        slot_number = 1
        i = 0
        while i < len(sites) - 1:
            upstream, downstream = sites[i], sites[i + 1]
            # A slot is an upstream reverse-strand site and a downstream
            # forward-strand site, both facing the dropout between them.
            if upstream['strand'] != 'reverse' or downstream['strand'] != 'forward':
                i += 1
                continue

            p_up = upstream['position']      # start of the reverse motif on top strand
            p_down = downstream['position']  # start of the forward motif on top strand

            # Backbone-retained overhangs sit outside the recognition motifs.
            oh5_start, oh5_end = p_up - 4 - spacer, p_up - spacer
            oh3_start, oh3_end = p_down + 6 + spacer, p_down + 10 + spacer

            if oh5_start < 0 or oh3_end > len(seq) or oh5_end >= oh3_start:
                i += 1
                continue

            oh5 = seq[oh5_start:oh5_end]
            oh3 = seq[oh3_start:oh3_end]
            if len(oh5) != 4 or len(oh3) != 4:
                i += 1
                continue

            excise_start = oh5_end          # first base after the retained 5' overhang
            excise_end = oh3_start          # first base of the retained 3' overhang

            slots.append({
                'slot_number': slot_number,
                'enzyme': enz,
                'overhang_5prime': oh5,
                'overhang_3prime': oh3,
                'expected_overhang_5prime': oh5,
                'expected_overhang_3prime': oh3,
                'excise_start': excise_start,
                'excise_end': excise_end,
                'insertion_start': excise_start,
                'insertion_end': excise_end,
                'insertion_length': excise_end - excise_start,
                'site_5prime': upstream,
                'site_3prime': downstream,
            })
            slot_number += 1
            i += 2

        if slots:
            return slots

    return []


def released_fragment(
    sequence: str,
    enzyme: str = 'BpiI',
    circular: bool = True
) -> Optional[Dict[str, Any]]:
    """
    Return the fragment a Type IIS digest RELEASES from a finished construct —
    the insert the next level ligates — or None if the sequence carries no
    inward-facing pair of sites.

    This is the mirror image of :func:`compute_slot_overhangs`. An acceptor's
    sites point outward at a dropout, so the dropout carries both recognition
    sequences away and the backbone keeps the fusion overhangs. A finished unit
    (a Level 1 plasmid used at Level 2, say) is wired the other way round: an
    upstream forward-strand site and a downstream reverse-strand site both point
    inward at the unit, so digestion leaves the recognition sequences behind on
    the backbone and releases the unit flanked by its two 4 bp fusion overhangs.

    The released fragment therefore runs from the forward site's cut to the
    reverse site's cut, and its first and last 4 bases ARE the overhangs — the
    same convention the part GenBank parser uses, so the result can be stored as
    a part's sequence directly.

    Returns a dict with:
      - ``sequence`` (the released fragment, overhangs included)
      - ``overhang_5prime`` / ``overhang_3prime``
      - ``start`` / ``end`` (half-open window on ``sequence``; ``end`` <=
        ``start`` when the fragment wraps a circular origin)
      - ``wraps`` (True when it runs through the origin)
      - ``internal_sites`` (recognition motifs of the same enzyme left inside the
        fragment; 0 for a construct that is ready for the next level)
    """
    seq = (sequence or '').upper()
    if enzyme not in MOCLO_ENZYMES or not seq:
        return None
    rec = MOCLO_ENZYMES[enzyme]['recognition']
    rec_rc = reverse_complement(rec)
    spacer = _ENZYME_SPACER[enzyme]
    n = len(seq)

    sites = find_moclo_sites(seq, enzyme=enzyme, include_reverse=True)
    forward = [s['position'] for s in sites if s['strand'] == 'forward']
    reverse = [s['position'] for s in sites if s['strand'] == 'reverse']
    if not forward or not reverse:
        return None

    candidates = []
    for p_fwd in forward:
        for p_rev in reverse:
            start = p_fwd + len(rec) + spacer   # first base of the 5' overhang
            end = p_rev - spacer                # first base after the 3' overhang
            if start > n or end < 0:
                continue
            if end > start:
                body = seq[start:end]
                wraps = False
            elif circular:
                body = seq[start:] + seq[:end]
                wraps = True
            else:
                continue
            if len(body) < 8 or len(body) >= n:
                continue
            candidates.append({
                'sequence': body,
                'overhang_5prime': body[:4],
                'overhang_3prime': body[-4:],
                'start': start % n,
                'end': end % n,
                'wraps': wraps,
                'internal_sites': body.count(rec) + body.count(rec_rc),
            })

    if not candidates:
        return None
    # A construct that is ready for the next level has exactly one clean pair.
    # Where a stray site makes several readings possible, the shortest release
    # with the fewest sites left inside it is the one the enzyme gives.
    candidates.sort(key=lambda c: (c['internal_sites'], len(c['sequence'])))
    return candidates[0]


def features_in_fragment(
    features: Optional[List[Dict[str, Any]]],
    released: Dict[str, Any],
    full_length: int
) -> List[Dict[str, Any]]:
    """
    Re-express a construct's features in the coordinates of the fragment that
    :func:`released_fragment` cut out of it.

    A part is drawn and exported from its own sequence, so an annotation that
    stayed behind on the backbone is dropped rather than carried over at a
    position past the part's end — where it would be scaled onto the canvas and
    drawn off the edge. One that straddles a cut is kept, clipped, only if most
    of it is inside.
    """
    out: List[Dict[str, Any]] = []
    if not features or not full_length:
        return out
    insert_len = len(released['sequence'])
    frag_start = released['start']
    for feat in features:
        try:
            feat_start = int(feat.get('start', 0))
            feat_end = int(feat.get('end', 0))
        except (TypeError, ValueError):
            continue
        if feat_end <= feat_start:
            continue
        start = (feat_start - frag_start) % full_length
        end = start + (feat_end - feat_start)
        if start >= insert_len:
            continue
        if end > insert_len:
            if (insert_len - start) / (end - start) <= 0.5:
                continue
            end = insert_len
        out.append({**feat, 'start': start, 'end': end})
    out.sort(key=lambda f: f.get('start', 0))
    return out
