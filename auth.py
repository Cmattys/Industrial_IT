from functools import wraps
from flask import Blueprint, request, render_template, redirect, url_for, flash, abort
from flask_login import UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash
from user import ajouter_utilisateur, verif_utilisateur, get_user_by_id

auth_bp = Blueprint('auth', __name__)

class User(UserMixin):
    def __init__(self, id, username, password, role):
        self.id = id
        self.username = username
        self.password = password
        self.role = role

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if current_user.role != 'admin':
            abort(403)
        return f(*args, **kwargs)
    return decorated_function

@auth_bp.route("/")
def home():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard.main_dashboard'))
    return '''
    <h1>Connexion sécurisée en HTTPS !</h1>
    <a href="/login"><button>Aller à la page de connexion</button></a><br><br>
    <a href="/register"><button>Créer un compte</button></a>
    '''

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        infos = verif_utilisateur(request.form['username'], request.form['password'])
        if infos:
            login_user(User(*infos))
            return redirect(url_for('dashboard.main_dashboard'))
        flash("Nom d'utilisateur ou mot de passe incorrect")
    return render_template('login.html')

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        ajouter_utilisateur(request.form['username'], generate_password_hash(request.form['password']))
        flash('Compte créé avec succès !')
        return redirect(url_for('auth.login'))
    return render_template('register.html')

@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('auth.login'))