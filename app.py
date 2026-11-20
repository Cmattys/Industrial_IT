import os
import atexit
import sqlite3
from functools import wraps

import cv2
import numpy as np
from flask import Flask, request, render_template, redirect, url_for, flash, abort, Response, jsonify
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash

# Modules locaux du projet HEAT-R
from camera import FlirOnePro
from user import ajouter_utilisateur, verif_utilisateur, get_user_by_id, modifier_role, lister_utilisateurs


# ==============================================================================
# 1. INITIALISATION DE L'APPLICATION & SÉCURITÉ
# ==============================================================================
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "super_secret_key")

# Configuration de la gestion des sessions utilisateurs (Flask-Login)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = "Veuillez vous connecter pour accéder à cette page."


# ==============================================================================
# 2. INITIALISATION DES CAMÉRAS (WEBCAM PC + FLIR ONE PRO)
# ==============================================================================
# Caméra 1 : Webcam intégrée du PC (index 0)
camera_pc = cv2.VideoCapture(0)

# Caméra 2 : Caméra thermique FLIR One Pro (démarrage non bloquant si absente)
flir_cam = FlirOnePro()
flir_disponible = False

try:
    flir_cam.start()
    flir_disponible = True
    atexit.register(flir_cam.stop)  # Libère proprement le port USB à l'arrêt de Flask
    print("[OK] Caméra FLIR One Pro connectée et initialisée.")
except Exception as e:
    print(f"[INFO] Caméra FLIR non détectée ({e}). Démarrage en mode dégradé.")


# ==============================================================================
# 3. MODÈLE UTILISATEUR & CONTRÔLE D'ACCÈS (RBAC)
# ==============================================================================
class User(UserMixin):
    """Représente un utilisateur connecté pour Flask-Login."""
    def __init__(self, id, username, password, role):
        self.id = id
        self.username = username
        self.password = password
        self.role = role


@login_manager.user_loader
def load_user(user_id):
    """Recharge l'objet User depuis SQLite à chaque requête authentifiée."""
    infos = get_user_by_id(user_id)
    if infos is not None:
        return User(infos[0], infos[1], infos[2], infos[3])
    return None


def admin_required(f):
    """Décorateur restreignant l'accès d'une route aux administrateurs uniquement."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if current_user.role != 'admin':
            abort(403)  # HTTP 403 Forbidden
        return f(*args, **kwargs)
    return decorated_function


# ==============================================================================
# 4. GÉNÉRATEURS DE FLUX VIDÉO (STREAMING MJPEG)
# ==============================================================================
def creer_image_attente(texte="Camera non disponible"):
    """Génère une image noire (320x240) affichant un message d'état."""
    img = np.zeros((240, 320, 3), dtype=np.uint8)
    cv2.putText(img, texte, (20, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
    return img


def gen_frames_pc():
    """Génère le flux MJPEG continu de la webcam intégrée (CAM1)."""
    while True:
        success, frame = camera_pc.read()
        if not success:
            frame = creer_image_attente("Webcam PC indisponible")

        ret, buffer = cv2.imencode('.jpg', frame)
        if not ret:
            continue

        yield (b'--frame\r\n'
            b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')


def gen_frames_thermique():
    """Génère le flux MJPEG continu de la caméra thermique FLIR (CAM2)."""
    while True:
        if flir_disponible:
            frame = flir_cam.get_thermal_frame()
            if frame is None:
                frame = creer_image_attente("Signal FLIR perdu...")
        else:
            frame = creer_image_attente("Camera FLIR non connectee")

        ret, buffer = cv2.imencode('.jpg', frame)
        if not ret:
            continue

        yield (b'--frame\r\n'
            b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')


# ==============================================================================
# 5. CONNEXION BASE DE DONNÉES (SQLITE)
# ==============================================================================
def get_db_connection():
    """Ouvre une connexion SQLite permettant d'accéder aux colonnes par leur nom."""
    conn = sqlite3.connect('mabase.db')
    conn.row_factory = sqlite3.Row
    return conn


# ==============================================================================
# 6. ROUTES D'AUTHENTIFICATION (PUBLIQUES)
# ==============================================================================
@app.route("/")
def home():
    """Page d'accueil : redirige vers le dashboard si l'utilisateur est déjà connecté."""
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
    """Gère le formulaire de connexion et ouvre la session utilisateur."""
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
    """Gère la création d'un nouveau compte avec hachage sécurisé du mot de passe."""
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
    """Ferme la session utilisateur en cours."""
    logout_user()
    flash('Vous avez été déconnecté.')
    return redirect(url_for('login'))


# ==============================================================================
# 7. ROUTES DU DASHBOARD & API CAPTEURS (PROTÉGÉES)
# ==============================================================================
@app.route('/main')
@login_required
def main_dashboard():
    """Affiche l'interface principale de supervision (caméras + graphiques)."""
    return render_template('index.html')


@app.route('/main/video_feed1')
@login_required
def video_feed1():
    """Route streaming pour CAM1 (Webcam intégrée)."""
    return Response(gen_frames_pc(), mimetype='multipart/x-mixed-replace; boundary=frame')


@app.route('/main/video_feed2')
@login_required
def video_feed2():
    """Route streaming pour CAM2 (Caméra thermique FLIR)."""
    return Response(gen_frames_thermique(), mimetype='multipart/x-mixed-replace; boundary=frame')


@app.route('/main/api/data')
@login_required
def get_data():
    """
    Endpoint JSON interrogé toutes les 2 secondes par Chart.js.
    Renvoie les 15 dernières mesures pour le graphique et l'avant-dernière mesure pour les cartes.
    """
    table_name = request.args.get('table', 'moteur').lower()

    # Liste blanche contre les injections SQL sur le nom de table
    tables_autorisees = ['moteur', 'meteo', 'acceleration', 'magneto']
    if table_name not in tables_autorisees:
        table_name = 'moteur'

    conn = get_db_connection()
    try:
        # Récupération de l'avant-dernière entrée enregistrée (OFFSET 1)
        ligne_avant_derniere = conn.execute(
            f'SELECT * FROM {table_name} ORDER BY CAST(ID AS INTEGER) DESC LIMIT 1 OFFSET 1'
        ).fetchone()

        # Récupération des 15 dernières mesures (remises dans l'ordre chronologique)
        lignes_graph = conn.execute(
            f'SELECT * FROM {table_name} ORDER BY CAST(ID AS INTEGER) DESC LIMIT 15'
        ).fetchall()
        lignes_graph = list(reversed(lignes_graph))
    except Exception as e:
        print(f"[ERREUR SQL] Table '{table_name}' : {e}")
        ligne_avant_derniere = None
        lignes_graph = []
    finally:
        conn.close()

    # Préparation des axes (temps et valeurs) pour le graphique
    labels_temps = []
    valeurs_graph = []

    for l in lignes_graph:
        t_brut = str(l['time']) if l['time'] else ""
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

    # Formatage des libellés et unités selon le capteur sélectionné
    courbe_label = ""
    cap1_titre, cap1_val = "Capteur 1", "--"
    cap2_titre, cap2_val = "Capteur 2", "--"

    if table_name == 'moteur':
        courbe_label = "Vitesse moteur (RPM)"
        cap1_titre, cap2_titre = "Température Moteur", "Vitesse Moteur"
        if ligne_avant_derniere:
            cap1_val = f"{ligne_avant_derniere['temperature']} °C"
            cap2_val = f"{ligne_avant_derniere['vitesse']} RPM"

    elif table_name == 'meteo':
        courbe_label = "Température (°C)"
        cap1_titre, cap2_titre = "Température", "Pression"
        if ligne_avant_derniere:
            cap1_val = f"{ligne_avant_derniere['temperature']} °C"
            cap2_val = f"{ligne_avant_derniere['pression']} hPa"

    elif table_name == 'acceleration':
        courbe_label = "Accélération Axe X"
        cap1_titre, cap2_titre = "Accélération X", "Accélération Y"
        if ligne_avant_derniere:
            cap1_val = f"{ligne_avant_derniere['X']} m/s²"
            cap2_val = f"{ligne_avant_derniere['Y']} m/s²"

    elif table_name == 'magneto':
        courbe_label = "Magnétomètre Axe X"
        cap1_titre, cap2_titre = "Champ X", "Champ Y"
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


# ==============================================================================
# 8. PANNEAU D'ADMINISTRATION
# ==============================================================================
@app.route('/control', methods=['GET', 'POST'])
@login_required
# @admin_required  # Décommenter pour réactiver la restriction admin stricte
def control_panel():
    """Permet de visualiser les utilisateurs inscrits et de modifier leurs rôles."""
    if request.method == 'POST':
        cible_user = request.form['username']
        nouveau_role = request.form['role']

        if modifier_role(cible_user, nouveau_role):
            flash(f"Rôle de {cible_user} modifié en {nouveau_role} !")
        else:
            flash("Utilisateur introuvable.")
        return redirect(url_for('control_panel'))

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


# ==============================================================================
# 9. POINT D'ENTRÉE & LANCEMENT DU SERVEUR HTTPS
# ==============================================================================
if __name__ == "__main__":
    # use_reloader=False évite de lancer le script deux fois et de bloquer les ports USB caméra
    if os.path.exists('server.crt') and os.path.exists('server.key'):
        print("[HTTPS] Démarrage sur le réseau local avec certificats SSL...")
        app.run(host='0.0.0.0', port=5000, ssl_context=('server.crt', 'server.key'), debug=True, use_reloader=False)
    else:
        print("[HTTPS] Certificats introuvables, démarrage en local avec certificat provisoire...")
        app.run(host='127.0.0.1', port=5000, ssl_context='adhoc', debug=True, use_reloader=False)