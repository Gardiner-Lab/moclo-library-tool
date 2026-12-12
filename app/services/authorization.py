"""
Authorization middleware for protecting routes and enforcing user isolation.

This module provides:
- Decorator to require authentication for protected routes
- Function to check cassette ownership
- User isolation for cassette access

Requirements: 8.2, 8.3
"""

from functools import wraps
from typing import Optional, Callable, Any
from flask import request, jsonify, session
from app.services.auth import AuthService
from app.models.cassette import Cassette
from app.models.user import User


def _resolve_session_id() -> Optional[str]:
    """Session id from the Flask session, the X-Session-ID header, or a plain
    session_id cookie, in that order."""
    return (
        session.get('session_id')
        or request.headers.get('X-Session-ID')
        or request.cookies.get('session_id')
    )


def require_auth(f: Callable) -> Callable:
    """
    Decorator to require authentication for protected routes.
    
    This decorator checks for a valid session in Flask's session object
    or in the request headers (X-Session-ID). If the session is invalid
    or missing, it returns a 401 Unauthorized response.
    
    The authenticated user is passed to the wrapped function as the
    first argument after self (if present).
    
    Usage:
        @app.route('/api/protected')
        @require_auth
        def protected_route(user):
            return jsonify({'message': f'Hello {user.username}'})
    
    Args:
        f: The route handler function to protect
        
    Returns:
        Wrapped function that enforces authentication
        
    Requirements: 8.2, 8.3
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Try to get session ID from Flask session first, then from header
        session_id = _resolve_session_id()
        
        if not session_id:
            return jsonify({
                'error': 'Authentication required',
                'message': 'No session ID provided'
            }), 401
        
        # Validate session and get user
        user = AuthService.get_user_from_session(session_id)
        
        if user is None:
            return jsonify({
                'error': 'Authentication required',
                'message': 'Invalid or expired session'
            }), 401
        
        # Pass the authenticated user to the route handler
        return f(user, *args, **kwargs)
    
    return decorated_function


def check_cassette_ownership(cassette_id: str, user_id: str) -> tuple[bool, Optional[str]]:
    """
    Check if a user owns a specific cassette or if it's a system cassette (read-only).
    
    This function verifies that the cassette exists and that the
    requesting user is the owner of the cassette, or that it's a system
    cassette (which all users can view but not modify).
    
    Args:
        cassette_id: ID of the cassette to check
        user_id: ID of the user requesting access
        
    Returns:
        Tuple of (is_owner, error_message):
        - (True, None) if user owns the cassette or it's a system cassette
        - (False, error_message) if cassette not found or user doesn't own it
        
    Requirements: 8.2, 8.3
    """
    # Retrieve the cassette
    cassette = Cassette.get_by_id(cassette_id)
    
    if cassette is None:
        return False, f"Cassette {cassette_id} not found"
    
    # Check if user owns the cassette
    if cassette.owner_id == user_id:
        return True, None
    
    # Check if it's a system cassette (shared example)
    system_user = User.get_by_username('system')
    if system_user and cassette.owner_id == system_user.id:
        return True, None  # Allow read access to system cassettes
    
    return False, "Access denied to cassette"


def require_cassette_ownership(f: Callable) -> Callable:
    """
    Decorator to require cassette ownership for protected routes.
    
    This decorator combines authentication with cassette ownership checking.
    It expects the route to have a 'cassette_id' parameter (either in the
    URL path or query parameters).
    
    The authenticated user and cassette are passed to the wrapped function.
    
    Usage:
        @app.route('/api/cassettes/<cassette_id>')
        @require_cassette_ownership
        def get_cassette(user, cassette, cassette_id):
            return jsonify(cassette.to_dict())
    
    Args:
        f: The route handler function to protect
        
    Returns:
        Wrapped function that enforces authentication and ownership
        
    Requirements: 8.2, 8.3
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # First, check authentication - try Flask session first, then header
        session_id = _resolve_session_id()
        
        if not session_id:
            return jsonify({
                'error': 'Authentication required',
                'message': 'No session ID provided'
            }), 401
        
        # Validate session and get user
        user = AuthService.get_user_from_session(session_id)
        
        if user is None:
            return jsonify({
                'error': 'Authentication required',
                'message': 'Invalid or expired session'
            }), 401
        
        # Get cassette_id from kwargs (URL parameters)
        cassette_id = kwargs.get('cassette_id')
        
        if not cassette_id:
            return jsonify({
                'error': 'Bad request',
                'message': 'Cassette ID is required'
            }), 400
        
        # Check ownership
        is_owner, error_message = check_cassette_ownership(cassette_id, user.id)
        if not is_owner and request.method == 'GET':
            # Someone who has left: their lab's leads and lab admins open it, read-only.
            from app.services import library_access
            found = Cassette.get_by_id(cassette_id)
            if found is not None and library_access.oversees_owner(user, found.owner_id):
                is_owner, error_message = True, None
        
        if not is_owner:
            if "not found" in error_message:
                return jsonify({
                    'error': 'Not found',
                    'message': error_message
                }), 404
            else:
                return jsonify({
                    'error': 'Forbidden',
                    'message': error_message
                }), 403
        
        # Get the cassette and pass it to the handler
        cassette = Cassette.get_by_id(cassette_id)
        
        # Pass user and cassette to the route handler
        return f(user, cassette, *args, **kwargs)
    
    return decorated_function


def get_user_cassettes(user_id: str) -> list[Cassette]:
    """
    Get all cassettes owned by a specific user.
    
    This function enforces user isolation by only returning cassettes
    that belong to the specified user.
    
    Args:
        user_id: ID of the user
        
    Returns:
        List of Cassette instances owned by the user
        
    Requirements: 8.2, 8.3
    """
    return Cassette.get_by_owner(user_id)


def can_access_cassette(cassette_id: str, user_id: str) -> bool:
    """
    Check if a user can access a specific cassette.
    
    This is a convenience function that returns a boolean indicating
    whether the user has access to the cassette.
    
    Args:
        cassette_id: ID of the cassette
        user_id: ID of the user
        
    Returns:
        True if user can access the cassette, False otherwise
        
    Requirements: 8.2, 8.3
    """
    is_owner, _ = check_cassette_ownership(cassette_id, user_id)
    return is_owner


# ── Plasmid access control ───────────────────────────────────────────────────
#
# Plasmids are visible to every authenticated user (the list and detail views
# are shared across the lab). Because a user can SEE any plasmid, a user can also
# DOWNLOAD any plasmid's exports (GenBank / FASTA / image).
#
# Editing a plasmid's metadata is more restricted: the owner, or a user the
# plasmid has been explicitly shared with (a lab admin of the owner's lab manages
# the share list). Being the suite's administrator grants nothing here.
# The share list is stored on the plasmid as metadata['shared_with'] — a list of
# user IDs — so no schema change is required (FinalPlasmid.update() already
# persists the metadata JSON).


def plasmid_shared_with(plasmid) -> list:
    """Return the list of user IDs a plasmid has been shared with (never None)."""
    try:
        shared = (plasmid.metadata or {}).get('shared_with') or []
    except AttributeError:
        shared = []
    # Be tolerant of a single string or non-list values.
    if isinstance(shared, str):
        return [shared]
    if not isinstance(shared, list):
        return []
    return [str(uid) for uid in shared]


def can_view_plasmid(user, plasmid) -> bool:
    """
    Whether `user` may view/download `plasmid`.

    Plasmids are shared library objects: any authenticated user may view and
    therefore download them. (Kept as a function so the policy lives in one
    place and can be tightened later without touching every route.)
    """
    return user is not None and plasmid is not None


def can_edit_plasmid(user, plasmid) -> bool:
    """
    Whether `user` may edit `plasmid`'s metadata.

    Allowed for: the owner, or a user the plasmid has been shared with
    (metadata['shared_with']). Not for an administrator as such.
    """
    if user is None or plasmid is None:
        return False
    if plasmid.owner_id == user.id:
        return True
    return str(user.id) in plasmid_shared_with(plasmid)
