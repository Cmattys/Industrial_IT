from datetime import datetime
import sqlite3
import random as rand
conn = sqlite3.connect('mydatabase.db')
print("SQLite version:", sqlite3.sqlite_version)

# Connexion à la base de données
for i in range(100) :
    a = rand.randint (0 , 100)
    b = rand.randint (0 , 100)
    c = rand.randint (0 , 100)
    time = datetime.now()
    with sqlite3.connect('mabase.db') as connexion:
        curseur = connexion.cursor()
    
        curseur.execute(
            "INSERT INTO Magneto (X,Y,Z,time) VALUES (?, ?, ?,?)", 
            (a, b , c , time)
        )
        print("Donnée insérée avec succès.")
   



# 1. Connexion à la base de données (remplacez 'ma_base.db' par le chemin de votre fichier)
with sqlite3.connect('mabase.db') as connexion:
    curseur = connexion.cursor()
    
    
    curseur.execute("SELECT id, X, Y FROM magneto")
    
    # 3. Récupération et affichage de tous les résultats
    resultats = curseur.fetchall()
    
    for ligne in resultats:
       print(ligne)
