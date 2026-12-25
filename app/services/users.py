from psycopg.errors import UniqueViolation
from werkzeug.security import generate_password_hash

from app.db.db import create_user


def register(name, email, password):
    try:
        user_id = create_user(name, email, generate_password_hash(password))
    except UniqueViolation:
        return "An account with that email already exists."
    return f"success: {user_id} created"
