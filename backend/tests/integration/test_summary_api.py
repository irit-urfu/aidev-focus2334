BUDGET_URL = "/api/v1/trips/trip_kazan/budget"
SUMMARY_URL = "/api/v1/trips/trip_kazan/summary"
ACTIVITIES_URL = "/api/v1/trips/trip_kazan/days/2027-03-12/activities"
EXPENSES_URL = "/api/v1/trips/trip_kazan/expenses"


def set_budget(client, **overrides):
    data = {
        "budget_minor": 3000000,
        "limits": [{"category_code": "food", "limit_minor": 1000000}],
    }
    data.update(overrides)
    response = client.put(BUDGET_URL, json=data)
    assert response.status_code == 200, response.text
    return response.json()


def test_summary_without_budget(client, seeded):
    response = client.get(SUMMARY_URL)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["budget_minor"] is None
    assert body["budget_left_minor"] is None
    assert body["warnings"] == []


def test_summary_budget_and_limits(client, seeded_expenses):
    set_budget(client)

    body = client.get(SUMMARY_URL).json()

    assert body["spent_minor"] == 420000
    assert body["budget_left_minor"] == 2580000
    food = {item["code"]: item for item in body["categories"]}["food"]
    assert food["spent_minor"] == 300000
    assert food["left_minor"] == 700000
    assert body["warnings"] == []


def test_summary_day_plan(client, seeded):
    set_budget(client)
    client.post(
        ACTIVITIES_URL,
        json={
            "title": "Кремль",
            "time": "10:00",
            "place": None,
            "planned_cost_minor": 70000,
            "category_code": "excursions",
        },
    )
    client.post(
        ACTIVITIES_URL,
        json={
            "title": "Обед",
            "time": "13:00",
            "place": None,
            "planned_cost_minor": 120000,
            "category_code": "food",
        },
    )

    body = client.get(f"{SUMMARY_URL}?date=2027-03-12").json()

    assert body["day_plan"]["date"] == "2027-03-12"
    assert body["day_plan"]["planned_minor"] == 190000


def test_summary_warns_on_budget_exceeded(client, seeded_expenses):
    set_budget(client, budget_minor=100000)

    body = client.get(SUMMARY_URL).json()

    assert any("бюджет" in warning.lower() for warning in body["warnings"])


def test_summary_warns_on_limit_exceeded(client, seeded_expenses):
    set_budget(
        client,
        budget_minor=3000000,
        limits=[{"category_code": "food", "limit_minor": 100000}],
    )

    body = client.get(SUMMARY_URL).json()

    assert any("Еда" in warning for warning in body["warnings"])


def test_expense_response_has_warnings(client, seeded_expenses):
    set_budget(client, budget_minor=100000)

    response = client.post(
        EXPENSES_URL,
        json={
            "amount_minor": 100000,
            "payer_member_id": "anya",
            "category_code": "food",
            "day": "2027-03-12",
            "split_member_ids": ["anya", "boris"],
        },
    )

    assert response.status_code == 201, response.text
    assert response.json()["warnings"] != []


def test_summary_outsider_404(client, seeded, current_user):
    current_user["id"] = "gleb"

    response = client.get(SUMMARY_URL)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_summary_without_token_401(anon_client, seeded):
    response = anon_client.get(SUMMARY_URL)

    assert response.status_code == 401
