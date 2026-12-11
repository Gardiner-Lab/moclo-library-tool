"""
Plasmids API endpoints.

This module provides REST API endpoints for:
- POST /api/plasmids - Assemble cassettes into backbone
- GET /api/plasmids - List user's plasmids
- GET /api/plasmids/:id - Get plasmid details
- DELETE /api/plasmids/:id - Delete plasmid
- POST /api/plasmids/simulate - Simulate assembly
- GET /api/plasmids/:id/export/genbank - Export as GenBank
- GET /api/plasmids/:id/export/fasta - Export as FASTA
- GET /api/plasmids/:id/export/image - Export circular map as PNG
"""

from flask import Blueprint, Response, request, jsonify, send_file
from io import BytesIO
from app.models.backbone import Backbone
from app.models.cassette import Cassette
from app.models.final_plasmid import FinalPlasmid
from app.services import library_access
from app.services.authorization import (
    require_auth, can_view_plasmid, can_edit_plasmid, plasmid_shared_with
)
from app.services.plasmid_assembly import (
    assemble_plasmid,
    validate_assembly,
    simulate_assembly,
    AssemblyError
)
from app.services.genbank_parser import format_genbank_output
from app.services.plasmid_map import plasmid_map_svg
from app.services.export import svg_to_png


# Create blueprint
plasmids_bp = Blueprint('plasmids', __name__)


@plasmids_bp.route('', methods=['POST'])
@require_auth
def create_plasmid(user):
    """
    Assemble cassettes into a backbone to create a final plasmid.
    
    Request Body:
        {
            "name": "string",
            "backbone_id": "string",
            "cassette_ids": ["string", ...],
            "slots": [1, 2, ...] (optional, auto-assigned if not provided),
            "orientations": ["forward", "reverse", ...] (optional, auto-detected if not provided)
        }
    
    Response (201 Created):
        {
            "plasmid": {
                "id": "string",
                "name": "string",
                "owner_id": "string",
                "backbone_id": "string",
                "cassette_ids": [...],
                "size": number,
                "features": [...],
                "created_at": "ISO8601"
            },
            "message": "Plasmid assembled successfully"
        }
    
    Error Responses:
        400 Bad Request: Invalid input or incompatible cassettes
        401 Unauthorized: Authentication required
        404 Not Found: Backbone or cassette not found
    """
    try:
        # Parse request body
        data = request.get_json(silent=True)
        
        if data is None:
            return jsonify({
                'error': 'Request body must be JSON'
            }), 400
        
        # Extract fields
        name = data.get('name')
        backbone_id = data.get('backbone_id')
        cassette_ids = data.get('cassette_ids', [])
        slots = data.get('slots')
        orientations = data.get('orientations')  # New parameter
        
        # Validate required fields
        if not name or not name.strip():
            return jsonify({
                'error': 'Plasmid name is required'
            }), 400
        
        if not backbone_id:
            return jsonify({
                'error': 'Backbone ID is required'
            }), 400
        
        if not cassette_ids or not isinstance(cassette_ids, list):
            return jsonify({
                'error': 'At least one cassette ID is required'
            }), 400
        
        # Get backbone
        backbone = Backbone.get_by_id(backbone_id)
        if backbone is None:
            return jsonify({
                'error': 'Backbone not found',
                'message': f'Backbone {backbone_id} not found'
            }), 404
        if not library_access.Viewer(user).sees_backbone(backbone):
            return library_access.refused()
        
        # Get cassettes
        cassettes = []
        for cassette_id in cassette_ids:
            cassette = Cassette.get_by_id(cassette_id)
            if cassette is None:
                return jsonify({
                    'error': 'Cassette not found',
                    'message': f'Cassette {cassette_id} not found'
                }), 404
            cassettes.append(cassette)
        
        # Validate assembly
        is_valid, validation_message = validate_assembly(backbone, cassettes, slots)
        if not is_valid:
            return jsonify({
                'error': 'Assembly validation failed',
                'message': validation_message
            }), 400
        
        # Perform assembly
        try:
            plasmid = assemble_plasmid(
                backbone=backbone,
                cassettes=cassettes,
                slots=slots,
                orientations=orientations,
                name=name,
                owner_id=user.id
            )
            
            return jsonify({
                'plasmid': plasmid.to_dict(),
                'message': 'Plasmid assembled successfully'
            }), 201
            
        except AssemblyError as e:
            return jsonify({
                'error': 'Assembly failed',
                'message': str(e)
            }), 400
        
    except Exception as e:
        return jsonify({
            'error': 'Internal server error',
            'message': str(e)
        }), 500


@plasmids_bp.route('/simulate', methods=['POST'])
@require_auth
def simulate_plasmid_assembly(user):
    """
    Simulate assembly without creating the plasmid.
    
    Useful for previewing the result before committing.
    
    Request Body:
        {
            "backbone_id": "string",
            "cassette_ids": ["string", ...],
            "slots": [1, 2, ...] (optional)
        }
    
    Response (200 OK):
        {
            "valid": boolean,
            "message": "string",
            "final_size": number,
            "features_count": number,
            "cassette_positions": [
                {
                    "cassette": "string",
                    "slot": number,
                    "position": number
                },
                ...
            ]
        }
    
    Error Responses:
        400 Bad Request: Invalid input
        401 Unauthorized: Authentication required
        404 Not Found: Backbone or cassette not found
    """
    try:
        # Parse request body
        data = request.get_json(silent=True)
        
        if data is None:
            return jsonify({
                'error': 'Request body must be JSON'
            }), 400
        
        # Extract fields
        backbone_id = data.get('backbone_id')
        cassette_ids = data.get('cassette_ids', [])
        slots = data.get('slots')
        
        # Validate required fields
        if not backbone_id:
            return jsonify({
                'error': 'Backbone ID is required'
            }), 400
        
        if not cassette_ids:
            return jsonify({
                'error': 'At least one cassette ID is required'
            }), 400
        
        # Get backbone
        backbone = Backbone.get_by_id(backbone_id)
        if backbone is None:
            return jsonify({
                'error': 'Backbone not found'
            }), 404
        if not library_access.Viewer(user).sees_backbone(backbone):
            return library_access.refused()
        
        # Get cassettes
        cassettes = []
        for cassette_id in cassette_ids:
            cassette = Cassette.get_by_id(cassette_id)
            if cassette is None:
                return jsonify({
                    'error': 'Cassette not found',
                    'message': f'Cassette {cassette_id} not found'
                }), 404
            cassettes.append(cassette)
        
        # Simulate assembly
        simulation = simulate_assembly(backbone, cassettes, slots)
        
        return jsonify(simulation), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Internal server error',
            'message': str(e)
        }), 500


@plasmids_bp.route('', methods=['GET'])
@require_auth
def list_plasmids(user):
    """
    List the plasmids this person sees: their chair group's, those of chair
    groups sharing their library with it, and reference ones.
    
    Query Parameters:
        include_sequence: Include full sequence (default: false)
    
    Response (200 OK):
        {
            "plasmids": [
                {
                    "id": "string",
                    "name": "string",
                    "size": number,
                    "cassette_count": number,
                    "created_at": "ISO8601"
                },
                ...
            ],
            "count": number
        }
    
    Error Responses:
        401 Unauthorized: Authentication required
    """
    try:
        viewer = library_access.Viewer(user)
        all_plasmids = viewer.plasmids(FinalPlasmid.get_all())

        # Check if full sequence should be included
        include_sequence = request.args.get('include_sequence', 'false').lower() == 'true'

        # Convert to dictionaries
        plasmids_data = []
        for plasmid in all_plasmids:
            data = plasmid.to_dict()
            data['reference'] = viewer.is_reference('plasmid', plasmid.id, plasmid.owner_id)
            
            # Remove sequence if not requested
            if not include_sequence:
                data.pop('assembled_sequence', None)
            
            plasmids_data.append(data)
        
        return jsonify({
            'plasmids': plasmids_data,
            'count': len(plasmids_data)
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Internal server error',
            'message': str(e)
        }), 500


@plasmids_bp.route('/<plasmid_id>', methods=['GET'])
@require_auth
def get_plasmid(user, plasmid_id):
    """
    Get detailed information about a specific plasmid.
    
    Path Parameters:
        plasmid_id: Plasmid ID
    
    Response (200 OK):
        {
            "id": "string",
            "name": "string",
            "owner_id": "string",
            "backbone_id": "string",
            "cassette_ids": [...],
            "assembled_sequence": "string",
            "size": number,
            "features": [...],
            "metadata": {...},
            "created_at": "ISO8601"
        }
    
    Error Responses:
        401 Unauthorized: Authentication required
        403 Forbidden: Access denied
        404 Not Found: Plasmid not found
    """
    try:
        # Get plasmid
        plasmid = FinalPlasmid.get_by_id(plasmid_id)
        
        if plasmid is None:
            return jsonify({
                'error': 'Not found',
                'message': f'Plasmid {plasmid_id} not found'
            }), 404
        if not library_access.Viewer(user).sees_plasmid(plasmid):
            return library_access.refused()
        
        # Plasmids are shared library objects: any authenticated user who can
        # see a plasmid can view and download it.
        if not can_view_plasmid(user, plasmid):
            return jsonify({
                'error': 'Forbidden',
                'message': 'Access denied to this plasmid'
            }), 403

        # Include permission hints so the UI can show the right controls.
        payload = plasmid.to_dict()
        payload['can_edit'] = can_edit_plasmid(user, plasmid)
        payload['is_owner'] = (plasmid.owner_id == user.id)
        # Who gets edit access is the call of a lab admin of the owner's lab (not an administrator's).
        payload['can_manage_access'] = library_access.manages(user, plasmid.owner_id)
        payload['shared_with'] = plasmid_shared_with(plasmid)
        return jsonify(payload), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Internal server error',
            'message': str(e)
        }), 500


# Metadata keys an editor may change. Assembly-internal keys (cassette_details,
# created_part_id, moclo_strategy, etc.) and the share list are intentionally
# excluded so edits cannot corrupt provenance or access control.
EDITABLE_PLASMID_METADATA_KEYS = {
    'description', 'notes', 'reference', 'antibiotic', 'host_strain',
    'location_80', 'location_96_plate', 'sequenced', 'comments',
    'contributor', 'donor_organism', 'lab_source',
}


@plasmids_bp.route('/<plasmid_id>', methods=['PUT', 'PATCH'])
@require_auth
def update_plasmid(user, plasmid_id):
    """
    Edit a plasmid's metadata.

    Allowed for the owner, or a user the plasmid has been shared with (see
    metadata['shared_with'], managed by a lab admin of the owner's lab). Being an
    administrator grants nothing here. Only the plasmid name and a
    curated set of descriptive metadata fields can be changed; the sequence,
    owner, assembly provenance and the share list cannot be edited here.

    Request body (JSON): any of
        name: new plasmid name
        metadata: object with any of the editable keys
            (description, notes, reference, antibiotic, host_strain,
             location_80, location_96_plate, sequenced, comments,
             contributor, donor_organism, lab_source)

    Error Responses:
        401 Unauthorized, 403 Forbidden, 404 Not Found, 400 Bad request
    """
    try:
        plasmid = FinalPlasmid.get_by_id(plasmid_id)
        if plasmid is None:
            return jsonify({'error': 'Not found',
                            'message': f'Plasmid {plasmid_id} not found'}), 404
        if not library_access.Viewer(user).sees_plasmid(plasmid):
            return library_access.refused()

        if not can_edit_plasmid(user, plasmid):
            return jsonify({
                'error': 'Forbidden',
                'message': 'You can only edit plasmids you own or are shared on.'
            }), 403

        data = request.get_json(silent=True) or {}

        # Update the name if provided and non-empty.
        new_name = data.get('name')
        if new_name is not None:
            new_name = str(new_name).strip()
            if not new_name:
                return jsonify({'error': 'Bad request',
                                'message': 'Plasmid name cannot be empty'}), 400
            plasmid.name = new_name

        # Merge only the editable metadata keys; leave everything else intact.
        incoming = data.get('metadata')
        if incoming is not None:
            if not isinstance(incoming, dict):
                return jsonify({'error': 'Bad request',
                                'message': 'metadata must be an object'}), 400
            md = dict(plasmid.metadata or {})
            for key, value in incoming.items():
                if key in EDITABLE_PLASMID_METADATA_KEYS:
                    md[key] = value
            plasmid.metadata = md

        plasmid.update()
        return jsonify({'plasmid': plasmid.to_dict(),
                        'message': 'Plasmid updated'}), 200

    except Exception as e:  # noqa: BLE001
        return jsonify({'error': 'Internal server error', 'message': str(e)}), 500


@plasmids_bp.route('/<plasmid_id>/dependents', methods=['GET'])
@require_auth
def plasmid_dependents(user, plasmid_id):
    """
    What would be left pointing at nothing if this plasmid were deleted.

    Parts are kept in their own database and name the plasmid they were cut
    from by id, so deleting it leaves them dangling. This lets the page warn
    about that, and name the parts, before anything is deleted.

    Response (200 OK):
        {"parts": [{"id": ..., "name": ...}]}
    """
    try:
        plasmid = FinalPlasmid.get_by_id(plasmid_id)
        if plasmid is None:
            return jsonify({'error': 'Not found',
                            'message': f'Plasmid {plasmid_id} not found'}), 404
        if not library_access.Viewer(user).sees_plasmid(plasmid):
            return library_access.refused()
        return jsonify({'parts': plasmid.dependent_parts()}), 200
    except Exception as e:
        return jsonify({'error': 'Internal server error', 'message': str(e)}), 500


@plasmids_bp.route('/<plasmid_id>', methods=['DELETE'])
@require_auth
def delete_plasmid(user, plasmid_id):
    """
    Delete a plasmid.
    
    Path Parameters:
        plasmid_id: Plasmid ID
    
    Response (200 OK):
        {
            "message": "Plasmid deleted successfully"
        }
    
    Error Responses:
        401 Unauthorized: Authentication required
        403 Forbidden: Access denied or cannot delete system plasmids
        404 Not Found: Plasmid not found
    """
    try:
        # Get plasmid
        plasmid = FinalPlasmid.get_by_id(plasmid_id)
        
        if plasmid is None:
            return jsonify({
                'error': 'Not found',
                'message': f'Plasmid {plasmid_id} not found'
            }), 404
        if not library_access.Viewer(user).sees_plasmid(plasmid):
            return library_access.refused()
        
        # Check if this is a system plasmid
        from app.models.user import User
        system_user = User.get_by_username('system')
        if system_user and plasmid.owner_id == system_user.id:
            return jsonify({
                'error': 'Forbidden',
                'message': 'Cannot delete system plasmids (shared examples)'
            }), 403
        
        # Check ownership
        if plasmid.owner_id != user.id:
            return jsonify({
                'error': 'Forbidden',
                'message': 'Access denied to this plasmid'
            }), 403
        
        # Delete plasmid
        plasmid.delete()
        
        return jsonify({
            'message': 'Plasmid deleted successfully'
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Internal server error',
            'message': str(e)
        }), 500


@plasmids_bp.route('/<plasmid_id>/export/genbank', methods=['GET'])
@plasmids_bp.route('/<plasmid_id>/export/snapgene', methods=['GET'])
@require_auth
def export_genbank(user, plasmid_id):
    """
    Export a plasmid as GenBank format, or at .../snapgene as a SnapGene (.dna) file.
    
    Path Parameters:
        plasmid_id: Plasmid ID
    
    Response (200 OK):
        Content-Type: text/plain
        Content-Disposition: attachment; filename="<plasmid_name>.gb"
        
        GenBank formatted text file
    
    Error Responses:
        401 Unauthorized: Authentication required
        403 Forbidden: Access denied
        404 Not Found: Plasmid not found
    """
    try:
        # Get plasmid
        plasmid = FinalPlasmid.get_by_id(plasmid_id)
        
        if plasmid is None:
            return jsonify({
                'error': 'Not found',
                'message': f'Plasmid {plasmid_id} not found'
            }), 404
        if not library_access.Viewer(user).sees_plasmid(plasmid):
            return library_access.refused()
        
        # Plasmids are shared library objects: any authenticated user who can
        # see a plasmid can view and download it.
        if not can_view_plasmid(user, plasmid):
            return jsonify({
                'error': 'Forbidden',
                'message': 'Access denied to this plasmid'
            }), 403
        
        # Generate GenBank content
        genbank_content = format_genbank_output(
            name=plasmid.name,
            sequence=plasmid.assembled_sequence,
            features=plasmid.features,
            description=f"MoClo assembled plasmid - {plasmid.metadata.get('assembly_method', 'Golden Gate')}",
            topology='circular'
        )
        
        from app.services.file_formats import genbank_download
        return genbank_download(genbank_content, plasmid.name)
        
    except Exception as e:
        return jsonify({
            'error': 'Failed to generate GenBank export',
            'message': str(e)
        }), 500


@plasmids_bp.route('/<plasmid_id>/export/fasta', methods=['GET'])
@require_auth
def export_fasta(user, plasmid_id):
    """
    Export a plasmid as FASTA format.
    
    Path Parameters:
        plasmid_id: Plasmid ID
    
    Response (200 OK):
        Content-Type: text/plain
        Content-Disposition: attachment; filename="<plasmid_name>.fasta"
        
        FASTA formatted text file
    
    Error Responses:
        401 Unauthorized: Authentication required
        403 Forbidden: Access denied
        404 Not Found: Plasmid not found
    """
    try:
        # Get plasmid
        plasmid = FinalPlasmid.get_by_id(plasmid_id)
        
        if plasmid is None:
            return jsonify({
                'error': 'Not found',
                'message': f'Plasmid {plasmid_id} not found'
            }), 404
        if not library_access.Viewer(user).sees_plasmid(plasmid):
            return library_access.refused()
        
        # Plasmids are shared library objects: any authenticated user who can
        # see a plasmid can view and download it.
        if not can_view_plasmid(user, plasmid):
            return jsonify({
                'error': 'Forbidden',
                'message': 'Access denied to this plasmid'
            }), 403
        
        # Generate FASTA content
        fasta_lines = [f">{plasmid.name}"]
        
        # Wrap sequence at 60 characters per line
        sequence = plasmid.assembled_sequence
        for i in range(0, len(sequence), 60):
            fasta_lines.append(sequence[i:i+60])
        
        fasta_content = '\n'.join(fasta_lines)
        
        # Create file-like object
        fasta_bytes = BytesIO(fasta_content.encode('utf-8'))
        
        # Generate filename
        filename = f"{plasmid.name.replace(' ', '_')}.fasta"
        
        return send_file(
            fasta_bytes,
            mimetype='text/plain',
            as_attachment=True,
            download_name=filename
        )
        
    except Exception as e:
        return jsonify({
            'error': 'Failed to generate FASTA export',
            'message': str(e)
        }), 500


@plasmids_bp.route('/<plasmid_id>/map.svg', methods=['GET'])
@require_auth
def plasmid_map(user, plasmid_id):
    """
    The plasmid's circular map, drawn as the Sequence Editor draws it: features,
    and the unique cutters of the editor's default enzymes. ?download=1 saves it.
    """
    plasmid = FinalPlasmid.get_by_id(plasmid_id)
    if plasmid is None:
        return jsonify({'error': 'Not found', 'message': f'Plasmid {plasmid_id} not found'}), 404
    if not library_access.Viewer(user).sees_plasmid(plasmid):
        return library_access.refused()
    if not can_view_plasmid(user, plasmid):
        return jsonify({'error': 'Forbidden', 'message': 'Access denied to this plasmid'}), 403
    svg = plasmid_map_svg(plasmid.name, plasmid.assembled_sequence, plasmid.features)
    headers = {}
    if request.args.get('download'):
        headers['Content-Disposition'] = f'attachment; filename="{plasmid.name.replace(" ", "_")}_map.svg"'
    return Response(svg, mimetype='image/svg+xml', headers=headers)


@plasmids_bp.route('/<plasmid_id>/export/image', methods=['GET'])
@require_auth
def export_image(user, plasmid_id):
    """
    Export a plasmid as a circular map PNG image with cassette visualizations.
    
    Path Parameters:
        plasmid_id: Plasmid ID
    
    Query Parameters:
        width: Image width in pixels (optional, default: 800)
        format: 'circular' or 'linear' (optional, default: circular)
        include_cassettes: Include cassette images (optional, default: true)
    
    Response (200 OK):
        Content-Type: image/png
        Content-Disposition: attachment; filename="<plasmid_name>.png"
        
        PNG image file
    
    Error Responses:
        401 Unauthorized: Authentication required
        403 Forbidden: Access denied
        404 Not Found: Plasmid not found
    """
    try:
        # Get plasmid
        plasmid = FinalPlasmid.get_by_id(plasmid_id)
        
        if plasmid is None:
            return jsonify({
                'error': 'Not found',
                'message': f'Plasmid {plasmid_id} not found'
            }), 404
        if not library_access.Viewer(user).sees_plasmid(plasmid):
            return library_access.refused()
        
        # Plasmids are shared library objects: any authenticated user who can
        # see a plasmid can view and download it.
        if not can_view_plasmid(user, plasmid):
            return jsonify({
                'error': 'Forbidden',
                'message': 'Access denied to this plasmid'
            }), 403
        
        # Get parameters
        width = request.args.get('width', default=800, type=int)
        # An empty format=, as some clients send, means the same as leaving it out.
        map_format = (request.args.get('format') or 'circular').strip().lower()
        include_cassettes = request.args.get('include_cassettes', default='true').lower() == 'true'
        
        # Validate width
        if width < 100 or width > 4000:
            return jsonify({
                'error': 'Width must be between 100 and 4000 pixels'
            }), 400

        # The value used to be read and ignored, so a linear map was asked for and a circular
        # one came back as though it were what was wanted. The renderer draws both.
        if map_format not in ('circular', 'linear'):
            return jsonify({
                'error': f"format must be 'circular' or 'linear', not '{map_format}'"
            }), 400
        
        # The Sequence Editor's map of it (app/services/plasmid_map.py).
        svg_content = plasmid_map_svg(plasmid.name, plasmid.assembled_sequence, plasmid.features,
                                      circular=(map_format != 'linear'))
        
        # Convert to PNG
        try:
            from app.services.export import create_composite_plasmid_image
            
            if include_cassettes and plasmid.cassette_ids:
                # Get cassette objects
                cassettes = []
                for cassette_id in plasmid.cassette_ids:
                    cassette = Cassette.get_by_id(cassette_id)
                    if cassette:
                        cassettes.append(cassette)
                
                # Create composite image with cassettes
                png_data = create_composite_plasmid_image(
                    plasmid_svg=svg_content,
                    cassettes=cassettes,
                    plasmid_name=plasmid.name,
                    output_width=width
                )
            else:
                # Just the plasmid map
                png_data = svg_to_png(svg_content, output_width=width)
                
        except ImportError as e:
            return jsonify({
                'error': 'Image export not available',
                'message': str(e)
            }), 503
        
        # Create file-like object
        image_bytes = BytesIO(png_data)
        
        # Generate filename
        filename = f"{plasmid.name.replace(' ', '_')}_map.png"
        
        return send_file(
            image_bytes,
            mimetype='image/png',
            as_attachment=True,
            download_name=filename
        )
        
    except Exception as e:
        return jsonify({
            'error': 'Failed to generate image export',
            'message': str(e)
        }), 500

@plasmids_bp.route('/<plasmid_id>/translation', methods=['GET'])
@require_auth
def get_plasmid_translation(user, plasmid_id):
    """
    Get level-aware translation analysis for a plasmid.
    
    For Level 1 plasmids: returns single reading frame from the cassette.
    For Level 2+ plasmids: returns per-cassette translation data, recognizing
    that each cassette is an independent transcription unit with its own
    reading frame.
    
    Translation data from Level 0 parts is preserved through the hierarchy.
    
    Path Parameters:
        plasmid_id: Plasmid ID
    
    Response (200 OK):
        {
            "plasmid_id": "string",
            "plasmid_name": "string",
            "plasmid_level": number,
            "total_reading_frames": number,
            "transcription_units": [
                {
                    "cassette_id": "string",
                    "cassette_name": "string",
                    "cassette_level": "string",
                    "translation": {
                        "has_coding": bool,
                        "protein_sequence": "string",
                        "start_codon_pos": number,
                        ...
                    }
                },
                ...
            ],
            "warnings": [...]
        }
    
    Error Responses:
        401 Unauthorized: Authentication required
        404 Not Found: Plasmid not found
    """
    try:
        # Get plasmid
        plasmid = FinalPlasmid.get_by_id(plasmid_id)
        
        if plasmid is None:
            return jsonify({
                'error': 'Not found',
                'message': f'Plasmid {plasmid_id} not found'
            }), 404
        if not library_access.Viewer(user).sees_plasmid(plasmid):
            return library_access.refused()
        
        # Use stored translation only if it carries the per-unit coding fields;
        # older records predate them, so recompute in that case.
        stored = plasmid.metadata.get('translation') if plasmid.metadata else None
        if stored and 'coding_units' in stored:
            stored['plasmid_id'] = plasmid.id
            stored['plasmid_name'] = plasmid.name
            return jsonify(stored), 200

        # Compute on demand if not stored (or stored data is stale)
        from app.services.translation import analyze_plasmid_translation
        
        # Get cassettes
        cassettes = []
        for cassette_id in plasmid.cassette_ids:
            cassette = Cassette.get_by_id(cassette_id)
            if cassette:
                cassettes.append(cassette)
        
        # Determine level
        moclo_level = plasmid.metadata.get('moclo_level', 1) if plasmid.metadata else 1
        
        # Analyze
        translation = analyze_plasmid_translation(
            plasmid_sequence=plasmid.assembled_sequence,
            cassettes=cassettes,
            plasmid_level=moclo_level
        )
        
        translation['plasmid_id'] = plasmid.id
        translation['plasmid_name'] = plasmid.name
        
        return jsonify(translation), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Internal server error',
            'message': str(e)
        }), 500
