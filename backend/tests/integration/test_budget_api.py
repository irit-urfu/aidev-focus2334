BUDGET_URL = "/api/v1/trips/trip_kazan/budget"


def payload(**overrides):
    data = {
        "budget_minor": 3000000,
        "limits": [{"category_code": "food", "limit_minor": 1000000}],
    }
    data.update(overrides)
    return data


def test_owner_sets_budget(client, seeded):
    response = client.put(BUDGET_URL, json=payload())

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["budget_minor"] == 3000000
    assert body["limits"][0]["category_code"] == "food"
    assert body["limits"][0]["limit_minor"] == 1000000


def test_member_cannot_set_budget(client, seeded, current_user):
    current_user["id"] = "boris"

    response = client.put(BUDGET_URL, json=payload())

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_outsider_gets_404_without_data(client, seeded, current_user):
    current_user["id"] = "gleb"

    response = client.put(BUDGET_URL, json=payload())

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_negative_budget_rejected(client, seeded):
    response = client.put(BUDGET_URL, json=payload(budget_minor=-1))

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_failed"


def test_fractional_budget_rejected(client, seeded):
    response = client.put(BUDGET_URL, json=payload(budget_minor=1.5))

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_failed"


def test_unknown_category_rejected(client, seeded):
    response = client.put(
        BUDGET_URL,
        json=payload(limits=[{"category_code": "unknown", "limit_minor": 100}]),
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_failed"


def test_budget_without_token_401(anon_client, seeded):
    response = anon_client.put(BUDGET_URL, json=payload())

    assert response.status_code == 401
