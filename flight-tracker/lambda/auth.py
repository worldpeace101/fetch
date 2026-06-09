import jwt

class AuthError(Exception):
    pass

def verify_jwt(token: str, secret: str) -> str:
    try:
        payload = jwt.decode(token, secret, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise AuthError("Token expired")
    except jwt.InvalidTokenError as e:
        raise AuthError(f"Invalid token: {e}")
    sub = payload.get("sub")
    if not sub:
        raise AuthError("Token missing sub claim")
    return sub
