from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import sqlite3
import os

app = Flask(__name__)
app.secret_key = 'dlp_secret_key_2025'
app.config['UPLOAD_FOLDER'] = os.path.join('static', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50MB max
ALLOWED_EXTENSIONS = {'pdf', 'epub', 'docx'}

DB_PATH = os.path.join('instance', 'library.db')

# ─── DB INIT ────────────────────────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT DEFAULT 'user',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    cur.execute('''CREATE TABLE IF NOT EXISTS books (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        author TEXT NOT NULL,
        category TEXT NOT NULL,
        description TEXT,
        filename TEXT,
        cover TEXT,
        uploaded_by INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (uploaded_by) REFERENCES users(id)
    )''')

    cur.execute('''CREATE TABLE IF NOT EXISTS borrow_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        book_id INTEGER,
        borrowed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (book_id) REFERENCES books(id)
    )''')

    # Default admin
    existing = cur.execute("SELECT * FROM users WHERE role='admin'").fetchone()
    if not existing:
        cur.execute("INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)",
            ('Admin', 'admin@dlp.com', generate_password_hash('admin123'), 'admin'))

    conn.commit()
    conn.close()

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ─── AUTH ────────────────────────────────────────────────────────────────────

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name'].strip()
        email = request.form['email'].strip()
        password = request.form['password']
        confirm = request.form['confirm_password']

        if password != confirm:
            flash('Passwords do not match.', 'error')
            return render_template('register.html')

        conn = get_db()
        existing = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if existing:
            flash('Email already registered.', 'error')
            conn.close()
            return render_template('register.html')

        conn.execute("INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
            (name, email, generate_password_hash(password)))
        conn.commit()
        conn.close()
        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email'].strip()
        password = request.form['password']

        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        conn.close()

        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            session['user_role'] = user['role']
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password.', 'error')

    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# ─── DASHBOARD ───────────────────────────────────────────────────────────────

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db()
    books = conn.execute("SELECT * FROM books ORDER BY created_at DESC LIMIT 6").fetchall()
    total_books = conn.execute("SELECT COUNT(*) FROM books").fetchone()[0]
    total_users = conn.execute("SELECT COUNT(*) FROM users WHERE role='user'").fetchone()[0]
    total_borrows = conn.execute("SELECT COUNT(*) FROM borrow_records").fetchone()[0]
    categories = conn.execute("SELECT DISTINCT category FROM books").fetchall()
    conn.close()

    return render_template('dashboard.html',
        books=books,
        total_books=total_books,
        total_users=total_users,
        total_borrows=total_borrows,
        categories=categories
    )

# ─── BOOKS ───────────────────────────────────────────────────────────────────

@app.route('/books')
def books():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    search = request.args.get('search', '')
    category = request.args.get('category', '')

    conn = get_db()
    query = "SELECT * FROM books WHERE 1=1"
    params = []

    if search:
        query += " AND (title LIKE ? OR author LIKE ?)"
        params += [f'%{search}%', f'%{search}%']
    if category:
        query += " AND category=?"
        params.append(category)

    query += " ORDER BY created_at DESC"
    books = conn.execute(query, params).fetchall()
    categories = conn.execute("SELECT DISTINCT category FROM books").fetchall()
    conn.close()

    return render_template('books.html', books=books, categories=categories,
                           search=search, selected_category=category)

@app.route('/books/<int:book_id>')
def book_detail(book_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db()
    book = conn.execute("SELECT * FROM books WHERE id=?", (book_id,)).fetchone()
    conn.close()

    if not book:
        flash('Book not found.', 'error')
        return redirect(url_for('books'))

    return render_template('book_detail.html', book=book)

@app.route('/books/download/<int:book_id>')
def download_book(book_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db()
    book = conn.execute("SELECT * FROM books WHERE id=?", (book_id,)).fetchone()

    # Log borrow record
    conn.execute("INSERT INTO borrow_records (user_id, book_id) VALUES (?, ?)",
        (session['user_id'], book_id))
    conn.commit()
    conn.close()

    return send_from_directory(app.config['UPLOAD_FOLDER'], book['filename'], as_attachment=True)

# ─── ADMIN ───────────────────────────────────────────────────────────────────

@app.route('/admin')
def admin_dashboard():
    if session.get('user_role') != 'admin':
        flash('Access denied.', 'error')
        return redirect(url_for('dashboard'))

    conn = get_db()
    total_books = conn.execute("SELECT COUNT(*) FROM books").fetchone()[0]
    total_users = conn.execute("SELECT COUNT(*) FROM users WHERE role='user'").fetchone()[0]
    total_borrows = conn.execute("SELECT COUNT(*) FROM borrow_records").fetchone()[0]
    recent_books = conn.execute("SELECT * FROM books ORDER BY created_at DESC LIMIT 5").fetchall()
    recent_users = conn.execute("SELECT * FROM users WHERE role='user' ORDER BY created_at DESC LIMIT 5").fetchall()
    conn.close()

    return render_template('admin_dashboard.html',
        total_books=total_books,
        total_users=total_users,
        total_borrows=total_borrows,
        recent_books=recent_books,
        recent_users=recent_users
    )

@app.route('/admin/books')
def admin_books():
    if session.get('user_role') != 'admin':
        return redirect(url_for('dashboard'))

    conn = get_db()
    books = conn.execute("SELECT * FROM books ORDER BY created_at DESC").fetchall()
    conn.close()
    return render_template('admin_books.html', books=books)

@app.route('/admin/books/add', methods=['GET', 'POST'])
def add_book():
    if session.get('user_role') != 'admin':
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        title = request.form['title'].strip()
        author = request.form['author'].strip()
        category = request.form['category'].strip()
        description = request.form.get('description', '').strip()
        file = request.files.get('book_file')

        if not file or not allowed_file(file.filename):
            flash('Please upload a valid file (PDF, EPUB, DOCX).', 'error')
            return render_template('add_book.html')

        filename = secure_filename(file.filename)
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

        conn = get_db()
        conn.execute("INSERT INTO books (title, author, category, description, filename, uploaded_by) VALUES (?, ?, ?, ?, ?, ?)",
            (title, author, category, description, filename, session['user_id']))
        conn.commit()
        conn.close()

        flash('Book added successfully!', 'success')
        return redirect(url_for('admin_books'))

    return render_template('add_book.html')

@app.route('/admin/books/edit/<int:book_id>', methods=['GET', 'POST'])
def edit_book(book_id):
    if session.get('user_role') != 'admin':
        return redirect(url_for('dashboard'))

    conn = get_db()
    book = conn.execute("SELECT * FROM books WHERE id=?", (book_id,)).fetchone()

    if request.method == 'POST':
        title = request.form['title'].strip()
        author = request.form['author'].strip()
        category = request.form['category'].strip()
        description = request.form.get('description', '').strip()

        conn.execute("UPDATE books SET title=?, author=?, category=?, description=? WHERE id=?",
            (title, author, category, description, book_id))
        conn.commit()
        conn.close()
        flash('Book updated successfully!', 'success')
        return redirect(url_for('admin_books'))

    conn.close()
    return render_template('edit_book.html', book=book)

@app.route('/admin/books/delete/<int:book_id>', methods=['POST'])
def delete_book(book_id):
    if session.get('user_role') != 'admin':
        return redirect(url_for('dashboard'))

    conn = get_db()
    book = conn.execute("SELECT * FROM books WHERE id=?", (book_id,)).fetchone()
    if book and book['filename']:
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], book['filename'])
        if os.path.exists(filepath):
            os.remove(filepath)
    conn.execute("DELETE FROM books WHERE id=?", (book_id,))
    conn.commit()
    conn.close()
    flash('Book deleted.', 'success')
    return redirect(url_for('admin_books'))

@app.route('/admin/users')
def admin_users():
    if session.get('user_role') != 'admin':
        return redirect(url_for('dashboard'))

    conn = get_db()
    users = conn.execute("SELECT * FROM users ORDER BY created_at DESC").fetchall()
    conn.close()
    return render_template('admin_users.html', users=users)

@app.route('/admin/users/delete/<int:user_id>', methods=['POST'])
def delete_user(user_id):
    if session.get('user_role') != 'admin':
        return redirect(url_for('dashboard'))

    conn = get_db()
    conn.execute("DELETE FROM users WHERE id=? AND role!='admin'", (user_id,))
    conn.commit()
    conn.close()
    flash('User removed.', 'success')
    return redirect(url_for('admin_users'))

# Initialize DB on startup (needed for Render)
init_db()

if __name__ == '__main__':
    app.run(debug=False)
