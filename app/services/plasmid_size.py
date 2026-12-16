"""
How big is the plasmid a part is supplied in — and is that a fact or a guess?

The reaction calculator needs the whole circular plasmid's length, because you
pipette the plasmid and 1 mol of plasmid is 1 mol of insert. The library often
holds that number. When it does not, the only thing left is to approximate: the
insert, plus a typical MoClo backbone.

The approximation is fine. Presenting it as a fact is not — that is how a
141 bp guide module came to be read as a 2.6 kb plasmid on screen. So the
answer always carries whether it is known, and the two cannot be separated by a
caller who forgets to ask: `plasmid_size()` returns both.

This existed twice, with the same `n + 2500` written out in both
`models/part.py` and `services/crispr_design.py`. Two copies of one rule is how
the four splices drifted and how two export paths disagreed about which enzyme
releases a part. One rule, one place.
"""

from typing import Any, NamedTuple, Optional

# Below this, a stored sequence reads as an insert that must be sitting in a
# vector; at or above it, as something already plasmid-sized.
_PLASMID_LIKE_FROM = 2000

# A typical MoClo Level 0 / Level 1 backbone, give or take. Only ever added to
# an insert that is clearly not a whole plasmid, and only ever reported as an
# approximation.
_TYPICAL_BACKBONE = 2500


class PlasmidSize(NamedTuple):
    """
    `size` in bp, or None if nothing can be said at all.

    `recorded` is True when the library holds this number, False when it is the
    approximation below. Show the number to a person only with this beside it.
    """

    size: Optional[int]
    recorded: bool

    @property
    def approximate(self) -> bool:
        return self.size is not None and not self.recorded


def approximate_from_insert(insert_length: int) -> int:
    """
    The fallback, named so it reads as what it is at every call site.

    A small module or filler — a dummy, an end-linker — is supplied in a full
    vector, so its plasmid is the insert plus a backbone. Something already
    this large reads as a whole plasmid and is returned unchanged.
    """
    return (insert_length if insert_length >= _PLASMID_LIKE_FROM
            else insert_length + _TYPICAL_BACKBONE)


def looks_plasmid_sized(length: int) -> bool:
    """
    Whether a bare number can be a whole plasmid at all.

    Below this it is an insert that must be sitting in a vector — which is how
    a 23 bp dummy fragment is told apart from the 4,368 bp plasmid it is
    supplied in when all that survives is one unlabelled number.
    """
    return length >= _PLASMID_LIKE_FROM


def of_part(part: Any) -> PlasmidSize:
    """
    The same answer for anything part-shaped, Part model or not.

    A `Part` already resolves this (it can reach the plasmid it links to), so
    ask it; anything else goes through the rule below. Callers that need the
    number for a reaction want both halves, so this returns the pair rather
    than making each call site remember to ask twice.
    """
    getter = getattr(part, 'plasmid_size', None)
    recorded = getattr(part, 'plasmid_size_is_recorded', None)
    if callable(getter):
        size = getter()
        return PlasmidSize(size, bool(recorded()) if callable(recorded) else size is not None)
    return plasmid_size(part)


def plasmid_size(part: Any, linked_size: Optional[int] = None) -> PlasmidSize:
    """
    The size of the plasmid `part` is supplied in, and whether it is known.

    In order: the part's own recorded `size`; the real length of the plasmid it
    links to, which beats any guess and repairs parts made before `size` was
    recorded; and failing both, the approximation.

    `linked_size` is passed in rather than looked up here so this module does
    not reach into the models and this function stays something a test can call
    with a plain object.
    """
    size = getattr(part, 'size', None)
    try:
        if size:
            return PlasmidSize(int(size), True)
    except (TypeError, ValueError):
        pass

    if linked_size:
        try:
            return PlasmidSize(int(linked_size), True)
        except (TypeError, ValueError):
            pass

    sequence = getattr(part, 'sequence', None)
    if sequence:
        return PlasmidSize(approximate_from_insert(len(sequence)), False)

    return PlasmidSize(None, False)
