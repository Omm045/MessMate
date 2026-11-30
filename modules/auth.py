"""Login and users."""
from werkzeug.security import check_password_hash, generate_password_hash


def add_user(db, name, email, password, role, student_id=None, hostel=None, room=None):
    with db:
        cursor = db.execute(
            "INSERT INTO users (name, student_id, email, hostel, room, password_hash, role) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (name, student_id, email.lower(), hostel, room,
             generate_password_hash(password), role))
    return cursor.lastrowid


def check_login(db, email, password):
    user = db.execute("SELECT * FROM users WHERE email=?", (email.strip().lower(),)).fetchone()
    if user and check_password_hash(user["password_hash"], password):
        return user
    return None


def get_user(db, user_id):
    return db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
