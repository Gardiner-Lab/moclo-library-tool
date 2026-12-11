"""
Main Flask application entry point.
"""

APP_VERSION = '1.26.2'

from flask import Flask, render_template, request, session, redirect, url_for
from flask_cors import CORS
import os
from app.models import initialize_database
from app.models.parts_database import initialize_parts_database
from app.init_db import initialize_with_seed_data

def create_app():
    """Create and configure the Flask application."""
    app = Flask(__name__)
    
    # Configuration
    _DEFAULT_SECRET = 'dev-secret-key-change-in-production'
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', _DEFAULT_SECRET)
    app.config['DATABASE_PATH'] = os.environ.get('DATABASE_PATH', '/data/moclo.db')

    # In production the session key must be a real secret, or session cookies
    # can be forged.
    if (app.config['SECRET_KEY'] == _DEFAULT_SECRET
            and os.environ.get('FLASK_ENV') == 'production'):
        raise RuntimeError(
            "SECRET_KEY is unset. Set the SECRET_KEY environment variable to a "
            "random value before running in production."
        )
    
    # Enable template auto-reload for development
    app.config['TEMPLATES_AUTO_RELOAD'] = True
    app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0
    
    # Schema init is always safe and idempotent. Demo seeding (default admin +
    # demo parts) is skipped when MOCLO_SKIP_SEED is set, so importing this
    # module in tests does not populate the parts database.
    skip_seed = bool(os.environ.get('MOCLO_SKIP_SEED'))
    seed_file = os.environ.get('SEED_DATA_FILE')
    if (seed_file or os.path.exists('/data/seed_data.json')) and not skip_seed:
        initialize_with_seed_data(
            app.config['DATABASE_PATH'],
            seed_file or '/data/seed_data.json'
        )
    else:
        initialize_database(app.config['DATABASE_PATH'])
        parts_db_path = os.environ.get('PARTS_DATABASE_PATH', '/data/parts.db')
        initialize_parts_database(parts_db_path)
        if not skip_seed:
            from app.init_db import (
                _ensure_default_admin, _ensure_demo_backbones, _ensure_moclo_fillers,
            )
            _ensure_default_admin()
            _ensure_demo_backbones()
            # Always ensure the MoClo filler parts (dummies + end-linkers) exist,
            # so Level 2 assembly can auto-fill gaps and close the array. This is
            # idempotent (creates a filler only if its named part is missing).
            _ensure_moclo_fillers()
    
    # Inside the suite (SUITE_AUTH=proxy), the suite's sign-in decides who is
    # signed in here; see app/services/suite_auth.py.
    from app.services import suite_auth
    app.before_request(suite_auth.follow_suite_sign_in)

    # Enable CORS with credentials support
    CORS(app, supports_credentials=True)

    # Expose the app version to all templates so static assets can be
    # cache-busted (?v={{ app_version }}) and bump automatically on each release.
    @app.context_processor
    def inject_app_version():
        return {
            'app_version': APP_VERSION,
            # Set when this tool runs inside Trellis Tools: a link back
            # to the suite's landing page, and the suite's one registration page.
            'suite_home': os.environ.get('SUITE_HOME_URL', '').strip(),
            # The suite's Lab Notebook ("/notebook"): a part, a plasmid's map
            # or a cassette's diagram can be put into a day's page there.
            'notebook_url': os.environ.get('NOTEBOOK_URL', '').strip().rstrip('/'),
            'registration_url': os.environ.get('REGISTRATION_URL', '').strip() or '/register',
            # Inside the suite, accounts and the library are managed on its
            # dashboard, which shows MoClo's pages without their navigation.
            'suite_mode': suite_auth.enabled(),
            'embed': suite_auth.embedded(),
            'dashboard_url': suite_auth.dashboard_url() if suite_auth.enabled() else '/dashboard',
            'admin_url': suite_auth.dashboard_url('moclo-library') if suite_auth.enabled() else '/admin',
            # Who curates the library (the MoClo library page, re-scanning backbones): a lab admin,
            # not the suite's administrator as such (library_access.curates).
            'curator': _curator(),
        }

    def _curator() -> bool:
        from flask import session
        from app.models.user import User
        from app.services import library_access
        username = session.get('username')
        if not username:
            return False
        try:
            return library_access.curates(User.get_by_username(username))
        except Exception:  # noqa: BLE001 - a page still renders without the link
            return False
    

    # Register blueprints
    from app.api import auth_bp, parts_bp, cassettes_bp, visualize_bp, backbones_bp, plasmids_bp, admin_bp, guide_designer_bp
    from app.api.user_dashboard import user_dashboard_bp
    from app.api.library import library_bp
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(parts_bp, url_prefix='/api/parts')
    app.register_blueprint(cassettes_bp, url_prefix='/api/cassettes')
    app.register_blueprint(visualize_bp, url_prefix='/api/visualize')
    app.register_blueprint(backbones_bp, url_prefix='/api/backbones')
    app.register_blueprint(plasmids_bp, url_prefix='/api/plasmids')
    app.register_blueprint(admin_bp, url_prefix='/api/admin')
    app.register_blueprint(guide_designer_bp, url_prefix='/api/guide-designer')
    app.register_blueprint(user_dashboard_bp, url_prefix='/api/me')
    app.register_blueprint(library_bp, url_prefix='/api/library')
    
    # Web interface routes
    @app.route('/')
    def index():
        """Home page - redirect to protocol if logged in, otherwise to login."""
        if 'user_id' in session:
            return redirect(url_for('protocol_page'))
        return redirect(url_for('login_page'))
    
    @app.route('/login')
    def login_page():
        """Login page, or the suite's when it signs people in."""
        if 'user_id' in session:
            return redirect(url_for('parts_page'))
        if suite_auth.enabled():
            return redirect(suite_auth.login_url(request.args.get('next') or url_for('protocol_page')))
        return render_template('login.html')
    
    @app.route('/register')
    def register_page():
        """Registration page, or the suite's when accounts are created there."""
        if 'user_id' in session:
            return redirect(url_for('parts_page'))
        external = os.environ.get('REGISTRATION_URL', '').strip()
        if external:
            return redirect(external)
        return render_template('register.html')
    
    @app.route('/logout')
    def logout_page():
        """Logout - clear session and redirect to login."""
        session.clear()
        if suite_auth.enabled():
            # Signing out of the suite signs out of every tool.
            return redirect(suite_auth.logout_url())
        return redirect(url_for('login_page'))
    
    @app.route('/parts')
    def parts_page():
        """Parts browser page."""
        if 'user_id' not in session:
            return redirect(url_for('login_page'))
        return render_template('parts.html')
    
    @app.route('/cassettes')
    def cassettes_page():
        """Cassettes management page."""
        if 'user_id' not in session:
            return redirect(url_for('login_page'))
        return render_template('cassettes.html')
    
    @app.route('/assembly')
    def assembly_page():
        """Cassette assembly page."""
        if 'user_id' not in session:
            return redirect(url_for('login_page'))
        return render_template('assembly.html')
    
    @app.route('/crispr-designer')
    def crispr_designer_page():
        """CRISPR/Cas guide construct designer page."""
        if 'user_id' not in session:
            return redirect(url_for('login_page'))
        return render_template('guide_designer.html')

    @app.route('/guide-designer')
    def guide_designer_page():
        """Backwards-compatible redirect for the old route name."""
        return redirect(url_for('crispr_designer_page'))
    
    @app.route('/upload')
    def upload_page():
        """Part upload page."""
        if 'user_id' not in session:
            return redirect(url_for('login_page'))
        return render_template('upload.html')
    
    @app.route('/backbones')
    def backbones_page():
        """Backbones management page."""
        if 'user_id' not in session:
            return redirect(url_for('login_page'))
        return render_template('backbones.html')
    
    @app.route('/plasmids')
    def plasmids_page():
        """Plasmids listing page."""
        if 'user_id' not in session:
            return redirect(url_for('login_page'))
        return render_template('plasmids.html')
    
    @app.route('/plasmid-assembly')
    def plasmid_assembly_page():
        """Plasmid assembly page."""
        if 'user_id' not in session:
            return redirect(url_for('login_page'))
        return render_template('plasmid_assembly.html')
    
    @app.route('/dashboard')
    def dashboard_page():
        """User dashboard, or the suite's, where it is one of the tabs."""
        if suite_auth.enabled() and not suite_auth.embedded():
            return redirect(suite_auth.dashboard_url('moclo-parts'))
        if 'user_id' not in session:
            return redirect(url_for('login_page'))
        return render_template('dashboard.html')

    @app.route('/admin')
    def admin_page():
        """Admin dashboard, or the suite's, where it is one of the tabs."""
        if suite_auth.enabled() and not suite_auth.embedded():
            return redirect(suite_auth.dashboard_url('moclo-library'))
        if 'user_id' not in session:
            return redirect(url_for('login_page'))
        return render_template('admin.html')

    @app.route('/suite-manifest.json')
    def suite_manifest():
        """The tabs MoClo adds to the suite's dashboard."""
        return suite_auth.MANIFEST

    @app.route('/protocol')
    def protocol_page():
        """MoClo protocol guide page."""
        if 'user_id' not in session:
            return redirect(url_for('login_page'))
        return render_template('protocol.html')
    
    @app.route('/about')
    def about_page():
        """What the MoClo Library Tool is."""
        return render_template('about.html')

    @app.route('/help')
    def help_page():
        """How to use the MoClo Library Tool."""
        return render_template('help.html')

    @app.route('/annotation-guide')
    def annotation_guide():
        """GenBank annotation best practices guide."""
        if 'user_id' not in session:
            return redirect(url_for('login_page'))
        return render_template('annotation_guide.html')
    
    @app.route('/test-buttons')
    def test_buttons():
        """Test page to verify buttons are visible."""
        return render_template('test_buttons.html')
    
    @app.route('/health')
    def health():
        """Health check endpoint."""
        return {'status': 'healthy'}
    
    return app

# Create the app instance
app = create_app()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
