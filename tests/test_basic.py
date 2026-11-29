"""
Basic tests to verify the application setup.
"""

import pytest


@pytest.mark.unit
def test_app_exists(app):
    """Test that the Flask app instance is created."""
    assert app is not None


@pytest.mark.unit
def test_app_is_testing(app):
    """Test that the app is in testing mode."""
    assert app.config['TESTING'] is True


@pytest.mark.unit
def test_index_route(client):
    """Test the index route redirects to login when not authenticated."""
    response = client.get('/')
    assert response.status_code == 302
    assert '/login' in response.location


@pytest.mark.unit
def test_health_route(client):
    """Test the health check route."""
    response = client.get('/health')
    assert response.status_code == 200
    data = response.get_json()
    assert data['status'] == 'healthy'


def test_the_about_and_help_pages_are_there_and_point_at_each_other(client):
    for path, heading in (('/about', 'MoClo Library Tool'), ('/help', 'How to use the MoClo Library Tool')):
        r = client.get(path)
        assert r.status_code == 200, path
        assert heading in r.get_data(as_text=True)
    assert '/help' in client.get('/about').get_data(as_text=True)
    assert '/about' in client.get('/help').get_data(as_text=True)


def test_the_cassette_card_never_clips_its_buttons():
    """
    A fourth export button (SnapGene) once pushed SVG and delete out of the card, which clips
    what overflows it. The card now stacks: opening it on one row, the downloads on another that
    wraps. Nothing in either row may be squeezed out of sight.
    """
    from pathlib import Path
    css = Path('app/templates/cassettes.html').read_text()

    actions = css.split('.cassette-actions {', 1)[1].split('}', 1)[0]
    assert 'flex-direction: column' in actions,         'the card stacks its rows, so one row cannot push another out of the card'

    downloads = css.split('.cassette-downloads {', 1)[1].split('}', 1)[0]
    assert 'flex-wrap: wrap' in downloads,         'the download buttons must wrap onto another line rather than overflow'

    # Deleting must keep its size whatever else is on the row.
    delete = css.split('.btn-delete {', 1)[1].split('}', 1)[0]
    assert 'flex: 0 0 auto' in delete, 'delete must not be squeezed to nothing'

    detail = css.split('.detail-actions {', 1)[1].split('}', 1)[0]
    assert 'flex-wrap: wrap' in detail, 'the detail buttons must wrap onto another line'


def test_a_cassette_card_leads_with_opening_it_not_with_downloads():
    """
    Four filled green download buttons used to outweigh the cassette itself, and there was no
    visible way to open one: only the picture was clickable. Opening is the main action now.
    """
    from pathlib import Path
    js = Path('app/static/js/cassettes.js').read_text()
    card = js.split('const actions = document.createElement', 1)[1].split('card.appendChild(header)', 1)[0]

    assert 'showCassetteDetail' in card, 'the card needs a visible way to open the cassette'
    assert 'btn-primary' in card, 'opening it is the main action on the card'
    # The downloads are there, but not as primary buttons.
    for fmt in ('fasta', 'genbank', 'snapgene', 'svg'):
        assert f"'{fmt}'" in card, f'{fmt} download is missing from the card'
    assert card.count('btn-primary') == 1, 'only opening the cassette is a primary action'


def test_every_page_reaches_the_suite_and_its_other_tools():
    """The bar must carry the tool switcher, so every tool reaches every other one."""
    from pathlib import Path
    html = Path('app/templates/base.html').read_text()
    assert 'trellis/modules.js' in html, 'the other tools are not linked from the bar'


def test_a_reaction_the_dna_overruns_is_refused_not_served():
    """
    `tooSmall` only catches a positive sliver (`v > EPS`), so a water volume of zero or less
    slipped past it: a mix whose DNA filled or overran the whole reaction was reported as fine.
    The Protocol page then printed a negative water line in the recipe, with a Total that did
    not add up. The guard must not lean on `tooSmall` alone.
    """
    from pathlib import Path
    js = Path('app/static/js/reaction_volumes.js').read_text(encoding='utf-8')
    water = js.split('const water = totalVolume', 1)[1].split('}', 1)[0]
    assert 'water <= EPS' in water, 'zero or negative water must be caught; tooSmall() cannot see it'


def test_the_volume_checker_agrees_with_what_it_advises():
    """
    Run the real module: a reaction the DNA overruns must be refused, the volume it advises
    instead must actually work, and an ordinary reaction must still pass.

    Needs node, which the container image does not carry, so this skips there.
    """
    import json
    import shutil
    import subprocess
    import pytest
    node = shutil.which('node')
    if not node:
        pytest.skip('node is not installed; the source guard is checked by the test above')

    script = """
    const RV = require('./app/static/js/reaction_volumes.js');
    const mix = (T, dnaVol) => ({
        totalVolume: T,
        reagents: [{name:'buffer',volume:0.1*T},{name:'ATP',volume:0.01*T},
                   {name:'enzyme',volume:0.05*T},{name:'ligase',volume:0.05*T}],
        dna: [{name:'A', volume: dnaVol, ng: 50, conc: 50/dnaVol}],
        fixedTotal: 0.21*T, dnaTotal: dnaVol,
    });
    const over = RV.checkReaction(mix(20, 25));
    const advised = RV.checkReaction(mix(over.minTotal, 25));
    const ordinary = RV.checkReaction(mix(20, 4));
    console.log(JSON.stringify({
        overOk: over.ok, overWater: over.water, advisedTotal: over.minTotal,
        advisedOk: advised.ok, ordinaryOk: ordinary.ok,
    }));
    """
    out = subprocess.run([node, '-e', script], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    r = json.loads(out.stdout)

    assert r['overWater'] < 0, 'the test case must be one the DNA overruns'
    assert r['overOk'] is False, 'a mix that cannot be made must not be reported as fine'
    assert r['advisedOk'] is True, 'the volume it advises must actually work'
    assert r['ordinaryOk'] is True, 'an ordinary reaction must still pass'



def test_a_backbones_slots_are_shown_from_the_shape_the_scanner_really_returns():
    """
    The backbone detail view read slot.position and slot.strand and printed
    "BpiI Position: undefined undefined" on screen. Each entry is a SLOT -- a pair of cut
    sites with the insert between them -- so there is no single position or strand on it;
    the two positions live under site_5prime/site_3prime.

    Pins both halves: the scanner's real shape, and that the view reads that shape.
    """
    from pathlib import Path
    from app.services.restriction_sites import build_moclo_acceptor, compute_slot_overhangs

    # The real builder, so the fixture is an acceptor the scanner genuinely recognises
    # (a hand-written pair is easy to get the wrong way round and then scans as nothing).
    slots = compute_slot_overhangs(build_moclo_acceptor('GGAG', 'CGCT', enzyme='BpiI'))
    assert slots, 'the fixture must actually scan as an acceptor'

    for slot in slots:
        assert 'position' not in slot and 'strand' not in slot, (
            'a slot has no single position or strand; the view must not read one')
        for end in ('site_5prime', 'site_3prime'):
            assert end in slot, f'{end} is where the view gets a cut position'
            assert slot[end].get('position') is not None
        assert slot.get('expected_overhang_5prime') and slot.get('expected_overhang_3prime')
        assert slot.get('insertion_start') is not None and slot.get('insertion_end') is not None

    # The view must read the nested sites, not the fields that do not exist.
    js = Path('app/static/js/backbones.js').read_text(encoding='utf-8')
    block = js.split('Cassette Slots (', 1)[1].split('</div>\n            </div>', 1)[0]
    assert 'site_5prime' in block and 'site_3prime' in block
    for gone in ('${site.position}', '${site.strand}', '${site.enzyme}'):
        assert gone not in js, f'{gone} is never filled in by the scanner'


def test_what_people_write_is_never_put_into_the_page_as_markup():
    """
    Names, descriptions and comments were interpolated straight into innerHTML, so a part
    whose description held a tag had that tag become part of everyone's page. Parts are
    shared between labs, so whoever wrote it chose what ran for everybody who looked.

    Looks for a bare property (${part.name}) on a line that builds markup and calls no
    escaping function. A value passed through escapeHtml(), esc() or the like is fine, and
    so is one assigned to textContent.
    """
    from pathlib import Path
    import re

    written = re.compile(r'\b(name|description|comments|lab_source|contributor|label|title)\b')
    bare_property = re.compile(r'^[A-Za-z_$][\w$]*(\.[A-Za-z_$][\w$]*)+$')
    escapes = re.compile(r'\b\w*[Ee]scape\w*\(|\besc\(')
    offenders = []
    for js in sorted(Path('app/static/js').glob('*.js')):
        for n, line in enumerate(js.read_text(encoding='utf-8').splitlines(), 1):
            if '<' not in line or 'textContent' in line:
                continue
            if escapes.search(line):
                continue                      # the line escapes something; trust it
            for hole in re.findall(r'\$\{([^{}]*)\}', line):
                hole = hole.strip()
                if bare_property.match(hole) and written.search(hole):
                    offenders.append('%s:%d: ${%s}' % (js.name, n, hole))

    assert not offenders, 'written-in text reaching innerHTML unescaped:\n  ' + '\n  '.join(offenders)


def test_a_name_with_an_apostrophe_is_never_pasted_into_a_handler():
    """
    The card buttons built their handler as onclick="deletePlasmid('${escapeHtml(name)}')".
    escapeHtml turns an apostrophe into &#39;, and the browser decodes an attribute BEFORE
    parsing the script in it -- so "Mary's construct" closed the string early and broke its
    own buttons, and a crafted name ran in a script context instead of a text one.

    The id and name now travel on the card via dataset and a delegated listener reads them,
    so nothing user-written is ever parsed as code.

    Scope: this guards WRITTEN-IN text, which is what could carry an apostrophe or a quote.
    Handlers that interpolate a server-generated id still exist elsewhere in these files
    (see the detail modals); they are the same shape but cannot hold either, so they are not
    what this pins.
    """
    from pathlib import Path
    import re

    # An interpolation inside a JS string literal inside an on*="" attribute...
    pasted = re.compile(r"""on[a-z]+\s*=\s*"[^"]*'\$\{([^{}]*)\}""")
    # ...where what is interpolated is something a person typed.
    written = re.compile(r'\b(name|description|comments|label|title|lab_source|contributor|username)\b')
    offenders = []
    for js in sorted(Path('app/static/js').glob('*.js')):
        if js.name == 'notebook.js':
            continue          # builds whole calls deliberately, from its own literals
        for n, line in enumerate(js.read_text(encoding='utf-8').splitlines(), 1):
            for hole in pasted.findall(line):
                if written.search(hole):
                    offenders.append(f'{js.name}:{n}: ${{{hole.strip()}}}')

    assert not offenders, (
        'a value is pasted into an event attribute as a JS string literal:\n  '
        + '\n  '.join(offenders))

    # The two card renderers must hand their buttons data and delegate.
    for name, kind in (('plasmids.js', 'plasmid'), ('backbones.js', 'backbone')):
        src = Path('app/static/js') / name
        text = src.read_text(encoding='utf-8')
        assert f'card.dataset.{kind}Name' in text, f'{name} must carry the name as data'
        assert "closest('[data-action]')" in text, f'{name} must delegate its card buttons'
        assert 'addEventListener(\'click\'' in text


def test_every_page_has_escapeHtml_available():
    """
    assembly.js had none of its own, so a call there would have thrown. main.js is loaded on
    every page before the page's own script, so the shared one is always reachable.
    """
    from pathlib import Path
    base = Path('app/templates/base.html').read_text(encoding='utf-8')
    main_at = base.index('js/main.js')
    assert main_at < base.index('block extra_js'), 'main.js must load before each page\'s script'
    assert 'function escapeHtml' in Path('app/static/js/main.js').read_text(encoding='utf-8')
