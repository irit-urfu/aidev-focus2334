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
    """Считает баланс участника как «оплачено минус доли» (ФТ-26).

    Порядок результата повторяет порядок ``members``: он приходит из
    репозитория уже отсортированным по ``joined_at``, затем ``id``.
    """
    balances: list[Balance] = []
    for member_id, name in members:
        paid = int(paid_minor.get(member_id, 0))
        shares = int(shares_minor.get(member_id, 0))
        balances.append(
            Balance(
                member_id=member_id,
                name=name,
                paid_minor=paid,
                shares_minor=shares,
                balance_minor=paid - shares,
            )
        )
    return balances
