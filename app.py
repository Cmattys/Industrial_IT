import cv2
from flask import Flask, render_template, Response, jsonify

app = Flask(__name__)

# Initialisation de la webcam principale du PC (0)

camera = cv2.VideoCapture(0)


def gen_frames0():
    """Générateur de flux d'images vidéo."""
    while True:
        success, frame = camera.read()
        if not success:
            break
        else:
            # Encodage de l'image en JPEG
            ret, buffer = cv2.imencode('.jpg', frame)
            frame_bytes = buffer.tobytes()

            # Envoi du frame sous forme de flux multipart MJPEG
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
            

@app.route('/')
def index():
    return render_template('index.html')

# Routes du flux vidéo pour les cartes CAM1 et CAM2
@app.route('/video_feed1')
def video_feed1():
    return Response(gen_frames0(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/video_feed2')
def video_feed2():
    # Envoie le même flux webcam (ou changez la source si vous avez 2 caméras)
    return Response(gen_frames0(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/api/data')
def get_data():
    return jsonify({
        "capteur1": 24.5,
        "capteur2": 58.0,
        "graphique_etat": [12, 19, 15, 25, 22, 30]
    })

if __name__ == '__main__':
    app.run(debug=False)