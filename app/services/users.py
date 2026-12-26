from psycopg.errors import UniqueViolation
from werkzeug.security import generate_password_hash

from app.db.db import create_user, get_user_by_email


def register(name, email, password) -> int | None:
    """Create a user and return their id, or None if the email already has an account."""
    if get_user_by_email(email):  # also finds the same email in other capitals
        return None
    try:
        return create_user(name, email, generate_password_hash(password))
    except UniqueViolation:  # the same email signed up a moment ago
        return None
