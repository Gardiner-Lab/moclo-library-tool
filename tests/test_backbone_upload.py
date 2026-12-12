"""
Telling a Level 2 acceptor from a MoClo filler on upload.

A dummy and an end-linker really are structurally like a one-slot backbone, so
the upload guards against filing one as a backbone. It did that on the fusion
overhangs alone — and a Level 2 acceptor's slot runs from the first position to
the ring close, so pAGM4673 presents TGCC/GGGA, the same pair as end-linker 7.
The commonest backbone in the kit was refused as "a MoClo filler", and the page
offers no way to override (`confirm_backbone` is an API-only escape hatch).

What the two sites cut out separates them: a filler carries 23-34 bp of fusion
sequence between them, an acceptor a dropout of hundreds to thousands of bases.
"""
import io

import pytest

from app.models.user import User
from app.services.restriction_sites import build_moclo_acceptor


def _genbank(sequence, name='acceptor'):
    locus = ''.join(c if c.isalnum() or c in '_-' else '_' for c in name)[:16]
    lines = [
        f"LOCUS       {locus:<16} {len(sequence)} bp    DNA     circular 30-NOV-2026",
        f"DEFINITION  {name}",
        "FEATURES             Location/Qualifiers",
        "     source          1..%d" % len(sequence),
        '                     /organism="synthetic DNA construct"',
        "ORIGIN",
    ]
    for i in range(0, len(sequence), 60):
        chunk = sequence[i:i + 60].lower()
        blocks = ' '.join(chunk[j:j + 10] for j in range(0, len(chunk), 10))
        lines.append(f"{i + 1:>9} {blocks}")
    lines.append("//")
    return "\n".join(lines) + "\n"


def _signed_in(client):
    User.create('alice', 'password123', is_admin=True)
    assert client.post('/api/auth/login',
                       json={'username': 'alice', 'password': 'password123'}).status_code == 200
    return client


def _post(client, sequence, name):
    return client.post(
        '/api/backbones',
        data={
            'file': (io.BytesIO(_genbank(sequence, name).encode()), 'upload.gb'),
            'name': name,
            'lab_source': 'Lab',
        },
        content_type='multipart/form-data',
    )


# A dropout big enough to be a real acceptor's, with no Type IIS site of its own.
_LACZ_LIKE = 'TGACTTAGCATTGACCATGGTACAGCATTAGCCATTGACAGTCATTAGCCATGGAT' * 8


def test_a_level_2_acceptor_with_end_linker_overhangs_is_accepted(client):
    """pAGM4673's own slot is TGCC..GGGA — the ring the end-linker closes."""
    _signed_in(client)
    seq = build_moclo_acceptor('TGCC', 'GGGA', enzyme='BpiI', stuffer=_LACZ_LIKE)

    r = _post(client, seq, 'pAGM4673-like')

    assert r.status_code == 201, r.get_data(as_text=True)[:400]


def test_an_end_linker_sized_plasmid_is_still_refused(client):
    """28 bp between the sites: a filler, whatever it is called."""
    _signed_in(client)
    seq = build_moclo_acceptor('TTAC', 'GGGA', enzyme='BpiI', stuffer='TGACTTAGCATTGACCATGGTA')

    r = _post(client, seq, 'End-linker 3 (pICH41766)')

    assert r.status_code == 409, r.get_data(as_text=True)[:300]
    assert r.get_json()['detected_role'] == 'end-linker'


def test_a_dummy_sized_plasmid_is_still_refused(client):
    """A position boundary pair around a few bases of filler."""
    _signed_in(client)
    seq = build_moclo_acceptor('GCAA', 'ACTA', enzyme='BpiI', stuffer='TGACTTAGCATTGACCATGGTA')

    r = _post(client, seq, 'Dummy position 2 (pICH54022)')

    assert r.status_code == 409, r.get_data(as_text=True)[:300]
    assert r.get_json()['detected_role'] == 'dummy'
