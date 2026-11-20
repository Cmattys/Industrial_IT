import subprocess
import time
import cv2

class FlirOnePro:
    # Il faut modifier le chemin quand il sera lancer sur la raspi
    def __init__(self, flir_dir="/home/mattys/Bureau/Etude/4A/flirone-v4l2", palette="palettes/Iron2.raw", idx_visible=4, idx_thermique=5):
        self.flir_dir = flir_dir
        self.palette = palette
        self.idx_visible = idx_visible
        self.idx_thermique = idx_thermique
        self.proc = None
        self.cap_visible = None
        self.cap_thermique = None

    def start(self):
        self.proc = subprocess.Popen(
            ["./flirone", self.palette],
            cwd=self.flir_dir,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        # Attente de la synchronisation initiale USB
        time.sleep(2.5)

        self.cap_visible = cv2.VideoCapture(self.idx_visible)
        self.cap_thermique = cv2.VideoCapture(self.idx_thermique)

        if not self.cap_thermique.isOpened():
            self.stop()
            raise RuntimeError("Impossible d'ouvrir le flux thermique. Vérifie que la caméra est allumée et que v4l2loopback est chargé.")

    def get_frames(self):
        """Retourne un tuple (frame_thermique, frame_visible) sous forme de matrices NumPy (OpenCV)."""
        ret_t, frame_t = self.cap_thermique.read()
        ret_v, frame_v = self.cap_visible.read()
        return (frame_t if ret_t else None), (frame_v if ret_v else None)

    def get_thermal_frame(self):
        """Retourne uniquement l'image thermique (ou None si erreur de lecture)."""
        ret, frame = self.cap_thermique.read()
        return frame if ret else None

    def stop(self):
        """Libère les caméras et arrête proprement le pilote USB."""
        if self.cap_thermique:
            self.cap_thermique.release()
        if self.cap_visible:
            self.cap_visible.release()
        if self.proc:
            self.proc.terminate()
            self.proc.wait()

    # Support du gestionnaire de contexte ('with FlirOnePro() as cam:')
    def __enter__(self):
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()