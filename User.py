from flask_login import UserMixin

class User(UserMixin):
    def __init__(self, id, username, password, role):
        self.id = id
        self.username = username
        self.password = password
        self.role = role


# Création de la fausse base de données (avec les bons paramètres)
mock_database = {
    "1": User(id="1", username="Mattys", password="tati", role="admin"),
    "2": User(id="2", username="invite", password="azerty123", role="user")
}

def authenticate(username_saisi, password_saisi):
    for user in mock_database.values():
        if user.username == username_saisi and user.password == password_saisi:
            return user
    return None