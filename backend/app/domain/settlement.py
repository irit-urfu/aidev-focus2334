from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Transfer:
    from_member_id: str
    to_member_id: str
    amount_minor: int


def build_settlement(balances: Sequence[tuple[str, int]]) -> list[Transfer]:
    """Сворачивает net-балансы в детерминированную подсказку «кто кому» (ФТ-27)."""
    raise NotImplementedError("подсказка «кто кому» ещё не реализована")
