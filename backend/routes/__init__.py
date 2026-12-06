"""
Registrasi seluruh Flask Blueprint untuk aplikasi JEJAK TUMBUH.
"""
from flask import Flask

from .auth_routes import auth_bp
from .kader_routes import kader_bp
from .peserta_routes import peserta_bp
from .shared_routes import shared_bp


def register_blueprints(app: Flask) -> None:
    """Mendaftarkan seluruh Blueprint route ke instance Flask."""
    app.register_blueprint(auth_bp)
    app.register_blueprint(kader_bp)
    app.register_blueprint(peserta_bp)
    app.register_blueprint(shared_bp)
