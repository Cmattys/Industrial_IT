import sqlite3
from werkzeug.security import check_password_hash

def ajouter_utilisateur(identifiant, mot_de_passe_hash, role="utilisateur"):
    conn = None 
    try:
        conn = sqlite3.connect('mabase.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO utilisateur (identifiant, mdp, role) 
            VALUES (?, ?, ?)
        ''', (identifiant, mot_de_passe_hash, role))
        
        conn.commit()
        
    finally:
        if conn:
            conn.close()


def verif_utilisateur(identifiant, mot_de_passe_clair):
    conn = None
    try:
        conn = sqlite3.connect('mabase.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT ID, identifiant, mdp, role FROM utilisateur 
            WHERE identifiant = ?
        ''', (identifiant,))
        
        resultat = cursor.fetchone()
        
        # resultat[0] = id, resultat[1] = identifiant, resultat[2] = mdp haché, resultat[3] = role
        if resultat is not None and check_password_hash(resultat[2], mot_de_passe_clair):
            return resultat  # On renvoie le tuple (id, identifiant, mdp, role)
            
        return None
        
    finally:
        if conn:
            conn.close()

def get_user_by_id(user_id):
    conn = None
    try:
        conn = sqlite3.connect('mabase.db')
        cursor = conn.cursor()
        cursor.execute('''
            SELECT ID, identifiant, mdp, role FROM utilisateur 
            WHERE ID = ?
        ''', (user_id,))
        return cursor.fetchone()
    finally:
        if conn:
            conn.close()

def lister_utilisateurs():
    conn = None
    try:
        conn = sqlite3.connect('mabase.db')
        cursor = conn.cursor()
        cursor.execute("SELECT identifiant, role FROM utilisateur")
        return cursor.fetchall()
    finally:
        if conn:
            conn.close()

def modifier_role(identifiant, nouveau_role):
    conn = None
    try:
        conn = sqlite3.connect('mabase.db')
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE utilisateur 
            SET role = ? 
            WHERE identifiant = ?
        ''', (nouveau_role, identifiant))
        conn.commit()
        return cursor.rowcount > 0
    finally:
        if conn:
            conn.close()