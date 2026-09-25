from flask import Flask, request, render_template, redirect, url_for, session

app = Flask(__name__)
app.secret_key = "super_secret_key"  # Nécessaire pour utiliser session

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        # Redirige peu importe ce qui est saisi
        session['user'] = username
        return redirect(url_for('hello'))

    return render_template('login.html')

@app.route('/hello')
def hello():
    user = session.get('user', 'inconnu')
    return f"<h1>Hello World ! (Connecté en tant que : {user})</h1>"

if __name__ == '__main__':
    app.run(debug=True)