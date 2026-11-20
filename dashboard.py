import time
import atexit
import sqlite3
import cv2
import numpy as np
from flask import Blueprint, request, render_template, redirect, url_for, flash, Response, jsonify
from flask_login import login_required
from camera import FlirOnePro
from user import modifier_role, lister_utilisateurs

dashboard_bp = Blueprint('dashboard', __name__)

# Initialisation des caméras
camera_pc = cv2.VideoCapture(0)
flir_cam = FlirOnePro()
flir_disponible = False

try:
    flir_cam.start()
    flir_disponible = True
    atexit.register(flir_cam.stop)
except Exception as e:
    print(f"[INFO] Caméra FLIR absente ({e})")


def creer_image_attente(texte):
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
            time.sleep(0.5)  # Limite à 2 images/sec si la caméra est absente
        else:
            time.sleep(0.04)  # Limite à ~25 images/sec en direct

        ret, buffer = cv2.imencode('.jpg', frame)
        if ret:
            yield b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n'


def gen_frames_thermique():
    """Génère le flux MJPEG continu de la caméra thermique FLIR (CAM2)."""
    while True:
        frame = flir_cam.get_thermal_frame() if flir_disponible else None
        if frame is None:
            frame = creer_image_attente("Camera FLIR non connectee")
            time.sleep(0.5)  # Évite de saturer le navigateur quand la FLIR est débranchée
        else:
            time.sleep(0.04)

        ret, buffer = cv2.imencode('.jpg', frame)
        if ret:
            yield b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n'


@dashboard_bp.route('/main')
@login_required
def main_dashboard():
    return render_template('index.html')


@dashboard_bp.route('/main/video_feed1')
@login_required
def video_feed1():
    return Response(gen_frames_pc(), mimetype='multipart/x-mixed-replace; boundary=frame')


@dashboard_bp.route('/main/video_feed2')
@login_required
def video_feed2():
    return Response(gen_frames_thermique(), mimetype='multipart/x-mixed-replace; boundary=frame')


@dashboard_bp.route('/main/api/data')
@login_required
def get_data():
    table_name = request.args.get('table', 'moteur').lower()
    if table_name not in ['moteur', 'meteo', 'acceleration', 'magneto']:
        table_name = 'moteur'

    conn = sqlite3.connect('mabase.db')
    conn.row_factory = sqlite3.Row
    try:
        avant_derniere = conn.execute(f'SELECT * FROM {table_name} ORDER BY CAST(ID AS INTEGER) DESC LIMIT 1 OFFSET 1').fetchone()
        lignes_graph = list(reversed(conn.execute(f'SELECT * FROM {table_name} ORDER BY CAST(ID AS INTEGER) DESC LIMIT 15').fetchall()))
    except Exception:
        avant_derniere, lignes_graph = None, []
    finally:
        conn.close()

    labels = [str(l['time']).split(' ')[-1][:8] if l['time'] else "" for l in lignes_graph]
    col_graph = {'moteur': 'vitesse', 'meteo': 'temperature', 'acceleration': 'X', 'magneto': 'X'}[table_name]
    valeurs = [float(l[col_graph]) if l[col_graph] is not None else 0 for l in lignes_graph]

    config = {
        'moteur': ("Vitesse moteur (RPM)", "Température Moteur", "Vitesse Moteur", 'temperature', "°C", 'vitesse', "RPM"),
        'meteo': ("Température (°C)", "Température", "Pression", 'temperature', "°C", 'pression', "hPa"),
        'acceleration': ("Accélération Axe X", "Accélération X", "Accélération Y", 'X', "m/s²", 'Y', "m/s²"),
        'magneto': ("Magnétomètre Axe X", "Champ X", "Champ Y", 'X', "µT", 'Y', "µT")
    }[table_name]

    cap1_val = f"{avant_derniere[config[3]]} {config[4]}" if avant_derniere else "--"
    cap2_val = f"{avant_derniere[config[5]]} {config[6]}" if avant_derniere else "--"

    return jsonify({
        "nom_table": table_name.upper(), "courbe_label": config[0],
        "graphique_labels": labels, "graphique_valeurs": valeurs,
        "cap1_titre": config[1], "cap1_valeur": cap1_val,
        "cap2_titre": config[2], "cap2_valeur": cap2_val
    })


@dashboard_bp.route('/control', methods=['GET', 'POST'])
@login_required
def control_panel():
    if request.method == 'POST':
        if modifier_role(request.form['username'], request.form['role']):
            flash("Rôle modifié !")
        else:
            flash("Utilisateur introuvable.")
        return redirect(url_for('dashboard.control_panel'))

    lignes_html = "".join([f"<li><b>{u[0]}</b> : {u[1]}</li>" for u in lister_utilisateurs()])
    return f'''
    <h1>Panneau Admin</h1><ul>{lignes_html}</ul>
    <form method="POST">
        <input type="text" name="username" placeholder="Identifiant" required>
        <select name="role"><option value="user">user</option><option value="admin">admin</option></select>
        <button type="submit">Mettre à jour</button>
    </form><br><a href="/main"><button>Retour</button></a>
    '''