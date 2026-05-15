from flask import (
    Flask,
    request,
    session,
    redirect,
    url_for,
    render_template,
    send_from_directory
)

import redis
import os

from werkzeug.utils import secure_filename
from datetime import datetime

# ---------------------------------------------------
# APP SETUP
# ---------------------------------------------------

app = Flask(__name__)

app.secret_key = 'minidrive-secret-key'

# ---------------------------------------------------
# REDIS CONNECTION
# ---------------------------------------------------

r = redis.Redis(
    host='redis',
    port=6379,
    decode_responses=True
)

# ---------------------------------------------------
# STORAGE CONFIG
# ---------------------------------------------------

UPLOAD_FOLDER = '/uploads'

ALLOWED_EXTENSIONS = {

    'txt',
    'pdf',

    'png',
    'jpg',
    'jpeg',
    'gif',

    'zip',
    'mp4',

    'doc',
    'docx',

    'ppt',
    'pptx',

    'xls',
    'xlsx',

    'csv',
    'py'
}

# ---------------------------------------------------
# FILE VALIDATION
# ---------------------------------------------------

def allowed_file(filename):

    return (
        '.' in filename
        and
        filename.rsplit('.', 1)[1].lower()
        in ALLOWED_EXTENSIONS
    )

# ---------------------------------------------------
# LOGIN
# ---------------------------------------------------

@app.route('/', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':

        username = request.form['username']
        password = request.form['password']

        stored_password = r.get(f'user:{username}')

        if stored_password and stored_password == password:

            session['user'] = username

            return redirect(
                url_for('dashboard')
            )

        return render_template(
            'login.html',
            error='Invalid credentials'
        )

    return render_template('login.html')

# ---------------------------------------------------
# REGISTER
# ---------------------------------------------------

@app.route('/register', methods=['GET', 'POST'])
def register():

    if request.method == 'POST':

        username = request.form['username']
        password = request.form['password']

        if r.exists(f'user:{username}'):

            return render_template(
                'register.html',
                error='Username already exists'
            )

        r.set(
            f'user:{username}',
            password
        )

        return redirect(
            url_for('login')
        )

    return render_template('register.html')

# ---------------------------------------------------
# LOGOUT
# ---------------------------------------------------

@app.route('/logout')
def logout():

    session.clear()

    return redirect(
        url_for('login')
    )

# ---------------------------------------------------
# DASHBOARD
# ---------------------------------------------------

@app.route('/dashboard')
def dashboard():

    if 'user' not in session:

        return redirect(
            url_for('login')
        )

    user = session['user']

    files = []

    keys = r.keys(f'file:{user}:*')

    for key in keys:

        meta = r.hgetall(key)

        files.append(meta)

    total = sum(
        int(f.get('size', 0))
        for f in files
    )

    return render_template(
        'dashboard.html',
        files=files,
        user=user,
        total=total
    )

# ---------------------------------------------------
# UPLOAD
# ---------------------------------------------------

@app.route('/upload', methods=['POST'])
def upload():

    if 'user' not in session:

        return redirect(
            url_for('login')
        )

    user = session['user']

    file = request.files.get('file')

    if not file:

        return redirect(
            url_for('dashboard')
        )

    if file.filename == '':

        return redirect(
            url_for('dashboard')
        )

    if file and allowed_file(file.filename):

        filename = secure_filename(
            file.filename
        )

        user_folder = os.path.join(
            UPLOAD_FOLDER,
            user
        )

        os.makedirs(
            user_folder,
            exist_ok=True
        )

        filepath = os.path.join(
            user_folder,
            filename
        )

        file.save(filepath)

        r.hset(

            f'file:{user}:{filename}',

            mapping={

                'filename': filename,

                'size': os.path.getsize(filepath),

                'uploaded': datetime.now().strftime(
                    '%Y-%m-%d %H:%M'
                ),

                'owner': user
            }
        )

    return redirect(
        url_for('dashboard')
    )

# ---------------------------------------------------
# DOWNLOAD
# ---------------------------------------------------

@app.route('/download/<filename>')
def download(filename):

    if 'user' not in session:

        return redirect(
            url_for('login')
        )

    user = session['user']

    return send_from_directory(

        os.path.join(
            UPLOAD_FOLDER,
            user
        ),

        filename,

        as_attachment=True
    )

# ---------------------------------------------------
# VIEW FILE
# ---------------------------------------------------

@app.route('/view/<filename>')
def view_file(filename):

    if 'user' not in session:

        return redirect(
            url_for('login')
        )

    user = session['user']

    return send_from_directory(

        os.path.join(
            UPLOAD_FOLDER,
            user
        ),

        filename,

        as_attachment=False
    )

# ---------------------------------------------------
# DELETE
# ---------------------------------------------------

@app.route('/delete/<filename>')
def delete(filename):

    if 'user' not in session:

        return redirect(
            url_for('login')
        )

    user = session['user']

    filepath = os.path.join(

        UPLOAD_FOLDER,
        user,
        filename
    )

    if os.path.exists(filepath):

        os.remove(filepath)

    r.delete(
        f'file:{user}:{filename}'
    )

    return redirect(
        url_for('dashboard')
    )

# ---------------------------------------------------
# MAIN
# ---------------------------------------------------

if __name__ == '__main__':

    app.run(
        host='0.0.0.0',
        port=5000,
        debug=True
    )