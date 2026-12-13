from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.activities import router as activities_router
from app.api.balances import router as balances_router
from app.api.budget import router as budget_router
from app.api.deps import UnauthorizedError
from app.api.expenses import router as expenses_router
from app.api.invitations import router as invitations_router
from app.api.trips import router as trips_router
from app.domain.activities import ActivityValidationError
from app.domain.budget import BudgetValidationError
from app.domain.errors import (
    ConflictError,
    ForbiddenError,
    LimitExceededError,
    NotFoundError,
    RateLimitedError,
)
from app.domain.expenses import ExpenseNotFoundError, ExpenseValidationError
from app.domain.trips import TripValidationError

app = FastAPI(title="Поездка вместе", version="0.1.0")
app.include_router(expenses_router, prefix="/api/v1")
app.include_router(balances_router, prefix="/api/v1")
app.include_router(trips_router, prefix="/api/v1")
app.include_router(invitations_router, prefix="/api/v1")
app.include_router(activities_router, prefix="/api/v1")
app.include_router(budget_router, prefix="/api/v1")


@app.exception_handler(ExpenseValidationError)
async def handle_expense_validation(
    request: Request, exc: ExpenseValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content={
            "error": {
                "code": "validation_failed",
                "message": "Проверьте поля",
                "fields": [{"field": exc.field, "message": exc.message}],
            }
        },
    )


@app.exception_handler(ActivityValidationError)
async def handle_activity_validation(
    request: Request, exc: ActivityValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content={
            "error": {
                "code": "validation_failed",
                "message": "Проверьте поля",
                "fields": [{"field": exc.field, "message": exc.message}],
            }
        },
    )


@app.exception_handler(BudgetValidationError)
async def handle_budget_validation(
    request: Request, exc: BudgetValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content={
            "error": {
                "code": "validation_failed",
                "message": "Проверьте поля",
                "fields": [{"field": exc.field, "message": exc.message}],
            }
        },
    )


@app.exception_handler(TripValidationError)
async def handle_trip_validation(
    request: Request, exc: TripValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content={
            "error": {
                "code": "validation_failed",
                "message": "Проверьте поля",
                "fields": [{"field": exc.field, "message": exc.message}],
            }
        },
    )


@app.exception_handler(ExpenseNotFoundError)
async def handle_expense_not_found(
    request: Request, exc: ExpenseNotFoundError
) -> JSONResponse:
    return JSONResponse(
        status_code=404,
        content={"error": {"code": "not_found", "message": "Не найдено"}},
    )


@app.exception_handler(NotFoundError)
async def handle_not_found(request: Request, exc: NotFoundError) -> JSONResponse:
    return JSONResponse(
        status_code=404,
        content={"error": {"code": "not_found", "message": "Не найдено"}},
    )


@app.exception_handler(ForbiddenError)
async def handle_forbidden(request: Request, exc: ForbiddenError) -> JSONResponse:
    return JSONResponse(
        status_code=403,
        content={"error": {"code": "forbidden", "message": "Действие запрещено"}},
    )


@app.exception_handler(LimitExceededError)
async def handle_limit_exceeded(
    request: Request, exc: LimitExceededError
) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={"error": {"code": "limit_exceeded", "message": "Лимит участников"}},
    )


@app.exception_handler(RateLimitedError)
async def handle_rate_limited(
    request: Request, exc: RateLimitedError
) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={
            "error": {
                "code": "rate_limited",
                "message": "Слишком много попыток, повторите позже",
            }
        },
    )


@app.exception_handler(ConflictError)
async def handle_conflict(request: Request, exc: ConflictError) -> JSONResponse:
    return JSONResponse(
        status_code=409,
        content={
            "error": {
                "code": "conflict",
                "message": "Участник участвует в расходах",
            }
        },
    )


@app.exception_handler(UnauthorizedError)
async def handle_unauthorized(
    request: Request, exc: UnauthorizedError
) -> JSONResponse:
    return JSONResponse(
        status_code=401,
        content={"error": {"code": "unauthorized", "message": "Требуется авторизация"}},
    )


@app.exception_handler(RequestValidationError)
async def handle_request_validation(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    fields = []
    for error in exc.errors():
        location = ".".join(
            str(part) for part in error["loc"] if part not in ("body", "query", "path")
        )
        fields.append({"field": location, "message": "Проверьте значение"})
    return JSONResponse(
        status_code=400,
        content={
            "error": {
                "code": "validation_failed",
                "message": "Проверьте поля",
                "fields": fields,
            }
        },
    )
