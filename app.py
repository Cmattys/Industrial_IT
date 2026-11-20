import os
import sqlite3
from functools import wraps
import cv2
from flask import Flask, request, render_template, redirect, url_for, flash, abort, Response, jsonify
from flask_login import LoginManager,UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash
from camera import FlirOnePro
import atexit

from user import ajouter_utilisateur, verif_utilisateur, get_user_by_id, modifier_role, lister_utilisateurs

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
camera = cv2.VideoCapture(0)
# 1. Initialiser et démarrer la FLIR One Pro une seule fois au lancement du serveur
flir_cam = FlirOnePro()
flir_cam.start()

# Fermer proprement le pilote USB à l'arrêt de Flask (Ctrl+C)
atexit.register(flir_cam.stop)

class User(UserMixin):
    def __init__(self, id, username, password, role):
        self.id = id
        self.username = username
        self.password = password
        self.role = role

# ==========================================
# GESTION DES UTILISATEURS & SÉCURITÉ
# ==========================================
@login_manager.user_loader
def load_user(user_id):
    """Charge l'utilisateur depuis SQLite pour Flask-Login à chaque changement de page."""
    infos = get_user_by_id(user_id)
    if infos is not None:
        return User(infos[0], infos[1], infos[2], infos[3])
    return None


def admin_required(f):
    """Décorateur personnalisé pour restreindre l'accès aux administrateurs."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if current_user.role != 'admin':
            abort(403)  # Accès interdit
        return f(*args, **kwargs)
    return decorated_function


# ==========================================
# GÉNÉRATEUR VIDÉO (OPENCV)
# ==========================================
def gen_frames():
    """Flux de la webcam intégrée du PC."""
    while True:
        success, frame = camera.read()
        if not success:
            continue
        ret, buffer = cv2.imencode('.jpg', frame)
        if not ret:
            continue
        yield (b'--frame\r\n'
            b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')


def gen_frames_thermique():
    """Flux de la caméra thermique FLIR."""
    while True:
        frame = flir_cam.get_thermal_frame()
        if frame is None:
            continue
        ret, buffer = cv2.imencode('.jpg', frame)
        if not ret:
            continue
        yield (b'--frame\r\n'
            b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')


# ==========================================
# RÉCUPÉRATION DES VALEURS DE LA BASE DE DONNÉES
# ==========================================
def get_db_connection():
    conn = sqlite3.connect('mabase.db')
    conn.row_factory = sqlite3.Row 
    return conn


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
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        infos_user = verif_utilisateur(username, password)

        if infos_user is not None:
            user = User(infos_user[0], infos_user[1], infos_user[2], infos_user[3])
            login_user(user)
            flash('Connexion réussie !')
            return redirect(url_for('main_dashboard')) 
        else:
            flash("Nom d'utilisateur ou mot de passe incorrect")
            
    return render_template('login.html')



@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        hashed_pw = generate_password_hash(password)
        ajouter_utilisateur(username, hashed_pw)
        
        flash('Compte créé avec succès !')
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
    return Response(gen_frames_thermique(), mimetype='multipart/x-mixed-replace; boundary=frame')


@app.route('/main/api/data')
@login_required
def get_data():
    """API renvoyant l'avant-dernière valeur et l'historique temporel d'une table."""
    table_name = request.args.get('table', 'moteur').lower()
    
    # Sécurisation : seules les tables connues de la base sont autorisées
    tables_autorisees = ['moteur', 'meteo', 'acceleration', 'magneto']
    if table_name not in tables_autorisees:
        table_name = 'moteur'

    conn = get_db_connection()
    try:
        # 1. Récupérer l'AVANT-DERNIÈRE ligne (OFFSET 1)
        ligne_avant_derniere = conn.execute(
            f'SELECT * FROM {table_name} ORDER BY CAST(ID AS INTEGER) DESC LIMIT 1 OFFSET 1'
        ).fetchone()

        # 2. Récupérer les 15 dernières lignes pour tracer le graphique
        lignes_graph = conn.execute(
            f'SELECT * FROM {table_name} ORDER BY CAST(ID AS INTEGER) DESC LIMIT 15'
        ).fetchall()
        lignes_graph = list(reversed(lignes_graph))
    except Exception as e:
        print(f"Erreur SQL sur la table {table_name} : {e}")
        ligne_avant_derniere = None
        lignes_graph = []
    finally:
        conn.close()

    # Configuration des colonnes selon la table sélectionnée
    labels_temps = []
    valeurs_graph = []
    courbe_label = ""
    
    cap1_titre, cap1_val = "Capteur 1", "--"
    cap2_titre, cap2_val = "Capteur 2", "--"

    for l in lignes_graph:
        # Extraction propre de l'heure depuis la colonne 'time'
        t_brut = str(l['time']) if l['time'] else ""
        # Si le format est "YYYY-MM-DD HH:MM:SS.xxx", on isole la partie heure
        heure = t_brut.split(' ')[-1][:8] if ' ' in t_brut else t_brut
        labels_temps.append(heure)

        try:
            if table_name == 'moteur':
                valeurs_graph.append(float(l['vitesse']))
            elif table_name == 'meteo':
                valeurs_graph.append(float(l['temperature']))
            elif table_name in ['acceleration', 'magneto']:
                valeurs_graph.append(float(l['X']))
        except (ValueError, TypeError):
            valeurs_graph.append(0)

    # Remplissage des deux cartes inférieures avec l'avant-dernière valeur
    if table_name == 'moteur':
        courbe_label = "Vitesse moteur (RPM)"
        cap1_titre = "Température Moteur"
        cap2_titre = "Vitesse Moteur"
        if ligne_avant_derniere:
            cap1_val = f"{ligne_avant_derniere['temperature']} °C"
            cap2_val = f"{ligne_avant_derniere['vitesse']} RPM"

    elif table_name == 'meteo':
        courbe_label = "Température (°C)"
        cap1_titre = "Température"
        cap2_titre = "Pression"
        if ligne_avant_derniere:
            cap1_val = f"{ligne_avant_derniere['temperature']} °C"
            cap2_val = f"{ligne_avant_derniere['pression']} hPa"

    elif table_name == 'acceleration':
        courbe_label = "Accélération Axe X"
        cap1_titre = "Accélération X"
        cap2_titre = "Accélération Y"
        if ligne_avant_derniere:
            cap1_val = f"{ligne_avant_derniere['X']} m/s²"
            cap2_val = f"{ligne_avant_derniere['Y']} m/s²"

    elif table_name == 'magneto':
        courbe_label = "Magnétomètre Axe X"
        cap1_titre = "Champ X"
        cap2_titre = "Champ Y"
        if ligne_avant_derniere:
            cap1_val = f"{ligne_avant_derniere['X']} µT"
            cap2_val = f"{ligne_avant_derniere['Y']} µT"

    return jsonify({
        "nom_table": table_name.upper(),
        "courbe_label": courbe_label,
        "graphique_labels": labels_temps,
        "graphique_valeurs": valeurs_graph,
        "cap1_titre": cap1_titre,
        "cap1_valeur": cap1_val,
        "cap2_titre": cap2_titre,
        "cap2_valeur": cap2_val
    })


@app.route('/control', methods=['GET', 'POST'])
@login_required
#@admin_required
def control_panel():
    # Si tu soumets le formulaire sur la page, on met à jour le rôle
    if request.method == 'POST':
        cible_user = request.form['username']
        nouveau_role = request.form['role']
        
        if modifier_role(cible_user, nouveau_role):
            flash(f"Rôle de {cible_user} modifié en {nouveau_role} !")
        else:
            flash("Utilisateur introuvable.")
        return redirect(url_for('control_panel'))

    # En GET, on récupère la liste des utilisateurs pour l'afficher
    utilisateurs = lister_utilisateurs()
    
    lignes_html = "".join([f"<li><b>{u[0]}</b> : {u[1]}</li>" for u in utilisateurs])

    return f'''
    <h1>Bienvenue BG ! (Panneau Admin)</h1>
    
    <h3>Utilisateurs actuels :</h3>
    <ul>{lignes_html}</ul>

    <h3>Modifier un rôle :</h3>
    <form method="POST">
        <input type="text" name="username" placeholder="Identifiant" required>
        <select name="role">
            <option value="user">user</option>
            <option value="admin">admin</option>
        </select>
        <button type="submit">Mettre à jour</button>
    </form>
    <br>
    <a href="/main"><button>Retour à l'accueil</button></a>
    '''


# ==========================================
# LANCEMENT DU SERVEUR
# ==========================================
if __name__ == "__main__":
    if os.path.exists('server.crt') and os.path.exists('server.key'):
        print("Lancement sur le serveur avec les vrais certificats...")
        app.run(host='0.0.0.0', port=5000, ssl_context=('server.crt', 'server.key'), debug=True, use_reloader=False)
    else:
        print("Certificats non trouvés, lancement en local avec certificat provisoire...")
        app.run(host='127.0.0.1', port=5000, ssl_context='adhoc', debug=True, use_reloader=False)