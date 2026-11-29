from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class SplitShare:
    member_id: str
    share_minor: int


def split_equally(
    amount_minor: int, member_ids: Sequence[str], payer_id: str
) -> list[SplitShare]:
    """Делит сумму на равные доли; остаток получают первые r участников (ФТ-20).

    Порядок получателей остатка: плательщик, если он входит в деление, затем
    участники в переданном порядке (он приходит уже отсортированным по
    joined_at, затем id).
    """
    if amount_minor <= 0:
        raise ValueError("amount_minor must be greater than 0")
    if not member_ids:
        raise ValueError("member_ids must not be empty")

    base, remainder = divmod(amount_minor, len(member_ids))

    remainder_order = list(member_ids)
    if payer_id in remainder_order:
        remainder_order.remove(payer_id)
        remainder_order.insert(0, payer_id)
    remainder_recipients = set(remainder_order[:remainder])

    return [
        SplitShare(
            member_id=member_id,
            share_minor=base + (1 if member_id in remainder_recipients else 0),
        )
        for member_id in member_ids
    ]
