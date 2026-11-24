from Capteurs import moteurs

valeur = moteurs.getTemp(10)

for i in valeur:
    print(i)