from collections.abc import Mapping, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Balance:
    member_id: str
    name: str
    paid_minor: int
    shares_minor: int
    balance_minor: int


def compute_balances(
    members: Sequence[tuple[str, str]],
    paid_minor: Mapping[str, int],
    shares_minor: Mapping[str, int],
) -> list[Balance]:
    """Считает баланс участника как «оплачено минус доли» (ФТ-26)."""
    raise NotImplementedError("балансы ещё не реализованы")
