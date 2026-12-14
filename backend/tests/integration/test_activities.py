DAY_URL = "/api/v1/trips/trip_kazan/days/2027-03-12"
ACTIVITIES_URL = f"{DAY_URL}/activities"
ORDER_URL = f"{ACTIVITIES_URL}/order"
CATEGORIES_URL = "/api/v1/categories"


def activity_payload(**overrides):
    data = {
        "title": "Казанский кремль",
        "time": "10:00",
        "place": "ул. Кремлёвская",
        "planned_cost_minor": 70000,
        "category_code": "excursions",
    }
    data.update(overrides)
    return data


def create_activity(client, **overrides):
    response = client.post(ACTIVITIES_URL, json=activity_payload(**overrides))
    assert response.status_code == 201, response.text
    return response.json()


def first_field(response):
    return response.json()["error"]["fields"][0]


def test_categories_list(client, seeded):
    response = client.get(CATEGORIES_URL)

    assert response.status_code == 200
    codes = [item["code"] for item in response.json()["categories"]]
    assert "food" in codes
    assert "excursions" in codes


def test_add_activity_saves_fields(client, seeded):
    body = create_activity(client)

    assert body["title"] == "Казанский кремль"
    assert body["time"] == "10:00"
    assert body["place"] == "ул. Кремлёвская"
    assert body["planned_cost_minor"] == 70000
    assert body["category_code"] == "excursions"
    assert body["position"] == 0


def test_second_activity_gets_next_position(client, seeded):
    create_activity(client)

    body = create_activity(
        client, title="Обед", time="13:00", planned_cost_minor=120000, category_code="food"
    )

    assert body["position"] == 1


def test_blank_title_rejected(client, seeded):
    response = client.post(ACTIVITIES_URL, json=activity_payload(title="   "))

    assert response.status_code == 400
    assert first_field(response)["field"] == "title"


def test_negative_cost_rejected(client, seeded):
    response = client.post(
        ACTIVITIES_URL, json=activity_payload(planned_cost_minor=-1)
    )

    assert response.status_code == 400
    assert first_field(response)["field"] == "planned_cost_minor"


def test_unknown_category_rejected(client, seeded):
    response = client.post(
        ACTIVITIES_URL, json=activity_payload(category_code="unknown")
    )

    assert response.status_code == 400
    assert first_field(response)["field"] == "category_code"


def test_day_outside_trip_404(client, seeded):
    response = client.post(
        "/api/v1/trips/trip_kazan/days/2027-03-16/activities",
        json=activity_payload(),
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_outsider_cannot_add(client, seeded, current_user):
    current_user["id"] = "gleb"

    response = client.post(ACTIVITIES_URL, json=activity_payload())

    assert response.status_code == 404


def test_day_plan_is_sum_of_costs(client, seeded):
    create_activity(client)
    create_activity(
        client, title="Обед", time="13:00", planned_cost_minor=120000, category_code="food"
    )

    response = client.get(DAY_URL)

    assert response.status_code == 200
    body = response.json()
    assert body["date"] == "2027-03-12"
    assert body["planned_minor"] == 190000
    assert [item["title"] for item in body["activities"]] == [
        "Казанский кремль",
        "Обед",
    ]


def test_reorder_activities(client, seeded):
    first = create_activity(client)
    second = create_activity(
        client, title="Обед", time="13:00", planned_cost_minor=120000, category_code="food"
    )

    response = client.put(
        ORDER_URL, json={"activity_ids": [second["id"], first["id"]]}
    )

    assert response.status_code == 200, response.text
    assert [item["title"] for item in response.json()["activities"]] == [
        "Обед",
        "Казанский кремль",
    ]
    assert [
        item["title"] for item in client.get(DAY_URL).json()["activities"]
    ] == ["Обед", "Казанский кремль"]


def test_reorder_mismatch_rejected(client, seeded):
    create_activity(client)

    response = client.put(ORDER_URL, json={"activity_ids": ["unknown"]})

    assert response.status_code == 400


def test_add_without_token_401(anon_client, seeded):
    response = anon_client.post(ACTIVITIES_URL, json=activity_payload())

    assert response.status_code == 401
