# Правила для агента

## Backend: команды

- Установка (Windows): `cd backend && python -m venv .venv && .venv\Scripts\python -m pip install -e ".[dev]"`.
- Тесты: `cd backend && .venv\Scripts\python -m pytest -q`.
- Запуск API локально: `cd backend && .venv\Scripts\python -m uvicorn app.main:app --reload`.
- Целевая СУБД — PostgreSQL 16; адрес задаётся переменной `DATABASE_URL`. В ДЗ 7 деплой и миграции не выполняются, тесты идут на SQLite in-memory.

## Дизайн и Figma

- Макеты — в Figma, файл https://www.figma.com/design/GRB0SDJUFsVTLt6F2KjXeC/%D0%9F%D0%BE%D0%B5%D0%B7%D0%B4%D0%BA%D0%B0-%D0%B2%D0%BC%D0%B5%D1%81%D1%82%D0%B5?node-id=0-1&p=f&t=axBu5bKN2DV9BLU5-0 (fileKey GRB0SDJUFsVTLt6F2KjXeC), страница «Макеты». Чужие страницы не трогать.
- С Figma — только через MCP-сервер `figma-console`; своих скриптов не писать.
- В каждый вызов с параметром fileKey передавать GRB0SDJUFsVTLt6F2KjXeC; `figma_navigate` не вызывать.
- Асинхронный API: `setCurrentPageAsync`, `getNodeByIdAsync`, `getLocalPaintStylesAsync`; у больших `figma_execute` — timeout до 300000.
- Задание на макет — `docs/design.md`: часть 1 «Вид», часть 2 «Экраны». Цифры и тексты — только из раздела «Тестовые данные» design.md, ничего не придумывать.
- После каждого экрана — снимок и проверка: наложения, обрезанный текст, цифры по тестовым данным design.md.
- В итоге — раздел «Сбои и отступления»: ошибки инструментов, упавшие попытки, расхождения с ТЗ, что не проверено.
