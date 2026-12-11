"""
The MoClo library page's API, and (outside the suite) its accounts.

Two kinds of thing live here, kept apart:

* Accounts (/users): creating and deleting them, setting passwords, making
  someone an administrator. The administrator's, and only theirs; inside the
  suite they are managed on its dashboard instead. These routes show accounts
  only (username, administrator or not, when made), nothing of anyone's work.

* Curating the library (/parts, /backbones, /plasmids and their sharing, and the
  upkeep jobs): a lab admin's, for the records of their own labs' members, and
  (any lab admin) for records whose owner is in no lab, such as the toolkit's.
  Being the suite's administrator grants none of it: inside the suite an
  administrator is an ordinary account in the library. Outside the suite (or in
  one without labs) there are no lab admins, and the administrator does it, as
  before. See library_access.curates() and manages().

Transcription units (cassettes) are their owner's alone and are not listed here.
"""

from flask import Blueprint, jsonify, request
from app.models.user import User
from app.models.part import Part
from app.models.backbone import Backbone
from app.models.final_plasmid import FinalPlasmid
from app.services import library_access
from app.services.authorization import require_auth
from app.models.database import get_connection
import json

admin_bp = Blueprint('admin', __name__)


@admin_bp.before_request
def accounts_are_the_suites():
    """Inside the lab suite, accounts are managed on its dashboard, not here."""
    from app.services import suite_auth
    if suite_auth.enabled() and request.path.startswith('/api/admin/users'):
        return jsonify({'error': 'Accounts are managed on the lab tools dashboard',
                        'dashboard_url': suite_auth.dashboard_url('users')}), 403


def require_admin(f):
    """Decorator that requires the authenticated user to be an admin."""
    from functools import wraps

    @wraps(f)
    @require_auth
    def decorated(user, *args, **kwargs):
        if not user.is_admin:
            return jsonify({'error': 'Admin privileges required'}), 403
        return f(user, *args, **kwargs)

    return decorated


def require_curator(f):
    """Decorator: the caller curates the library (a lab admin; outside the suite, the administrator)."""
    from functools import wraps

    @wraps(f)
    @require_auth
    def decorated(user, *args, **kwargs):
        if not library_access.curates(user):
            return jsonify({'error': 'Only a lab admin curates the MoClo library'}), 403
        return f(user, *args, **kwargs)

    return decorated


NOT_YOUR_LAB = "This belongs to a lab you are not the lab admin of"


def _not_yours():
    return jsonify({'error': NOT_YOUR_LAB}), 403


# ── Users ──────────────────────────────────────────────────────────────────

@admin_bp.route('/users', methods=['GET'])
@require_admin
def list_users(user):
    users = User.get_all()
    return jsonify({'users': [u.to_dict() for u in users], 'count': len(users)}), 200


@admin_bp.route('/users', methods=['POST'])
@require_admin
def create_user(user):
    data = request.get_json(silent=True) or {}
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()
    is_admin = bool(data.get('is_admin', False))

    if not username or not password:
        return jsonify({'error': 'username and password are required'}), 400

    try:
        new_user = User.create(username, password, is_admin=is_admin)
        return jsonify({'user': new_user.to_dict(), 'message': 'User created'}), 201
    except ValueError as e:
        return jsonify({'error': str(e)}), 409


@admin_bp.route('/users/<user_id>', methods=['PUT'])
@require_admin
def update_user(user, user_id):
    target = User.get_by_id(user_id)
    if not target:
        return jsonify({'error': 'User not found'}), 404

    data = request.get_json(silent=True) or {}
    username = data.get('username')
    password = data.get('password')
    is_admin = data.get('is_admin')

    try:
        target.update(
            username=username,
            password=password if password else None,
            is_admin=bool(is_admin) if is_admin is not None else None
        )
        return jsonify({'user': target.to_dict(), 'message': 'User updated'}), 200
    except ValueError as e:
        return jsonify({'error': str(e)}), 409


@admin_bp.route('/users/<user_id>', methods=['DELETE'])
@require_admin
def delete_user(user, user_id):
    if user_id == user.id:
        return jsonify({'error': 'Cannot delete your own account'}), 400

    target = User.get_by_id(user_id)
    if not target:
        return jsonify({'error': 'User not found'}), 404

    target.delete()
    return jsonify({'message': 'User deleted'}), 200


# ── Parts ──────────────────────────────────────────────────────────────────

@admin_bp.route('/parts', methods=['GET'])
@require_curator
def list_parts(user):
    curator = library_access.Curator(user)
    parts = [p for p in Part.get_all() if curator.manages(p.contributor)]
    refs = library_access.reference_ids('part')
    return jsonify({'parts': [dict(p.to_dict(), reference=(p.contributor == library_access.SYSTEM or p.id in refs))
                              for p in parts], 'count': len(parts)}), 200


@admin_bp.route('/parts/<part_id>', methods=['PUT'])
@require_curator
def update_part(user, part_id):
    part = Part.get_by_id(part_id)
    if not part:
        return jsonify({'error': 'Part not found'}), 404
    if not library_access.manages(user, part.contributor):
        return _not_yours()

    data = request.get_json(silent=True) or {}
    try:
        part.update(
            name=data.get('name'),
            part_type=data.get('part_type'),
            sequence=data.get('sequence'),
            overhang_5prime=data.get('overhang_5prime'),
            overhang_3prime=data.get('overhang_3prime'),
            lab_source=data.get('lab_source'),
            description=data.get('description'),
            plasmid_id=data.get('plasmid_id'),
            location_80=data.get('location_80'),
            location_96_plate=data.get('location_96_plate'),
            antibiotic=data.get('antibiotic'),
            level=data.get('level'),
            unit=data.get('unit'),
            donor_organism=data.get('donor_organism'),
            reference=data.get('reference'),
            host_strain=data.get('host_strain'),
            sequenced=data.get('sequenced'),
            comments=data.get('comments'),
            ori_ecoli=data.get('ori_ecoli'),
            ori_agro=data.get('ori_agro'),
            primer_for_seq=data.get('primer_for_seq'),
        )
        return jsonify({'part': part.to_dict(), 'message': 'Part updated'}), 200
    except ValueError as e:
        return jsonify({'error': str(e)}), 400


@admin_bp.route('/parts/<part_id>', methods=['DELETE'])
@require_curator
def delete_part(user, part_id):
    part = Part.get_by_id(part_id)
    if not part:
        return jsonify({'error': 'Part not found'}), 404
    if not library_access.manages(user, part.contributor):
        return _not_yours()

    part.delete()
    return jsonify({'message': 'Part deleted'}), 200


# ── Backbones ──────────────────────────────────────────────────────────────

@admin_bp.route('/backbones', methods=['GET'])
@require_curator
def list_backbones(user):
    curator = library_access.Curator(user)
    backbones = [b for b in Backbone.get_all() if curator.manages(b.owner_id)]
    viewer = library_access.Viewer(None)
    return jsonify({'backbones': [dict(b.to_dict(), reference=viewer.is_reference('backbone', b.id, b.owner_id))
                                  for b in backbones], 'count': len(backbones)}), 200


@admin_bp.route('/backbones/<backbone_id>', methods=['PUT'])
@require_curator
def update_backbone(user, backbone_id):
    backbone = Backbone.get_by_id(backbone_id)
    if not backbone:
        return jsonify({'error': 'Backbone not found'}), 404
    if not library_access.manages(user, backbone.owner_id):
        return _not_yours()

    data = request.get_json(silent=True) or {}
    conn = get_connection()
    cursor = conn.cursor()

    fields = ['name', 'description', 'contributor', 'lab_source', 'donor_organism',
              'antibiotic', 'level', 'location_80', 'location_96_plate',
              'ori_ecoli', 'ori_agro', 'reference', 'comments']

    updates = {f: data[f] for f in fields if f in data}
    if not updates:
        conn.close()
        return jsonify({'error': 'No fields to update'}), 400

    set_clause = ', '.join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [backbone_id]
    cursor.execute(f"UPDATE backbones SET {set_clause} WHERE id = ?", values)
    conn.commit()
    conn.close()

    # Refresh
    backbone = Backbone.get_by_id(backbone_id)
    return jsonify({'backbone': backbone.to_dict(), 'message': 'Backbone updated'}), 200


@admin_bp.route('/backbones/<backbone_id>', methods=['DELETE'])
@require_curator
def delete_backbone(user, backbone_id):
    backbone = Backbone.get_by_id(backbone_id)
    if not backbone:
        return jsonify({'error': 'Backbone not found'}), 404
    if not library_access.manages(user, backbone.owner_id):
        return _not_yours()

    backbone.delete()
    return jsonify({'message': 'Backbone deleted'}), 200


# ── Plasmids ───────────────────────────────────────────────────────────────

@admin_bp.route('/plasmids', methods=['GET'])
@require_curator
def list_plasmids(user):
    curator = library_access.Curator(user)
    plasmids = [p for p in FinalPlasmid.get_all() if curator.manages(p.owner_id)]
    return jsonify({'plasmids': [p.to_dict() for p in plasmids], 'count': len(plasmids)}), 200


@admin_bp.route('/plasmids/<plasmid_id>', methods=['DELETE'])
@require_curator
def delete_plasmid(user, plasmid_id):
    plasmid = FinalPlasmid.get_by_id(plasmid_id)
    if not plasmid:
        return jsonify({'error': 'Plasmid not found'}), 404
    if not library_access.manages(user, plasmid.owner_id):
        return _not_yours()

    plasmid.delete()
    return jsonify({'message': 'Plasmid deleted'}), 200


# ── Plasmid sharing (lab-admin-managed access list) ─────────────────────────
#
# A lab admin of the owner's lab grants specific users edit access to a
# plasmid's metadata. The share
# list lives on the plasmid as metadata['shared_with'] (a list of user IDs), so
# no schema change is needed — FinalPlasmid.update() already persists metadata.


def _shared_ids(plasmid):
    """Current shared user-id list on a plasmid (never None)."""
    shared = (plasmid.metadata or {}).get('shared_with') or []
    if isinstance(shared, str):
        shared = [shared]
    return [str(uid) for uid in shared] if isinstance(shared, list) else []


def _share_payload(plasmid):
    """Serialize the share list with resolvable usernames for the UI."""
    users = []
    for uid in _shared_ids(plasmid):
        u = User.get_by_id(uid)
        users.append({
            'id': uid,
            'username': u.username if u else '(unknown user)',
            'exists': u is not None,
        })
    owner = User.get_by_id(plasmid.owner_id)
    return {
        'plasmid_id': plasmid.id,
        'plasmid_name': plasmid.name,
        'owner_id': plasmid.owner_id,
        'owner_username': owner.username if owner else '(unknown)',
        'shared_with': users,
    }


def _persist_shared(plasmid, ids):
    """Write a de-duplicated share-id list back onto the plasmid metadata."""
    md = dict(plasmid.metadata or {})
    # Preserve insertion order while removing duplicates.
    seen, ordered = set(), []
    for uid in ids:
        if uid not in seen:
            seen.add(uid)
            ordered.append(uid)
    md['shared_with'] = ordered
    plasmid.metadata = md
    plasmid.update()


@admin_bp.route('/plasmids/<plasmid_id>/share', methods=['GET'])
@require_curator
def list_plasmid_shares(user, plasmid_id):
    plasmid = FinalPlasmid.get_by_id(plasmid_id)
    if not plasmid:
        return jsonify({'error': 'Plasmid not found'}), 404
    if not library_access.manages(user, plasmid.owner_id):
        return _not_yours()
    return jsonify(_share_payload(plasmid)), 200


@admin_bp.route('/plasmids/<plasmid_id>/share', methods=['POST'])
@require_curator
def add_plasmid_share(user, plasmid_id):
    plasmid = FinalPlasmid.get_by_id(plasmid_id)
    if not plasmid:
        return jsonify({'error': 'Plasmid not found'}), 404
    if not library_access.manages(user, plasmid.owner_id):
        return _not_yours()

    data = request.get_json(silent=True) or {}
    # Accept a user id or a username.
    target = None
    uid = (data.get('user_id') or '').strip()
    uname = (data.get('username') or '').strip()
    if uid:
        target = User.get_by_id(uid)
    elif uname:
        target = User.get_by_username(uname)
    if target is None:
        return jsonify({'error': 'User not found',
                        'message': 'Provide an existing user_id or username'}), 404

    if target.id == plasmid.owner_id:
        return jsonify({'error': 'The owner already has full access'}), 400

    ids = _shared_ids(plasmid)
    if target.id in ids:
        return jsonify({'message': 'User already has access',
                        **_share_payload(plasmid)}), 200
    ids.append(target.id)
    _persist_shared(plasmid, ids)
    return jsonify({'message': f'Shared with {target.username}',
                    **_share_payload(plasmid)}), 200


@admin_bp.route('/plasmids/<plasmid_id>/share/<target_user_id>', methods=['DELETE'])
@require_curator
def remove_plasmid_share(user, plasmid_id, target_user_id):
    plasmid = FinalPlasmid.get_by_id(plasmid_id)
    if not plasmid:
        return jsonify({'error': 'Plasmid not found'}), 404
    if not library_access.manages(user, plasmid.owner_id):
        return _not_yours()

    ids = _shared_ids(plasmid)
    if target_user_id not in ids:
        return jsonify({'error': 'User is not on the share list'}), 404
    ids = [uid for uid in ids if uid != target_user_id]
    _persist_shared(plasmid, ids)
    return jsonify({'message': 'Access removed', **_share_payload(plasmid)}), 200


# ── Legacy backbone fix endpoint ───────────────────────────────────────────

@admin_bp.route('/fix-backbones', methods=['POST'])
@require_curator
def fix_backbones(user):
    from app.services.restriction_sites import find_moclo_sites, identify_cassette_slots

    curator = library_access.Curator(user)
    backbones = [b for b in Backbone.get_all() if curator.manages(b.owner_id)]
    if not backbones:
        return jsonify({'message': 'No backbones found', 'total': 0, 'updated': 0, 'failed': 0, 'details': []}), 200

    updated_count = 0
    failed_count = 0
    details = []

    for backbone in backbones:
        try:
            # Determine enzyme: use stored value, or auto-detect
            enzyme = 'BsaI'
            if backbone.restriction_sites and len(backbone.restriction_sites) > 0:
                enzyme = backbone.restriction_sites[0].get('enzyme', 'BsaI')
            else:
                # Auto-detect from sequence
                bsai_sites = find_moclo_sites(backbone.sequence, 'BsaI')
                bpii_sites = find_moclo_sites(backbone.sequence, 'BpiI')
                if len(bpii_sites) >= 2 and len(bsai_sites) < 2:
                    enzyme = 'BpiI'

            sites = find_moclo_sites(backbone.sequence, enzyme)
            if not sites:
                failed_count += 1
                details.append({'name': backbone.name, 'status': 'failed', 'reason': 'No restriction sites found'})
                continue

            slots = identify_cassette_slots(sites)
            if not slots:
                failed_count += 1
                details.append({'name': backbone.name, 'status': 'failed', 'reason': 'No valid cassette slots found'})
                continue

            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute('UPDATE backbones SET restriction_sites = ? WHERE id = ?',
                           (json.dumps(sites), backbone.id))
            conn.commit()
            conn.close()

            updated_count += 1
            details.append({
                'name': backbone.name,
                'status': 'updated',
                'sites_count': len(sites),
                'slots_count': len(slots),
            })
        except Exception as e:
            failed_count += 1
            details.append({'name': backbone.name, 'status': 'error', 'reason': str(e)})

    return jsonify({
        'message': f'Processed {len(backbones)} backbones',
        'total': len(backbones),
        'updated': updated_count,
        'failed': failed_count,
        'details': details
    }), 200


@admin_bp.route('/version', methods=['GET'])
@require_auth
def get_version(user):
    """Get current app version."""
    from app.main import APP_VERSION
    return jsonify({'version': APP_VERSION}), 200


@admin_bp.route('/check-update', methods=['GET'])
@require_auth
def check_update(user):
    """
    Check if a newer version is available on GitHub Container Registry.
    Compares current APP_VERSION against latest GitHub release tag.
    """
    import urllib.request
    import json as _json
    from app.main import APP_VERSION
    
    try:
        # Query GitHub API for latest release
        url = 'https://api.github.com/repos/Gardiner-Lab/moclo-library-tool/tags?per_page=5'
        req = urllib.request.Request(url, headers={'User-Agent': 'MoClo-Library-Tool'})
        
        with urllib.request.urlopen(req, timeout=10) as response:
            tags = _json.loads(response.read().decode())
        
        import re as _re

        def parse_version(v):
            m = _re.match(r'v?(\d+)\.(\d+)\.(\d+)', str(v or ''))
            return tuple(int(x) for x in m.groups()) if m else None

        # Keep only well-formed semver tags and pick the true maximum.
        semver_tags = [t['name'] for t in tags if parse_version(t.get('name'))]
        semver_tags.sort(key=parse_version)
        latest_tag = semver_tags[-1].lstrip('v') if semver_tags else None

        current = parse_version(APP_VERSION)
        latest = parse_version(latest_tag)

        if not latest or not current:
            return jsonify({
                'current_version': APP_VERSION,
                'latest_version': latest_tag,
                'update_available': False,
                'message': 'Could not determine latest version'
            }), 200

        update_available = latest > current

        repo = 'Gardiner-Lab/moclo-library-tool'
        return jsonify({
            'current_version': APP_VERSION,
            'latest_version': latest_tag,
            'update_available': update_available,
            'ahead_of_release': current > latest,
            'release_notes': f'https://github.com/{repo}/releases/tag/v{latest_tag}',
            'message': (f'Update available: v{latest_tag}' if update_available
                        else ('Running a newer build than the latest release'
                              if current > latest else 'You are up to date')),
            # One-shot manual update on the host (backup + health gate + auto-rollback):
            'manual_command': './update-prod.sh',
            # Hands-off automatic updates: run once, then the container keeps itself current.
            'auto_update_command': (
                'docker compose -f docker-compose.prod.yml '
                '-f docker-compose.watchtower.yml up -d'
            ),
            'update_instructions': (
                'On the host machine run:  ./update-prod.sh\n'
                '(backs up the databases, pulls the new image, health-checks, '
                'and rolls back automatically if the new version is unhealthy)'
            ) if update_available else None
        }), 200
        
    except Exception as e:
        return jsonify({
            'current_version': APP_VERSION,
            'latest_version': None,
            'update_available': False,
            'message': f'Could not check for updates: {str(e)}'
        }), 200


# ── Update Part Descriptions from Features ─────────────────────────────────

@admin_bp.route('/update-descriptions', methods=['POST'])
@require_curator
def update_part_descriptions(user):
    """
    Update the descriptions of the parts this lab admin curates, using their
    stored .gb feature labels.
    
    Replaces generic descriptions (like "synthetic circular DNA") with
    meaningful feature labels extracted from the GenBank file.
    """
    import json
    from app.models.parts_database import get_parts_database
    
    try:
        curator = library_access.Curator(user)
        parts = [p for p in Part.get_all() if curator.manages(p.contributor)]
        
        skip_labels = {'source', 'ori', 'ORI', 'pMB1', 'pBR322ori-F', 'pBRforEco', 'G to A', 'SmR', 'AmpR'}
        interesting_types = {'CDS', 'gene', 'promoter', 'terminator', 'misc_feature', 'regulatory', 'sig_peptide', 'transit_peptide'}
        
        updated = 0
        skipped = 0
        details = []
        
        db = get_parts_database()
        
        for part in parts:
            if not part.features or len(part.features) == 0:
                skipped += 1
                continue
            
            # Build description from feature labels
            labels = []
            seen = set()
            for f in part.features:
                label = f.get('label', '')
                ftype = f.get('type', '')
                if not label or ftype not in interesting_types:
                    continue
                if label in skip_labels or '4bp overhang' in label:
                    continue
                if label not in seen:
                    seen.add(label)
                    labels.append(label)
            
            if not labels:
                skipped += 1
                continue
            
            new_description = ', '.join(labels)
            
            # Update in database
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "UPDATE parts SET description = ? WHERE id = ?",
                    (new_description, part.id)
                )
                conn.commit()
            
            updated += 1
            details.append({
                'name': part.name,
                'description': new_description
            })
        
        return jsonify({
            'status': 'complete',
            'updated': updated,
            'skipped': skipped,
            'details': details[:50]
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': str(e)
        }), 500


@admin_bp.route('/reparse-parts', methods=['POST'])
@require_curator
def reparse_parts_from_genbank(user):
    """
    Batch re-upload .gb files to update existing parts with features and descriptions.
    
    Accepts multipart/form-data with multiple .gb files.
    Matches each file to an existing part by name (record ID), among the parts
    this lab admin curates; another lab's part of that name is left alone.
    Updates the part's features and description from the .gb annotations.
    
    Form Data:
        files: One or more .gb files
    """
    from app.services.part_genbank_parser_v2 import _extract_part_features, PartGenBankError
    from Bio import SeqIO
    from io import StringIO
    import json as json_module
    from app.models.parts_database import get_parts_database
    
    if not request.files:
        return jsonify({'error': 'No files provided'}), 400
    
    files = request.files.getlist('files')
    if not files:
        # Try alternate field name
        files = request.files.getlist('file')
    
    if not files:
        return jsonify({'error': 'No files provided'}), 400
    
    results = {
        'updated': 0,
        'not_found': 0,
        'errors': 0,
        'details': []
    }
    
    skip_labels = {'source', 'ori', 'ORI', 'pMB1', 'pBR322ori-F', 'pBRforEco', 'G to A', 'SmR', 'AmpR'}
    interesting_types = {'CDS', 'gene', 'promoter', 'terminator', 'misc_feature', 'regulatory', 'sig_peptide', 'transit_peptide'}
    
    db = get_parts_database()
    curator = library_access.Curator(user)
    
    from app.services.file_formats import uploaded_genbank
    for file in files:
        filename = file.filename or ''
        try:
            # GenBank, or SnapGene converted to it
            content = uploaded_genbank(file)
            handle = StringIO(content)
            record = SeqIO.read(handle, "genbank")
            
            part_name = record.id or record.name
            
            # Extract features
            features = _extract_part_features(record)
            
            # Build description from feature labels
            labels = []
            seen = set()
            for f in features:
                label = f.get('label', '')
                ftype = f.get('type', '')
                if not label or ftype not in interesting_types:
                    continue
                if label in skip_labels or '4bp overhang' in label:
                    continue
                if label not in seen:
                    seen.add(label)
                    labels.append(label)
            
            new_description = ', '.join(labels) if labels else record.description
            
            # Find existing part by name
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT id, contributor FROM parts WHERE name = ?", (part_name,))
                ids = [r[0] for r in cursor.fetchall() if curator.manages(r[1])]
                
                if ids:
                    # Update features and description
                    cursor.executemany(
                        "UPDATE parts SET features = ?, description = ? WHERE id = ?",
                        [(json_module.dumps(features), new_description, i) for i in ids]
                    )
                    conn.commit()
                    results['updated'] += 1
                    results['details'].append({
                        'name': part_name,
                        'status': 'updated',
                        'description': new_description,
                        'feature_count': len(features)
                    })
                else:
                    results['not_found'] += 1
                    results['details'].append({
                        'name': part_name,
                        'status': 'not_found',
                        'file': filename
                    })
        except Exception as e:
            results['errors'] += 1
            results['details'].append({
                'file': filename,
                'status': 'error',
                'reason': str(e)
            })
    
    return jsonify(results), 200


@admin_bp.route('/fetch-genbank-features', methods=['POST'])
@require_curator
def fetch_genbank_features(user):
    """
    Fetch original .gb files from the GitHub MoClo registry for Addgene parts,
    extract features, and update the parts in the database.
    
    Looks up parts matching MoClo naming patterns (pICSL, pICH, pAGM, pAGT)
    and fetches their GenBank files from:
    https://github.com/althonos/moclo/tree/master/moclo-plant/registry/plant/
    """
    try:
        import re
        import urllib.request
        import urllib.error
        import json as json_module
        from io import StringIO
        from Bio import SeqIO
        from app.services.part_genbank_parser_v2 import _extract_part_features
        from app.models.parts_database import get_parts_database
    except ImportError as e:
        return jsonify({'error': f'Missing dependency: {str(e)}'}), 500
    
    GITHUB_BASE = "https://raw.githubusercontent.com/althonos/moclo/master/moclo-plant/registry/plant"
    MOCLO_PATTERN = re.compile(r'^p(I(CSL|CH)|AGM|AGT)\d+$', re.IGNORECASE)
    
    skip_labels = {'source', 'ori', 'ORI', 'pMB1', 'pBR322ori-F', 'pBRforEco', 'G to A', 'SmR', 'AmpR'}
    interesting_types = {'CDS', 'gene', 'promoter', 'terminator', 'misc_feature', 'regulatory', 'sig_peptide', 'transit_peptide'}
    
    # The Addgene parts this lab admin curates
    curator = library_access.Curator(user)
    parts = [p for p in Part.get_all() if curator.manages(p.contributor)]
    addgene_parts = [p for p in parts if MOCLO_PATTERN.match(p.name)]
    
    results = {
        'total': len(addgene_parts),
        'updated': 0,
        'not_found': 0,
        'errors': 0,
        'details': []
    }
    
    db = get_parts_database()
    
    for part in addgene_parts:
        url = f"{GITHUB_BASE}/{part.name}.gb"
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'MoClo-Library-Tool/1.0'})
            with urllib.request.urlopen(req, timeout=10) as response:
                content = response.read().decode('utf-8')
            
            # Parse the GenBank file
            handle = StringIO(content)
            record = SeqIO.read(handle, "genbank")
            
            # Extract features
            features = _extract_part_features(record)
            
            # Build description from feature labels
            labels = []
            seen = set()
            for f in features:
                label = f.get('label', '')
                ftype = f.get('type', '')
                if not label or ftype not in interesting_types:
                    continue
                if label in skip_labels or '4bp overhang' in label:
                    continue
                if label not in seen:
                    seen.add(label)
                    labels.append(label)
            
            new_description = ', '.join(labels) if labels else 'synthetic circular DNA'
            
            # Update in database
            with db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "UPDATE parts SET features = ?, description = ? WHERE id = ?",
                    (json_module.dumps(features), new_description, part.id)
                )
                conn.commit()
            
            results['updated'] += 1
            results['details'].append({
                'name': part.name,
                'status': 'updated',
                'description': new_description,
                'feature_count': len(features)
            })
            
        except urllib.error.HTTPError as e:
            if e.code == 404:
                results['not_found'] += 1
                results['details'].append({
                    'name': part.name,
                    'status': 'not_found'
                })
            else:
                results['errors'] += 1
                results['details'].append({
                    'name': part.name,
                    'status': 'error',
                    'reason': f'HTTP {e.code}'
                })
        except Exception as e:
            results['errors'] += 1
            results['details'].append({
                'name': part.name,
                'status': 'error',
                'reason': str(e)
            })
    
    return jsonify(results), 200
