import os
from flask import Flask
from flask_login import LoginManager
from user import get_user_by_id
from auth import auth_bp, User
from dashboard import dashboard_bp

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "super_secret_key")

# Configuration de Flask-Login
login_manager = LoginManager(app)
login_manager.login_view = 'auth.login'

@login_manager.user_loader
def load_user(user_id):
    infos = get_user_by_id(user_id)
    return User(*infos) if infos else None

# Assemblage des modules (Blueprints)
app.register_blueprint(auth_bp)
app.register_blueprint(dashboard_bp)

if __name__ == "__main__":
    ssl = ('server.crt', 'server.key') if os.path.exists('server.crt') else 'adhoc'
    host = '0.0.0.0' if ssl != 'adhoc' else '127.0.0.1'
    app.run(host=host, port=5000, ssl_context=ssl, debug=True, use_reloader=False, threaded=True)