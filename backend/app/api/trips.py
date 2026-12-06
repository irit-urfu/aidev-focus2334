"""Маршруты эпика С-4 «Создание поездки и дней».

Заглушка красного коммита: маршруты объявлены, поведение отсутствует (501).
"""

from fastapi import APIRouter, HTTPException

router = APIRouter(tags=["trips"])


@router.post("/trips")
def create_trip_endpoint() -> None:
    raise HTTPException(status_code=501, detail="Not implemented")


@router.get("/trips/{trip_id}")
def get_trip_endpoint(trip_id: str) -> None:
    raise HTTPException(status_code=501, detail="Not implemented")
