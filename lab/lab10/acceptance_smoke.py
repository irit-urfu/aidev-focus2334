"""ДЗ 10, Часть 3: сквозная приёмка API «Поездка вместе» на зафиксированной версии.

Запуск (Windows, из каталога backend):
    .venv\\Scripts\\python ..\\lab\\lab10\\acceptance_smoke.py            # первый запуск
    .venv\\Scripts\\python ..\\lab\\lab10\\acceptance_smoke.py --reuse    # повторный запуск

Первый запуск создаёт схему из моделей (SQLAlchemy), прогоняет обязательные сценарии MVP
и сохраняет id поездки. Повторный запуск проверяет, что данные переживают перезапуск
сервиса. Миграции не выполняются (architecture.md §7).
"""

import json
import os
import sys
import tempfile

DB_PATH = os.path.join(tempfile.gettempdir(), "poezdka_acceptance.db")
STATE_PATH = os.path.join(tempfile.gettempdir(), "poezdka_acceptance_state.json")

try:  # консоль Windows по умолчанию cp1251 — принудительно выводим UTF-8
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):
    pass

REUSE = "--reuse" in sys.argv

os.environ["DATABASE_URL"] = f"sqlite+pysqlite:///{DB_PATH}"

from app.infra.db import SessionLocal, engine  # noqa: E402
from app.infra.models import Base, Category, User  # noqa: E402
from app.main import app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

H_ANYA = {"Authorization": "Bearer anya"}
H_BORIS = {"Authorization": "Bearer boris"}
H_VERA = {"Authorization": "Bearer vera"}
H_GLEB = {"Authorization": "Bearer gleb"}

failures: list[str] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}" + (f" — {detail}" if detail else ""))
    if not condition:
        failures.append(name)


def fresh_database() -> None:
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    Base.metadata.create_all(engine)
    with SessionLocal() as session:
        session.add_all(
            [
                Category(code="food", title="Еда"),
                Category(code="lodging", title="Жильё"),
                Category(code="transport", title="Транспорт"),
                Category(code="excursions", title="Экскурсии"),
                Category(code="other", title="Прочее"),
            ]
        )
        # Вход (OQ-1) не реализован: пользователи создаются заранее, иначе балансы
        # (INNER JOIN с users) не вернут имена. В рабочем контуре их создаёт /auth.
        session.add_all(
            [
                User(id="anya", name="Аня"),
                User(id="boris", name="Борис"),
                User(id="vera", name="Вера"),
                User(id="gleb", name="Глеб"),
            ]
        )
        session.commit()


def reuse_run(client: TestClient) -> None:
    with open(STATE_PATH, encoding="utf-8") as handle:
        trip_id = json.load(handle)["trip_id"]

    response = client.get(f"/api/v1/trips/{trip_id}", headers=H_ANYA)
    check(
        "повторный запуск: данные пережили перезапуск",
        response.status_code == 200 and response.json()["title"] == "Казань, весна",
        f"status={response.status_code}",
    )
    created = client.post(
        "/api/v1/trips",
        json={
            "title": "Сочи",
            "destination": "Сочи",
            "start_date": "2027-05-01",
            "end_date": "2027-05-02",
            "currency": "RUB",
        },
        headers=H_ANYA,
    )
    check(
        "повторный запуск: сервис принимает новые запросы",
        created.status_code == 201,
        f"status={created.status_code}",
    )


def full_run(client: TestClient) -> None:
    # 1. Создание поездки, владелец, дни (ФТ-1, ФТ-2).
    created = client.post(
        "/api/v1/trips",
        json={
            "title": "Казань",
            "destination": "Казань",
            "start_date": "2027-03-12",
            "end_date": "2027-03-15",
            "currency": "RUB",
        },
        headers=H_ANYA,
    )
    body = created.json()
    trip_id = body["id"]
    owner_member_id = body["owner_member_id"]
    check("POST /trips → 201", created.status_code == 201, f"status={created.status_code}")
    check("дни по диапазону = 4", body["days_count"] == 4)
    check("владелец назначен, members_count = 1", body["members_count"] == 1)

    # 2. Чтение поездки участником и отказ постороннему (ФТ-32).
    read = client.get(f"/api/v1/trips/{trip_id}", headers=H_ANYA)
    check("GET /trips участником → 200", read.status_code == 200)
    outsider = client.get(f"/api/v1/trips/{trip_id}", headers=H_GLEB)
    check("GET /trips посторонним → 404", outsider.status_code == 404)

    # 3. Приглашение и идемпотентное принятие (ФТ-3, ФТ-5, ФТ-7).
    invitation = client.post(f"/api/v1/trips/{trip_id}/invitations", headers=H_ANYA)
    token = invitation.json()["token"]
    check("POST /invitations → 201", invitation.status_code == 201)
    accepted = client.post(f"/api/v1/invitations/{token}/accept", headers=H_BORIS)
    check("accept приглашения → 200", accepted.status_code == 200)
    boris_member_id = accepted.json()["member_id"]
    again = client.post(f"/api/v1/invitations/{token}/accept", headers=H_BORIS)
    check(
        "повторный accept идемпотентен",
        again.status_code == 200 and again.json()["member_id"] == boris_member_id,
    )

    # 4. Права участника и владельца (ФТ-9).
    forbidden = client.patch(
        f"/api/v1/trips/{trip_id}", json={"title": "Другое"}, headers=H_BORIS
    )
    check("участник не меняет поездку → 403", forbidden.status_code == 403)
    renamed = client.patch(
        f"/api/v1/trips/{trip_id}", json={"title": "Казань, весна"}, headers=H_ANYA
    )
    check("владелец меняет название → 200", renamed.status_code == 200)

    # 5. Маршрут и план дня (ФТ-15, ФТ-17).
    first = client.post(
        f"/api/v1/trips/{trip_id}/days/2027-03-12/activities",
        json={
            "title": "Казанский кремль",
            "time": "10:00",
            "place": "ул. Кремлёвская",
            "planned_cost_minor": 70000,
            "category_code": "excursions",
        },
        headers=H_ANYA,
    )
    second = client.post(
        f"/api/v1/trips/{trip_id}/days/2027-03-12/activities",
        json={
            "title": "Обед",
            "time": "13:00",
            "place": None,
            "planned_cost_minor": 120000,
            "category_code": "food",
        },
        headers=H_BORIS,
    )
    check("POST активности → 201", first.status_code == 201 and second.status_code == 201)
    day = client.get(
        f"/api/v1/trips/{trip_id}/days/2027-03-12", headers=H_ANYA
    ).json()
    check("план дня = 1 900 ₽", day["planned_minor"] == 190000, f"={day['planned_minor']}")

    # 6. Ручной порядок (ФТ-16).
    reorder = client.put(
        f"/api/v1/trips/{trip_id}/days/2027-03-12/activities/order",
        json={"activity_ids": [second.json()["id"], first.json()["id"]]},
        headers=H_ANYA,
    )
    check(
        "ручной порядок сохранён",
        reorder.status_code == 200
        and [item["title"] for item in reorder.json()["activities"]]
        == ["Обед", "Казанский кремль"],
    )

    # 7. Расход с равным делением (ФТ-19, ФТ-20).
    expense = client.post(
        f"/api/v1/trips/{trip_id}/expenses",
        json={
            "amount_minor": 300000,
            "payer_member_id": owner_member_id,
            "category_code": "food",
            "day": "2027-03-12",
            "split_member_ids": [owner_member_id, boris_member_id],
        },
        headers=H_ANYA,
    )
    check("POST расход → 201", expense.status_code == 201, f"status={expense.status_code}")
    shares = {item["member_id"]: item["share_minor"] for item in expense.json()["shares"]}
    check(
        "равное деление 3 000 ₽ → по 1 500 ₽",
        shares.get(owner_member_id) == 150000 and shares.get(boris_member_id) == 150000,
        str(shares),
    )

    # 8. Балансы и подсказка (ФТ-26, ФТ-27).
    balances = client.get(f"/api/v1/trips/{trip_id}/balances", headers=H_ANYA).json()
    by_member = {item["member_id"]: item["balance_minor"] for item in balances["balances"]}
    check(
        "балансы +1 500 / −1 500",
        by_member.get(owner_member_id) == 150000
        and by_member.get(boris_member_id) == -150000,
        str(by_member),
    )
    settlement = client.get(
        f"/api/v1/trips/{trip_id}/settlement", headers=H_ANYA
    ).json()
    check(
        "подсказка «кто кому» = 1 500 ₽",
        settlement["transfers"][0]["amount_minor"] == 150000,
        str(settlement["transfers"]),
    )

    # 9. Бюджет, лимиты и сводка (ФТ-18, ФТ-24, ФТ-25).
    budget = client.put(
        f"/api/v1/trips/{trip_id}/budget",
        json={
            "budget_minor": 3000000,
            "limits": [{"category_code": "food", "limit_minor": 1000000}],
        },
        headers=H_ANYA,
    )
    check("PUT бюджет → 200", budget.status_code == 200)
    summary = client.get(f"/api/v1/trips/{trip_id}/summary", headers=H_ANYA).json()
    check("сводка: факт 3 000 ₽", summary["spent_minor"] == 300000)
    check("сводка: остаток бюджета 27 000 ₽", summary["budget_left_minor"] == 2700000)
    check("сводка: без предупреждений", summary["warnings"] == [])

    overspend = client.post(
        f"/api/v1/trips/{trip_id}/expenses",
        json={
            "amount_minor": 2800000,
            "payer_member_id": owner_member_id,
            "category_code": "food",
            "day": "2027-03-12",
            "split_member_ids": [owner_member_id, boris_member_id],
        },
        headers=H_ANYA,
    )
    check(
        "превышение бюджета: расход сохранён и есть предупреждение",
        overspend.status_code == 201 and overspend.json()["warnings"] != [],
    )

    # 10. Выход: владельцу нельзя (ФТ-29), участник в расходах — 409, без расходов — 204 (ФТ-30).
    owner_leave = client.delete(f"/api/v1/trips/{trip_id}/members/me", headers=H_ANYA)
    check("владелец не выходит → 403", owner_leave.status_code == 403)
    member_leave = client.delete(f"/api/v1/trips/{trip_id}/members/me", headers=H_BORIS)
    check("участник в расходах не выходит → 409", member_leave.status_code == 409)

    invite_vera = client.post(
        f"/api/v1/trips/{trip_id}/invitations", headers=H_ANYA
    ).json()["token"]
    client.post(f"/api/v1/invitations/{invite_vera}/accept", headers=H_VERA)
    vera_leave = client.delete(f"/api/v1/trips/{trip_id}/members/me", headers=H_VERA)
    check("участник без расходов выходит → 204", vera_leave.status_code == 204)

    # 11. Отзыв приглашения (ФТ-4, ФТ-8).
    revoked_token = client.post(
        f"/api/v1/trips/{trip_id}/invitations", headers=H_ANYA
    ).json()["token"]
    revoke = client.delete(
        f"/api/v1/trips/{trip_id}/invitations/current", headers=H_ANYA
    )
    check("отзыв активной ссылки → 204", revoke.status_code == 204)
    revoked_accept = client.post(
        f"/api/v1/invitations/{revoked_token}/accept", headers=H_GLEB
    )
    check("отозванная ссылка → 404", revoked_accept.status_code == 404)

    # 12. Аутентификация: без токена — 401.
    unauthorized = client.get(f"/api/v1/trips/{trip_id}")
    check("без токена → 401", unauthorized.status_code == 401)

    with open(STATE_PATH, "w", encoding="utf-8") as handle:
        json.dump({"trip_id": trip_id}, handle)


def main() -> int:
    if not REUSE:
        fresh_database()
    with TestClient(app) as client:
        if REUSE:
            reuse_run(client)
        else:
            full_run(client)

    print()
    if failures:
        print(f"ПРИЁМКА НЕ ПРОЙДЕНА: {len(failures)} проверок упало: {failures}")
        return 1
    print("ПРИЁМКА ПРОЙДЕНА: все проверки зелёные")
    return 0


if __name__ == "__main__":
    sys.exit(main())
