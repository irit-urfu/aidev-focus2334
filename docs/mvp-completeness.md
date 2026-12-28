# Границы MVP и матрица полноты: «Поездка вместе»

> ДЗ 10. Итоговый снимок после Части 2 (ветка `lab10`). Источники: [`vision.md`](vision.md) §4,
> [`product.md`](product.md) §4, [`spec.md`](spec.md) §4.1—4.2, [`spec-blocks.md`](spec-blocks.md) §3,
> [`tasks.md`](tasks.md) §2, [`testing.md`](testing.md). Доказательства — команды и прогоны.
> Матрица ведётся человеком; статус среза `готов` выставляет человек, агент его не ставит.

## 1. Границы завершения MVP

**Что значит «проект закончен».** Реализованы и проверены **все 27 подтверждённых Must-ФТ**
из [`spec-blocks.md`](spec-blocks.md) §3 в объёме backend-контракта [`api.md`](api.md); сквозные
ФТ (ФТ-32, ФТ-34, ФТ-9) проверены в каждом затронутом срезе; полный `pytest -q` зелёный; проект
запускается по README; проведены полная приёмка и независимое ревью на зафиксированной версии;
обязательные Must-НФТ с применимым в учебной среде способом проверки подтверждены.

**Входит (обязательные сценарии MVP).** С-1 (создание поездки и приглашение), С-2 (маршрут по
дням), С-3 (общий расход с равным делением), С-4 (балансы и «кто кому»), С-5 (бюджет и сводка),
выход участника без расходов (ФТ-30).

**Сознательно за пределами MVP** ([`spec.md`](spec.md) §4.1, [`product.md`](product.md) §4):
Won’t-ФТ (ФТ-10—ФТ-14, ФТ-28, ФТ-31, ФТ-33); гипотезы (ФТ-36, НФТ-6, НФТ-13); «не входит»
(бронирование, платежи, чат, карты, валюты, неравные доли, офлайн, real-time, импорт/экспорт,
прогноз `B − F − P`, отметка «расчёт произведён»); фронтенд (макеты `design.md` — дизайн-артефакт).

## 2. Матрица полноты ФТ (итоговое состояние)

Легенда: `готово · требует исправления · не реализовано · не проверено`.

| ФТ | Сценарий (источник) | Срез / задача | Код | Проверки | Итог |
|---|---|---|---|---|---|
| ФТ-1 | С-1.1 создание поездки, владелец | С-4 / T-004 | [`create_trip()`](backend/app/domain/trips.py:100) | [`test_create_trip.py`](backend/tests/integration/test_create_trip.py:24) | готово |
| ФТ-2 | С-1.1 дни по диапазону | С-4 / T-004 | [`enumerate_days()`](backend/app/domain/trips.py:81) | [`test_trip_days.py`](backend/tests/unit/test_trip_days.py:8) | готово |
| ФТ-3 | С-1.2 ссылка-приглашение | С-6 / T-007 | [`issue_invitation()`](backend/app/domain/invitations.py:82) | [`test_invitations.py`](backend/tests/integration/test_invitations.py:21), [`test_invitation_token.py`](backend/tests/unit/test_invitation_token.py:1) | готово |
| ФТ-4 | С-1.2 отзыв/перегенерация | С-6 / T-007 | [`revoke_invitation()`](backend/app/domain/invitations.py:107) | [`test_invitations.py`](backend/tests/integration/test_invitations.py:52) | готово |
| ФТ-5 | С-1.4 принятие приглашения | С-6 / T-007 | [`accept_invitation()`](backend/app/domain/invitations.py:115) | [`test_accept_invitation.py`](backend/tests/integration/test_accept_invitation.py:40) | готово |
| ФТ-6 | С-1б лимит 8 участников | С-6 / T-007 | [`accept_invitation()`](backend/app/domain/invitations.py:115) | [`test_accept_invitation.py`](backend/tests/integration/test_accept_invitation.py:107) | готово |
| ФТ-7 | С-1а повторное принятие | С-6 / T-007 | [`accept_invitation()`](backend/app/domain/invitations.py:115) | [`test_accept_invitation.py`](backend/tests/integration/test_accept_invitation.py:53) | готово |
| ФТ-8 | С-1в истёкшая/отозванная ссылка | С-6 / T-007 | [`accept_invitation()`](backend/app/domain/invitations.py:115) | [`test_accept_invitation.py`](backend/tests/integration/test_accept_invitation.py:65) | готово |
| ФТ-9 | запрет изменений участнику | С-5 / T-006 | [`update_trip()`](backend/app/domain/trips.py:171), [`set_budget()`](backend/app/domain/budget.py:114) | [`test_edit_trip.py`](backend/tests/integration/test_edit_trip.py:33), [`test_budget_api.py`](backend/tests/integration/test_budget_api.py:26) | готово |
| ФТ-15 | С-2.2 сохранение активности | С-7 / T-008 | [`add_activity()`](backend/app/domain/activities.py:104) | [`test_activities.py`](backend/tests/integration/test_activities.py:38) | готово |
| ФТ-16 | С-2.3 ручной порядок | С-7 / T-008 | [`reorder_activities()`](backend/app/domain/activities.py:131) | [`test_activities.py`](backend/tests/integration/test_activities.py:127) | готово |
| ФТ-17 | С-2.4 план дня | С-7 / T-008 | [`day_plan()`](backend/app/domain/activities.py:59) | [`test_day_plan.py`](backend/tests/unit/test_day_plan.py:1), [`test_activities.py`](backend/tests/integration/test_activities.py:110) | готово |
| ФТ-18 | С-5.0 бюджет и лимиты | С-8 / T-009 | [`validate_amount()`](backend/app/domain/budget.py:62), [`set_budget()`](backend/app/domain/budget.py:114) | [`test_budget_validation.py`](backend/tests/unit/test_budget_validation.py:1), [`test_budget_api.py`](backend/tests/integration/test_budget_api.py:17) | готово |
| ФТ-19 | С-3.1 валидация расхода | С-1 / T-001 | [`_validate_draft()`](backend/app/domain/expenses.py:64) | [`test_create_expense.py`](backend/tests/integration/test_create_expense.py:1) | готово |
| ФТ-20 | С-3.2 равное деление | С-1 / T-001 | [`split_equally()`](backend/app/domain/money_split.py:11) | [`test_money_split.py`](backend/tests/unit/test_money_split.py:10) | готово |
| ФТ-21 | С-3а плательщик вне деления | С-1 / T-001 | [`split_equally()`](backend/app/domain/money_split.py:11) | [`test_money_split.py`](backend/tests/unit/test_money_split.py:30) | готово |
| ФТ-22 | С-3г смена состава деления | С-3 / T-003 | [`update_expense()`](backend/app/domain/expenses.py:178) | [`test_edit_expense.py`](backend/tests/integration/test_edit_expense.py:70) | готово |
| ФТ-23 | удаление расхода | С-3 / T-003 | [`delete_expense()`](backend/app/domain/expenses.py:206) | [`test_edit_expense.py`](backend/tests/integration/test_edit_expense.py:207) | готово |
| ФТ-24 | С-5.1 показатели сводки | С-8 / T-009 | [`build_summary()`](backend/app/domain/budget.py:137) | [`test_summary.py`](backend/tests/unit/test_summary.py:1), [`test_summary_api.py`](backend/tests/integration/test_summary_api.py:24) | готово |
| ФТ-25 | С-3б предупреждение без блокировки | С-8 / T-009 | [`trip_warnings()`](backend/app/domain/budget.py:94) | [`test_summary_api.py`](backend/tests/integration/test_summary_api.py:63) | готово |
| ФТ-26 | С-3.3 баланс участника | С-2 / T-002 | [`compute_balances()`](backend/app/domain/balances.py:14) | [`test_balances.py`](backend/tests/unit/test_balances.py:8) | готово |
| ФТ-27 | С-4.1 подсказка «кто кому» | С-2 / T-002 | [`build_settlement()`](backend/app/domain/settlement.py:12) | [`test_settlement.py`](backend/tests/unit/test_settlement.py:11) | готово |
| ФТ-29 | запрет выхода владельца | С-5 / T-006 | [`leave_trip()`](backend/app/domain/trips.py:207) | [`test_leave_trip.py`](backend/tests/integration/test_leave_trip.py:6) | готово |
| ФТ-30 | выход участника без расходов | С-6 / T-007 | [`leave_trip()`](backend/app/domain/trips.py:207) | [`test_leave_trip.py`](backend/tests/integration/test_leave_trip.py:14) | готово |
| ФТ-32 | отказ постороннему 403/404 (сквозное) | все срезы | проверка участия в каждом маршруте | [`test_get_trip.py`](backend/tests/integration/test_get_trip.py:38), [`test_edit_trip.py`](backend/tests/integration/test_edit_trip.py:46), [`test_invitations.py`](backend/tests/integration/test_invitations.py:37), [`test_activities.py`](backend/tests/integration/test_activities.py:98), [`test_budget_api.py`](backend/tests/integration/test_budget_api.py:37), [`test_summary_api.py`](backend/tests/integration/test_summary_api.py:120) | готово |
| ФТ-34 | last write wins (сквозное) | С-3, С-5, С-7 | [`update_expense()`](backend/app/domain/expenses.py:178), [`update_trip()`](backend/app/domain/trips.py:171), [`update_activity()`](backend/app/domain/activities.py:170) | [`test_edit_expense.py`](backend/tests/integration/test_edit_expense.py:263), [`test_edit_trip.py`](backend/tests/integration/test_edit_trip.py:78), [`test_edit_activity.py`](backend/tests/integration/test_edit_activity.py:98) | готово (последовательно); конкурентный прогон — на PostgreSQL (ADR-001) |
| ФТ-35 | изменение своей активности | С-7 / T-008 | [`update_activity()`](backend/app/domain/activities.py:170) | [`test_edit_activity.py`](backend/tests/integration/test_edit_activity.py:39) | готово |

**Итог по 27 подтверждённым ФТ:**

| Статус | Кол-во | ФТ |
|---|---:|---|
| готово | 27 | все 27 |
| требует исправления | 0 | — |
| не реализовано | 0 | — |
| не проверено | 0 | — |

### Сквозные ФТ

| ФТ | Где реализовано | Где проверено |
|---|---|---|
| ФТ-32 | поездка, расход, балансы, приглашения, активности, бюджет, сводка | во всех интеграционных наборах срезов |
| ФТ-34 | расход, поездка, активность | последовательные тесты; конкурентный прогон — PostgreSQL |
| ФТ-9 | поездка, бюджет и лимиты, участники | `test_edit_trip.py`, `test_budget_api.py` |

### НФТ (Must, применимые в учебной среде)

| НФТ | Норма | Итог |
|---|---|---|
| НФТ-8 | 100 % строк на русском | готово (существующие ответы и ошибки) |
| НФТ-10 | токен ≥ 128 бит, TTL 7 дней | готово (`test_invitation_token.py`) |
| НФТ-11 | 10 попыток/мин, 429 | готово (`test_accept_invitation.py::test_rate_limit_returns_429`) |
| НФТ-12 | лимиты 8/100/500 → 422 | частично: участники (8) и активности (100) — готово; расходы (500) — не реализовано |
| НФТ-9 | 30 IDOR-сценариев, 0 успехов | частично: точечные отказы постороннему по всем сущностям; набор из 30 не оформлен |
| НФТ-14 | request id в ошибках | не реализовано |
| НФТ-4, 5, 7 | UI и браузеры | не проверено (нет фронтенда) |
| НФТ-1—3 | p95 нагрузки | не проверено (нет зафиксированного окружения, OQ-10) |

## 3. Дефекты и расхождения (итог)

- **Д-1 (устранён).** [`README.md`](../README.md) дополнен разделом о проекте: назначение, запуск,
  проверки, тестовые данные, маршрут показа, известные ограничения.
- **Д-2 (принят как ограничение).** ФТ-34 реализован для последовательных запросов; истинно
  конкурентное поведение на PostgreSQL в учебной среде не проверяется (ADR-001). Зафиксировано.
- **Д-3 (устранён).** ФТ-9 закрыт для поездки и бюджета (`PATCH /trips`, `PUT /budget`).
- **Д-4 (устранён).** ФТ-32 распространён на участников, приглашения, активности, бюджет и сводку.
- **Д-5 (частично).** Реализованы НФТ-10, НФТ-11, лимиты участников и активностей НФТ-12.
  Открытыми остаются НФТ-9 (набор 30 сценариев), НФТ-14 (request id), лимит 500 расходов.
- **Д-6.** Статусы срезов в [`tasks.md`](tasks.md) §2 выставляет человек; агент их не менял.
- **Д-7 (устранён).** Отчёт [`lab/lab10/report.md`](../lab/lab10/report.md) создан.
- **Д-8 (устранён, ревью Р-1).** `GET /trips/{id}/balances` терял участника без строки `User`
  (`INNER JOIN`); исправлено на `LEFT JOIN` с подстановкой `member_id`, добавлен тест
  [`test_balances_missing_user.py`](../backend/tests/integration/test_balances_missing_user.py).

## 4. План оставшихся работ (выполнен)

| Срез / задача | ФТ | Итог |
|---|---|---|
| С-5 / T-006 | ФТ-9, ФТ-29 | готово (красный и зелёный коммиты) |
| С-6 / T-007 | ФТ-3—ФТ-8, ФТ-30 | готово |
| С-7 / T-008 | ФТ-15—ФТ-17, ФТ-35 | готово |
| С-8 / T-009 | ФТ-18, ФТ-24, ФТ-25 | готово |
| Сквозные НФТ | НФТ-10, НФТ-11, НФТ-12 (частично) | готово/частично |

**Необязательное (не расширяет MVP):** ФТ-36, НФТ-6, НФТ-13 — Won’t/гипотезы, в план не входят.

## 5. Проверка документа

- [x] Перечислены обязательные сценарии MVP и то, что за его пределами.
- [x] Для каждого из 27 подтверждённых Must-ФТ указан сценарий, срез, код, проверки и итоговый статус.
- [x] Ссылки на код подтверждены фактическим прогоном (`174 passed`), а не только наличием файла.
- [x] Дефекты и расхождения зафиксированы; открытые НФТ отмечены отдельно.
- [x] План оставшихся работ выполнен; MVP не расширялся.
