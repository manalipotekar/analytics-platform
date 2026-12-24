import jwt
from sqlalchemy import select

import config
from db import engine, users


def authenticate(token):
    """Return the active user for a valid access token, else None."""
    try:
        claims = jwt.decode(token, config.JWT_SECRET, algorithms=["HS256"],
                            options={"require": ["exp", "user_id", "token_type"]})
    except jwt.InvalidTokenError:
        return None
    if claims["token_type"] != "access":
        return None
    with engine.connect() as conn:
        user = conn.execute(select(users.c.id, users.c.role, users.c.region_id, users.c.is_active)
                            .where(users.c.id == int(claims["user_id"]))).first()
    return user if user and user.is_active else None
