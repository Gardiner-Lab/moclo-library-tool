"""
The enzyme named on a protocol is the one someone puts in the tube.

The Plasmid Assembly page worked the enzyme out for itself, from
`selectedBackbone.level === '2'`. Nothing writes that field: `Backbone.create()`
has no `level` parameter, the upload form has no box for it, and the demo
acceptors are seeded without it. So the test was false for every backbone in
every library, and every Level 2 assembly was labelled BsaI — in the modal, in
the reagent table, in the dashboard record it saved, and again in the calculator
when that record was re-opened. The volumes were right the whole time, so
nothing looked wrong.

The server already answers this properly and sends the answer in the response
the page is rendering from. These tests pin the two halves of that: the fields
the server promises, and the browser not growing its own copy of the rule back.
"""
import os
import re
import subprocess
import tempfile

import pytest

import app.models.database
from app.models.backbone import Backbone
from app.models.database import get_database
from app.models.part import Part
from app.models.user import User
from app.services.assembly import create_cassette
from app.services.plasmid_assembly import assemble_plasmid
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
    return User.create(username="enz", password="password123")


def _acceptor(user, oh5, oh3, enzyme, name="acc"):
    """A backbone made exactly the way the upload path and the demo seed make
    one: no level, because no code path can set it."""
    return Backbone.create(name=name, owner_id=user.id,
                           sequence=build_moclo_acceptor(oh5, oh3, enzyme=enzyme),
                           description="acceptor", restriction_sites=[],
                           overhang_5prime=oh5, overhang_3prime=oh3,
                           contributor=user.username, lab_source="lab")


def _cassette(user, oh5, oh3, tag="c"):
    a = Part.create(name=f"{tag}-pro", part_type="NonCodingPromoter",
                    sequence=oh5 + "TATTAACCGG" * 4 + "AATG",
                    overhang_5prime=oh5, overhang_3prime="AATG",
                    lab_source="lab", contributor=user.username, level="0")
    b = Part.create(name=f"{tag}-term", part_type="NonCodingTerminator",
                    sequence="AATG" + "TTGGCCAATT" * 4 + oh3,
                    overhang_5prime="AATG", overhang_3prime=oh3,
                    lab_source="lab", contributor=user.username, level="0")
    return create_cassette(name=f"{tag}-L1", owner_id=user.id, parts=[a, b])


def test_a_backbone_has_no_level_for_the_browser_to_read(user):
    """
    The field the page used to trust. Nothing writes it, so it is not even
    served — and a fallback built on it is a fallback that always fires.
    """
    acceptor = _acceptor(user, "TGCC", "GGGA", "BpiI")
    assert acceptor.to_dict().get('level') in (None, '')
    assert getattr(Backbone.get_by_id(acceptor.id), 'level', None) in (None, '')


def test_a_level_2_assembly_is_bpii_without_any_level_field(user):
    """The whole bug in one assertion: no level recorded, still BpiI."""
    plasmid = assemble_plasmid(_acceptor(user, "TGCC", "GGGA", "BpiI"),
                               [_cassette(user, "TGCC", "GGGA")],
                               name="L2", owner_id=user.id)
    strategy = plasmid.metadata['moclo_strategy']

    assert plasmid.metadata['moclo_level'] == 2
    assert strategy['enzyme'] == 'BpiI'
    assert strategy['level_label'] == 'Level 1 → Level 2'
    assert strategy['moclo_level'] == 2


def test_a_level_1_assembly_is_still_bsai(user):
    """The other half: the fix must not simply flip the answer."""
    plasmid = assemble_plasmid(_acceptor(user, "GGAG", "CGCT", "BsaI"),
                               [_cassette(user, "GGAG", "CGCT")],
                               name="L1", owner_id=user.id)
    strategy = plasmid.metadata['moclo_strategy']

    assert plasmid.metadata['moclo_level'] == 1
    assert strategy['enzyme'] == 'BsaI'
    assert strategy['level_label'] == 'Level 0 → Level 1'


def test_the_assembly_page_does_not_choose_an_enzyme_for_itself():
    """
    A third copy of this rule in the browser is how it went wrong, so the page
    that renders the protocol may not pick an enzyme at all: it shows what the
    server sent. Two other places legitimately still decide, and are named
    here so the guard says which:

      - `plasmids.js` falls back for plasmids assembled before the strategy
        was recorded on them,
      - `protocol.html` is the standalone calculator, where there is no
        assembly and so no server answer to read.
    """
    source = open('app/static/js/plasmid_assembly.js', encoding='utf-8').read()

    picks_an_enzyme = re.compile(r"\?\s*'(BpiI|BsaI)'\s*:\s*'(BsaI|BpiI)'")
    offenders = [line for line in source.splitlines()
                 if picks_an_enzyme.search(line)]
    assert offenders == [], ('the assembly page decides the enzyme itself '
                             'again:\n' + '\n'.join(offenders))

    deciding_lines = [line for line in source.splitlines()
                      if 'selectedBackbone.level' in line
                      and not line.strip().startswith('*')]
    assert deciding_lines == [], ('the enzyme is being read off a field nothing '
                                  'writes:\n' + '\n'.join(deciding_lines))


def test_the_saved_reaction_does_not_reconstruct_the_level_from_the_enzyme():
    """
    The saved dashboard record carried a level derived back out of the enzyme,
    so one wrong label became wrong data at rest and a wrong reaction in the
    calculator weeks later. The level comes from the server now.
    """
    source = open('app/static/js/plasmid_assembly.js', encoding='utf-8').read()
    assert "enzyme === 'BpiI' ? '2'" not in source
    assert "enzyme === 'BsaI' ? 'Level 0" not in source
    assert 'strategy.moclo_level' in source
