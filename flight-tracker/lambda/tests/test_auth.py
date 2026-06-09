import time
import jwt
import pytest
from auth import verify_jwt, AuthError

SECRET = "test-secret-1234567890abcdef"

def _make_token(sub="user-123", exp_offset=3600, secret=SECRET):
    payload = {"sub": sub, "exp": int(time.time()) + exp_offset}
    return jwt.encode(payload, secret, algorithm="HS256")

def test_valid_jwt_returns_user_id():
    token = _make_token()
    user_id = verify_jwt(token, SECRET)
    assert user_id == "user-123"

def test_expired_jwt_raises():
    token = _make_token(exp_offset=-10)
    with pytest.raises(AuthError, match="expired"):
        verify_jwt(token, SECRET)

def test_wrong_secret_raises():
    token = _make_token(secret="wrong-secret")
    with pytest.raises(AuthError):
        verify_jwt(token, SECRET)

def test_missing_sub_raises():
    payload = {"exp": int(time.time()) + 3600}
    token = jwt.encode(payload, SECRET, algorithm="HS256")
    with pytest.raises(AuthError, match="sub"):
        verify_jwt(token, SECRET)
