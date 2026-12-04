"""
Telling a vector backbone from the piece that gets cloned, by what it carries.

A Type IIS digest of a circular plasmid gives two pieces, and which one is the
part cannot be read off the DNA. The tool used to answer by size: the shortest
release wins. That rule is right most of the time and silently wrong the moment
an insert outgrows its carrier — a stacked multi-unit Level 2 insert in a small
backbone, or a Level 1 unit in a large binary vector. gNP184 was filed as a
5,811 bp "part" and only reading its features — RB T-DNA repeat, trfA, ori,
AmpR, oriV, LB T-DNA repeat — showed that the big piece was the vector and the
1,463 bp piece was the transcription unit.

So ask the annotations instead. A real acceptor annotates its origin and its
resistance marker, and the parts cloned INTO it never do; a MoClo dropout is
usually lacZ-alpha or ccdB, which a backbone never is. Two independent signals,
pointing opposite ways.

Biased toward saying "I don't know". A missed marker falls back to the size
rule and says so; a false marker would silently pick the wrong half of a
digest, which is the failure this module exists to prevent.

The idea and the bias come from SpliceCraft by Sebastian Cocioba (Binomica
Labs, MIT licensed), which calls it `_fragment_has_backbone_marker`. No code
is taken from it: the keyword sets and the second, opposite reading of stuffer
markers are our own. See NOTICE.
"""

import re
from typing import Any, Dict, List, Optional

# Origins of replication and the proteins that run them.
_BACKBONE_WORDS = {
    'ori', 'oriv', 'orit', 'ori2', 'colel', 'cole1', 'pmb1', 'p15a', 'pbr322',
    'psc101', 'puc', 'rep', 'repa', 'repb', 'repe', 'trfa', 'rk2', 'pvs1',
    'incp', 'mob', 'tra', 'rop', 'rom',
    # Selection markers: the gene names and the usual labels.
    'ampr', 'kanr', 'cmr', 'specr', 'smr', 'tetr', 'gmr', 'gentr', 'hygr',
    'bsdr', 'puror', 'zeor', 'nour', 'bler', 'bla', 'npti', 'nptii', 'neo',
    'aada', 'aac', 'aph', 'cat', 'teta', 'hph', 'hyg', 'sul1', 'strab',
    # Agrobacterium binary vector furniture: the T-DNA borders belong to the
    # vector, never to a MoClo part.
    'lb', 'rb', 'tdna', 't-dna', 'vird', 'vire',
}

# Stuffers: what sits in an EMPTY acceptor's cloning slot and is thrown away on
# assembly. Seeing one is positive evidence that a fragment is the dropout.
_STUFFER_WORDS = {
    'lacz', 'lacza', 'lacz-alpha', 'laczalpha', 'ccdb', 'sacb', 'stuffer',
    'dropout', 'filler', 'rfp', 'mrfp', 'dsred', 'gfpuv', 'amilcp', 'spacer',
}

# Feature types whose labels are worth reading at all. A misc_feature called
# "ori" counts; a primer_bind called "ori-F" does not.
_READABLE_TYPES = {
    'rep_origin', 'cds', 'gene', 'misc_feature', 'promoter', 'terminator',
    'regulatory', 'mobile_element', 'protein_bind', 'repeat_region', '',
}

_TOKEN = re.compile(r'[a-z0-9]+')


def _tokens(label: str) -> set:
    """The words in a label, lowercased, punctuation dropped."""
    return set(_TOKEN.findall((label or '').lower()))


def _feature_words(feature: Dict[str, Any]) -> set:
    ftype = str(feature.get('type') or '').strip().lower()
    if ftype not in _READABLE_TYPES:
        return set()
    return _tokens(feature.get('label') or feature.get('name') or '')


def backbone_markers(features: Optional[List[Dict[str, Any]]]) -> List[str]:
    """
    The feature labels that make this fragment look like a vector backbone,
    in the order they appear, de-duplicated.

    Returned as labels rather than a bare True so a caller can say "carries
    AmpR, oriV", which reads as a diagnosis, instead of "carries a backbone
    marker", which a user cannot act on.
    """
    return _matching(features, _BACKBONE_WORDS)


def stuffer_markers(features: Optional[List[Dict[str, Any]]]) -> List[str]:
    """The feature labels that make this fragment look like an acceptor's dropout."""
    return _matching(features, _STUFFER_WORDS)


def _matching(features, words) -> List[str]:
    found: List[str] = []
    for f in features or []:
        if not isinstance(f, dict):
            continue
        if _feature_words(f) & words:
            label = str(f.get('label') or f.get('name') or f.get('type') or '').strip()
            if label and label not in found:
                found.append(label)
    return found


def classify_fragment(features: Optional[List[Dict[str, Any]]]) -> str:
    """
    ``'backbone'``, ``'insert'`` or ``'unknown'`` for a digest fragment.

    ``'unknown'`` is the honest answer and the common one: a fragment with no
    annotations at all, or one carrying both kinds of marker, tells us nothing
    and the caller should fall back to its own rule rather than trust this.
    """
    back = backbone_markers(features)
    stuff = stuffer_markers(features)
    if back and not stuff:
        return 'backbone'
    if stuff and not back:
        return 'insert'
    return 'unknown'
