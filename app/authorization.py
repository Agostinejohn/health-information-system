import hashlib
from functools import wraps
from flask import jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.db import db
from app.models.user import User
from app.models.organization import OrganizationMembership
from app.models.integration import IntegrationCredential


def current_user():
    identity = get_jwt_identity()
    return db.session.get(User, identity)


def organization_member_required(allowed_roles=None):
    def decorator(view):
        @wraps(view)
        @jwt_required()
        def wrapped(*args, **kwargs):
            header_organization_id = request.headers.get('X-Organization-ID')
            path_organization_id = kwargs.get('organization_id')

            # When the URL names an organization, authorize against that exact
            # organization; a different header value must never be trusted.
            if (path_organization_id and header_organization_id
                    and header_organization_id != path_organization_id):
                return jsonify({'error': 'X-Organization-ID does not match the organization in the URL'}), 400
            organization_id = path_organization_id or header_organization_id

            user = current_user()
            if not organization_id:
                return jsonify({'error': 'X-Organization-ID header is required'}), 400
            if not user:
                return jsonify({'error': 'User not found'}), 401

            membership = OrganizationMembership.query.filter_by(
                organization_id=organization_id,
                user_id=user.id,
                status='active'
            ).first()
            if not membership:
                return jsonify({'error': 'Organization membership required'}), 403
            if allowed_roles and membership.role not in allowed_roles:
                return jsonify({'error': 'Insufficient permissions'}), 403

            request.organization_id = organization_id
            request.organization_membership = membership
            return view(user, membership, *args, **kwargs)
        return wrapped
    return decorator


API_KEY_HEADER = 'X-API-Key'


def organization_member_or_api_key_required(allowed_roles=None):
    """Allow a signed-in member (as organization_member_required) or an integration API key.

    With an API key the organization comes from the key itself; the view
    receives user=None and membership=None. Key and webhook management
    endpoints deliberately do not use this decorator: keys cannot mint keys.
    """
    def decorator(view):
        member_view = organization_member_required(allowed_roles)(view)

        @wraps(view)
        def wrapped(*args, **kwargs):
            raw_key = request.headers.get(API_KEY_HEADER)
            if raw_key is None:
                return member_view(*args, **kwargs)

            key_hash = hashlib.sha256(raw_key.strip().encode('utf-8')).hexdigest()
            credential = IntegrationCredential.query.filter_by(key_hash=key_hash, status='active').first()
            if not credential:
                return jsonify({'error': 'Invalid or revoked API key'}), 401

            header_organization_id = request.headers.get('X-Organization-ID')
            if header_organization_id and header_organization_id != credential.organization_id:
                return jsonify({'error': 'X-Organization-ID does not match the API key organization'}), 400

            request.organization_id = credential.organization_id
            request.organization_membership = None
            request.api_credential = credential
            return view(None, None, *args, **kwargs)
        return wrapped
    return decorator
