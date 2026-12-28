from app.domain.invitations import TOKEN_TTL_DAYS, generate_token, hash_token


def test_token_has_enough_entropy():
    token = generate_token()

    assert len(token) >= 22
    assert generate_token() != generate_token()


def test_hash_is_stable_and_not_plaintext():
    token = "secret-token"

    digest = hash_token(token)

    assert digest == hash_token(token)
    assert token not in digest
    assert len(digest) == 64


def test_ttl_is_seven_days():
    assert TOKEN_TTL_DAYS == 7
