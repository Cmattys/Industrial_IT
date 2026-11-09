import os
from functools import wraps
import cv2
from flask import Flask, request, render_template, redirect, url_for, flash, abort, Response, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash

import User
from SQL import ajouter_utilisateur

# ==========================================
# CONFIGURATION DE L'APPLICATION
# ==========================================
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "super_secret_key")

# Configuration de Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = "Veuillez vous connecter pour accéder à cette page."

# Initialisation de la webcam principale (0)
# Note : En mode debug, le reloader de Flask peut ouvrir la caméra deux fois.
camera = cv2.VideoCapture(0)


# ==========================================
# GESTION DES UTILISATEURS & SÉCURITÉ
# ==========================================
@login_manager.user_loader
def load_user(user_id):
    """Charge l'utilisateur pour Flask-Login."""
    return User.mock_database.get(user_id)


def admin_required(f):
    """Décorateur personnalisé pour restreindre l'accès aux administrateurs."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or getattr(current_user, 'role', None) != 'admin':
            flash("Accès refusé : cette page est réservée aux administrateurs.")
            return redirect(url_for('main_dashboard'))  # Renvoie sur le dashboard au lieu de bloquer sur une erreur 403
        return f(*args, **kwargs)
    return decorated_function


# ==========================================
# GÉNÉRATEUR VIDÉO (OPENCV)
# ==========================================
def gen_frames():
    """Générateur de flux d'images vidéo encodées en MJPEG."""
    while True:
        success, frame = camera.read()
        if not success:
            break
        
        ret, buffer = cv2.imencode('.jpg', frame)
        if not ret:
            continue
            
        frame_bytes = buffer.tobytes()
        yield (b'--frame\r\n'
            b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')


# ==========================================
# ROUTES D'AUTHENTIFICATION
# ==========================================
@app.route("/")
def home():
    """Page d'accueil publique (redirige vers /main si déjà connecté)."""
    if current_user.is_authenticated:
        return redirect(url_for('main_dashboard'))
        
    return '''
    <h1>Connexion sécurisée en HTTPS !</h1>
    <a href="/login"><button>Aller à la page de connexion</button></a>
    <br><br>
    <a href="/register"><button>Créer un compte</button></a>
    '''


@app.route('/login', methods=['GET', 'POST'])
def login():
    """Gère la connexion et redirige vers le dashboard principal."""
    if current_user.is_authenticated:
        return redirect(url_for('main_dashboard'))

    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        user = User.authenticate(username, password)
        
        if user:
            login_user(user)
            flash('Connexion réussie !')
            # Redirige vers la page demandée initialement ou vers /main par défaut
            next_page = request.args.get('next')
            return redirect(next_page or url_for('main_dashboard'))
        else:
            flash("Nom d'utilisateur ou mot de passe incorrect.")
            
    return render_template('login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    """Gère l'inscription d'un nouvel utilisateur."""
    if current_user.is_authenticated:
        return redirect(url_for('main_dashboard'))

    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        hashed_pw = generate_password_hash(password)
        ajouter_utilisateur(username,hashed_pw)
        
        flash('Compte créé avec succès ! Vous pouvez vous connecter.')
        return redirect(url_for('login'))
        
    return render_template('register.html')


@app.route('/logout')
@login_required
def logout():
    """Déconnecte l'utilisateur actif."""
    logout_user()
    flash('Vous avez été déconnecté.')
    return redirect(url_for('login'))


# ==========================================
# ROUTES PRINCIPALES & API (PROTÉGÉES)
# ==========================================
@app.route('/main')
@login_required
def main_dashboard():
    """Page principale accessible uniquement après connexion."""
    return render_template('index.html')


@app.route('/main/video_feed1')
@login_required
def video_feed1():
    """Flux vidéo de la caméra 1."""
    return Response(gen_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')


@app.route('/main/video_feed2')
@login_required
def video_feed2():
    """Flux vidéo de la caméra 2."""
    return Response(gen_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')


@app.route('/main/api/data')
@login_required
def get_data():
    """API renvoyant les données des capteurs au format JSON."""
    return jsonify({
        "capteur1": 24.5,
        "capteur2": 58.0,
        "graphique_etat": [12, 19, 15, 25, 22, 30]
    })


@app.route('/control')
@login_required
@admin_required
def control_panel():
    """Panneau de contrôle réservé aux administrateurs."""
    return "Bienvenue BG !"


# ==========================================
# LANCEMENT DU SERVEUR
# ==========================================
if __name__ == "__main__":
    # Attention : use_reloader=False évite que Flask n'ouvre deux fois la webcam avec cv2 en mode debug
    if os.path.exists('server.crt') and os.path.exists('server.key'):
        print("Lancement sur le serveur avec les vrais certificats...")
        app.run(host='0.0.0.0', port=5000, ssl_context=('server.crt', 'server.key'), debug=True, use_reloader=False)
    else:
        print("Certificats non trouvés, lancement en local avec certificat provisoire...")
        app.run(host='127.0.0.1', port=5000, ssl_context='adhoc', debug=True, use_reloader=False)