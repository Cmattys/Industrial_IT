import sqlite3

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