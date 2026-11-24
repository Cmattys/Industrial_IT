from Capteurs import moteurs
import sqlite3

Motor_ID = 10

Temperature = moteurs.getTemp(Motor_ID)
Vitesse = moteurs.getAccel(Motor_ID)
Couple= moteurs.getAccel(Motor_ID)

#la temperature est recupere sous forme d'un tableau donc il faut donner lid de la premiere case

Temperature = Temperature[0]
Vitesse = Vitesse[0]
Couple = Couple[0]


def writeMoteur(temperature, vitesse, couple):
    try:
        # Connexion à la base 
        connexion = sqlite3.connect('mabase.db')
        curseur = connexion.cursor()

        requete = """
        INSERT INTO moteur (temperature, vitesse, couple) 
        VALUES (?, ?, ?)
        """

        
        curseur.execute(requete, (temperature, vitesse, couple))

        
        connexion.commit()
        print("Données enregistrées avec succès.")

    except sqlite3.Error as erreur:
        print(f"Erreur SQLite : {erreur}")

    finally:
        # Fermeture propre de la connexion
        if connexion:
            connexion.close()

writeMoteur(Temperature, Vitesse, Couple)