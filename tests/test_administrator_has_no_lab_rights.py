"""
The suite's administrator manages accounts and access, and nothing more.

In the library an administrator is an ordinary account: their own records, what
their labs and chair groups see, and in a lab they are a member of exactly the
rights of their role there. Curating the library (the MoClo library page, marking
reference, sharing a chair group's library, the upkeep jobs, who may edit a
plasmid) is a lab admin's, for their own labs' records.

Lab A is Gardiner Lab (Plant chair group, with Smith Lab); lab B is Jones Lab
(Microbiology). lead is lab A's lab admin, jim lab B's.
"""

import sqlite3

import pytest

from app.models.backbone import Backbone
from app.models.cassette import Cassette
from app.models.final_plasmid import FinalPlasmid
from app.models.part import Part
from app.models.user import User
from app.services import library_access

GATTACA = 'GATTACA' * 12


@pytest.fixture
def suite(tmp_path, monkeypatch):
    monkeypatch.setenv('SUITE_AUTH', 'proxy')
    path = tmp_path / 'suite.db'
    monkeypatch.setenv('SUITE_DATABASE_PATH', str(path))
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE chair_groups (id TEXT PRIMARY KEY, name TEXT);
        CREATE TABLE labs (id TEXT PRIMARY KEY, name TEXT, chair_group_id TEXT);
        CREATE TABLE lab_members (username TEXT, lab_id TEXT, role TEXT, lab_admin INTEGER DEFAULT 0,
                                  PRIMARY KEY (username, lab_id));
        INSERT INTO chair_groups VALUES ('plant', 'Plant Biology'), ('microbe', 'Microbiology');
        INSERT INTO labs VALUES ('g', 'Gardiner Lab', 'plant'), ('s', 'Smith Lab', 'plant'),
                                ('j', 'Jones Lab', 'microbe');
        INSERT INTO lab_members VALUES ('ana', 'g', 'member', 0), ('lead', 'g', 'lab_lead', 1),
                                       ('zoe', 's', 'member', 0), ('tom', 'j', 'member', 0),
                                       ('jim', 'j', 'lab_lead', 1);
    """)
    conn.commit()
    conn.close()
    for name in ('ana', 'lead', 'zoe', 'tom', 'jim'):
        User.create(name, 'password123')
    User.create('boss', 'password123', is_admin=True)
    library_access._suite_cache = (None, {})
    yield path
    library_access._suite_cache = (None, {})


def join(path, lab, role='member', lab_admin=0):
    """Put the administrator in a lab."""
    conn = sqlite3.connect(path)
    conn.execute('INSERT INTO lab_members VALUES (?, ?, ?, ?)', ('boss', lab, role, lab_admin))
    conn.commit()
    conn.close()
    library_access._suite_cache = (None, {})


def who(name):
    return {'X-Suite-User': name}


def _part(name, contributor):
    return Part.create(name=name, part_type='Coding', sequence=f'AATG{GATTACA}GCTT',
                       overhang_5prime='AATG', overhang_3prime='GCTT', lab_source='x', contributor=contributor)


def _plasmid(name, owner):
    user = User.get_by_username(owner)
    backbone = Backbone.create(name=f'{name} backbone', owner_id=user.id, sequence=GATTACA * 3)
    parts = [_part(f'{name} insert {i}', owner) for i in (1, 2)]
    unit = Cassette.create(name=f'{name} unit', owner_id=user.id, part_ids=[p.id for p in parts],
                           assembled_sequence=GATTACA, level='1')
    return FinalPlasmid.create(name=name, owner_id=user.id, backbone_id=backbone.id,
                               cassette_ids=[unit.id], assembled_sequence=GATTACA * 4)


@pytest.fixture
def records(suite):
    return {
        'a_part': _part('labA CDS', 'ana'),
        'a2_part': _part('smith CDS', 'zoe'),          # lab A's chair group, another lab
        'b_part': _part('labB CDS', 'tom'),
        'a_plasmid': _plasmid('pLabA', 'ana'),
        'b_plasmid': _plasmid('pLabB', 'tom'),
    }


def _names(client, name, what='parts'):
    return {r['name'] for r in client.get(f'/api/{what}', headers=who(name)).get_json()[what]}


def _curated(client, name, what='parts'):
    r = client.get(f'/api/admin/{what}', headers=who(name))
    return r.status_code, {x['name'] for x in (r.get_json() or {}).get(what, [])}


def test_an_administrator_in_no_lab_sees_and_changes_no_labs_records(suite, records, client):
    boss = who('boss')
    a, b = records['a_part'], records['b_part']
    for part in (a, b):
        assert client.get(f'/api/parts/{part.id}', headers=boss).status_code == 403
        assert client.get(f'/api/parts/{part.id}/download/genbank', headers=boss).status_code == 403
        assert client.put(f'/api/parts/{part.id}', headers=boss, json={'name': 'mine now'}).status_code == 403
        assert client.delete(f'/api/parts/{part.id}', headers=boss).status_code == 403
    assert not {'labA CDS', 'smith CDS', 'labB CDS'} & _names(client, 'boss')
    assert not {'pLabA backbone', 'pLabB backbone'} & _names(client, 'boss', 'backbones')
    assert not {'pLabA', 'pLabB'} & _names(client, 'boss', 'plasmids')
    for plasmid in (records['a_plasmid'], records['b_plasmid']):
        assert client.get(f'/api/plasmids/{plasmid.id}', headers=boss).status_code == 403
        assert client.put(f'/api/plasmids/{plasmid.id}', headers=boss, json={'name': 'x'}).status_code == 403
        assert client.delete(f'/api/plasmids/{plasmid.id}', headers=boss).status_code == 403
    # Nor through the MoClo library page.
    for what in ('parts', 'backbones', 'plasmids'):
        assert client.get(f'/api/admin/{what}', headers=boss).status_code == 403
    assert client.put(f'/api/admin/parts/{a.id}', headers=boss, json={'name': 'x'}).status_code == 403
    assert client.delete(f'/api/admin/parts/{b.id}', headers=boss).status_code == 403
    assert client.delete(f"/api/admin/plasmids/{records['b_plasmid'].id}", headers=boss).status_code == 403
    assert client.get(f"/api/admin/plasmids/{records['a_plasmid'].id}/share", headers=boss).status_code == 403
    assert client.post('/api/admin/fix-backbones', headers=boss).status_code == 403
    assert Part.get_by_id(a.id).name == 'labA CDS' and Part.get_by_id(b.id) is not None
    assert FinalPlasmid.get_by_id(records['b_plasmid'].id) is not None


def test_an_administrator_in_lab_a_has_a_members_rights_there(suite, records, client):
    join(suite, 'g')
    boss = who('boss')
    # Lab A's chair group, as any member sees it; lab B not.
    assert {'labA CDS', 'smith CDS'} <= _names(client, 'boss') and 'labB CDS' not in _names(client, 'boss')
    assert client.get(f"/api/parts/{records['a_part'].id}", headers=boss).status_code == 200
    assert client.get(f"/api/parts/{records['b_part'].id}", headers=boss).status_code == 403
    assert 'pLabA' in _names(client, 'boss', 'plasmids') and 'pLabB' not in _names(client, 'boss', 'plasmids')
    assert client.get(f"/api/plasmids/{records['b_plasmid'].id}", headers=boss).status_code == 403
    # A member edits only their own.
    assert client.put(f"/api/parts/{records['a_part'].id}", headers=boss, json={'name': 'x'}).status_code == 403
    shown = client.get(f"/api/plasmids/{records['a_plasmid'].id}", headers=boss).get_json()
    assert shown['can_edit'] is False and shown['can_manage_access'] is False
    assert client.put(f"/api/plasmids/{records['a_plasmid'].id}", headers=boss, json={'name': 'x'}).status_code == 403
    # A member is no lab admin: no curating.
    assert client.get('/api/admin/parts', headers=boss).status_code == 403
    assert client.put('/api/library/reference', headers=boss,
                      json={'kind': 'part', 'id': records['a_part'].id, 'reference': True}).status_code == 403


def test_an_administrator_who_is_lab_admin_of_a_curates_lab_a_only(suite, records, client):
    join(suite, 'g', 'lab_lead', 1)
    status, names = _curated(client, 'boss')
    assert status == 200 and 'labA CDS' in names and not {'labB CDS', 'smith CDS'} & names
    assert client.put(f"/api/admin/parts/{records['b_part'].id}", headers=who('boss'),
                      json={'name': 'x'}).status_code == 403
    assert client.put('/api/library/reference', headers=who('boss'),
                      json={'kind': 'part', 'id': records['b_part'].id, 'reference': True}).status_code == 403
    assert client.put('/api/library/reference', headers=who('boss'),
                      json={'kind': 'part', 'id': records['a_part'].id, 'reference': True}).status_code == 200


def test_the_library_page_is_a_lab_admins_for_their_own_labs(suite, records, client):
    status, names = _curated(client, 'lead')
    assert status == 200 and 'labA CDS' in names and not {'labB CDS', 'smith CDS'} & names
    assert _curated(client, 'jim')[1] >= {'labB CDS'} and 'labA CDS' not in _curated(client, 'jim')[1]
    status, plasmids = _curated(client, 'lead', 'plasmids')
    assert status == 200 and plasmids == {'pLabA'}
    status, backbones = _curated(client, 'lead', 'backbones')
    assert status == 200 and backbones == {'pLabA backbone'}
    assert client.get('/api/admin/parts', headers=who('ana')).status_code == 403
    # Editing and deleting: their labs' only.
    a, b = records['a_part'], records['b_part']
    r = client.put(f'/api/admin/parts/{a.id}', headers=who('lead'), json={'description': 'checked'})
    assert r.status_code == 200, r.get_json()
    assert client.put(f'/api/admin/parts/{b.id}', headers=who('lead'), json={'description': 'x'}).status_code == 403
    assert client.delete(f'/api/admin/parts/{b.id}', headers=who('lead')).status_code == 403
    assert client.delete(f"/api/admin/plasmids/{records['b_plasmid'].id}", headers=who('lead')).status_code == 403
    # Transcription units stay their owner's: the page has no list of them.
    assert client.get('/api/admin/cassettes', headers=who('lead')).status_code == 404
    # Re-scanning backbones: their labs' only.
    r = client.post('/api/admin/fix-backbones', headers=who('lead'))
    assert r.status_code == 200 and r.get_json()['total'] == 1


def test_who_may_edit_a_plasmid_is_a_lab_admins_call(suite, records, client):
    plasmid = records['a_plasmid']
    share = lambda name: client.post(f'/api/admin/plasmids/{plasmid.id}/share', headers=who(name),
                                     json={'username': 'zoe'})
    assert share('boss').status_code == 403
    assert share('jim').status_code == 403
    assert share('ana').status_code == 403          # the owner, but no lab admin
    assert client.get(f'/api/plasmids/{plasmid.id}', headers=who('lead')).get_json()['can_manage_access'] is True
    assert client.get(f'/api/plasmids/{plasmid.id}', headers=who('boss')).status_code == 403
    assert client.put(f'/api/plasmids/{plasmid.id}', headers=who('zoe'), json={'name': 'z'}).status_code == 403
    assert share('lead').status_code == 200
    assert client.put(f'/api/plasmids/{plasmid.id}', headers=who('zoe'), json={'name': 'pLabA v2'}).status_code == 200


def test_records_in_no_lab_are_any_lab_admins_to_curate(suite, client):
    """The toolkit's, and on a fresh install the demo library MoClo makes as 'admin'."""
    User.create('admin', 'password123', is_admin=True)
    part = _part('DEMO thing', 'admin')
    assert 'DEMO thing' in _curated(client, 'lead')[1] and 'DEMO thing' in _curated(client, 'jim')[1]
    assert client.get('/api/admin/parts', headers=who('admin')).status_code == 403
    assert client.put('/api/library/reference', headers=who('admin'),
                      json={'kind': 'part', 'id': part.id, 'reference': True}).status_code == 403
    assert client.put('/api/library/reference', headers=who('lead'),
                      json={'kind': 'part', 'id': part.id, 'reference': True}).status_code == 200
    assert 'DEMO thing' in _names(client, 'tom')


def test_the_pages_offer_the_library_to_lab_admins_not_administrators(suite, records, client):
    page = lambda name: client.get('/admin?embed=1&tab=parts', headers=who(name)).get_data(as_text=True)
    assert 'data-tab="parts"' in page('lead') and 'not-curator-note' not in page('lead')
    assert 'data-tab="parts"' not in page('boss') and 'not-curator-note' in page('boss')
    nav = lambda name: client.get('/parts', headers=who(name)).get_data(as_text=True)
    assert '#moclo-library' in nav('lead') and '#moclo-library' not in nav('boss')
    assert 'id="fixBackbonesBtn"' in client.get('/backbones', headers=who('lead')).get_data(as_text=True)
    assert 'id="fixBackbonesBtn"' not in client.get('/backbones', headers=who('boss')).get_data(as_text=True)
