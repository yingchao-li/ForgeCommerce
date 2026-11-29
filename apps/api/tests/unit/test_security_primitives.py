import uuid

import jwt
import pytest

from forge_api.core.config import get_settings
from forge_api.core.errors import Unauthorized
from forge_api.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    sign_body,
    verify_password,
    verify_signature,
)


def test_token_roundtrip_carries_only_the_subject():
    uid = uuid.uuid4()
    token, _ = create_access_token(uid)
    claims = jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"])
    assert decode_access_token(token) == uid
    assert set(claims) == {"sub", "iat", "exp", "jti"}  # no role / tenant claims to forge


@pytest.mark.parametrize("make", [
    lambda s: jwt.encode({"sub": str(uuid.uuid4()), "exp": 9999999999}, "wrong-secret-wrong-secret-wrong-secret-1", algorithm="HS256"),
    lambda s: jwt.encode({"sub": str(uuid.uuid4()), "exp": 1}, s, algorithm="HS256"),               # expired
    lambda s: jwt.encode({"sub": "not-a-uuid", "exp": 9999999999}, s, algorithm="HS256"),
    lambda s: jwt.encode({"exp": 9999999999}, s, algorithm="HS256"),                                 # no subject
    lambda s: "garbage.token.value",
])
def test_bad_tokens_are_rejected(make):
    with pytest.raises(Unauthorized):
        decode_access_token(make(get_settings().jwt_secret))


def test_alg_none_token_is_rejected():
    forged = jwt.encode({"sub": str(uuid.uuid4()), "exp": 9999999999}, key=None, algorithm="none")
    with pytest.raises(Unauthorized):
        decode_access_token(forged)


def test_password_hashing():
    h = hash_password("correct horse")
    assert verify_password("correct horse", h) and not verify_password("wrong", h) and not verify_password("x", None)


def test_hmac_signature_verification():
    body = b'{"event_id":"1"}'
    sig = sign_body("secret", body)
    assert verify_signature("secret", body, sig)
    assert not verify_signature("secret", body + b" ", sig)
    assert not verify_signature("other", body, sig)
    assert not verify_signature("secret", body, None) and not verify_signature("", body, sig)
