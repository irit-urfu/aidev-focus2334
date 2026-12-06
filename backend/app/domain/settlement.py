from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Transfer:
    from_member_id: str
    to_member_id: str
    amount_minor: int


def build_settlement(balances: Sequence[tuple[str, int]]) -> list[Transfer]:
    """Сворачивает net-балансы в детерминированную подсказку «кто кому» (ФТ-27).

    Должники сортируются по возрастанию баланса, кредиторы — по убыванию;
    при равенстве балансов порядок задаёт позиция участника (``joined_at``,
    затем ``id``), потому что ``balances`` приходит уже в этом порядке.
    Платежи не проводятся: результат — только предложение.
    """
    if sum(balance for _, balance in balances) != 0:
        raise ValueError("balances must sum to zero")

    debtors = sorted(
        (
            (member_id, balance, position)
            for position, (member_id, balance) in enumerate(balances)
            if balance < 0
        ),
        key=lambda item: (item[1], item[2]),
    )
    creditors = sorted(
        (
            (member_id, balance, position)
            for position, (member_id, balance) in enumerate(balances)
            if balance > 0
        ),
        key=lambda item: (-item[1], item[2]),
    )

    transfers: list[Transfer] = []
    debtor_index = 0
    creditor_index = 0
    while debtor_index < len(debtors) and creditor_index < len(creditors):
        debtor_id, debtor_balance, debtor_position = debtors[debtor_index]
        creditor_id, creditor_balance, creditor_position = creditors[creditor_index]
        amount = min(-debtor_balance, creditor_balance)
        transfers.append(
            Transfer(
                from_member_id=debtor_id,
                to_member_id=creditor_id,
                amount_minor=amount,
            )
        )
        debtor_balance += amount
        creditor_balance -= amount
        debtors[debtor_index] = (debtor_id, debtor_balance, debtor_position)
        creditors[creditor_index] = (creditor_id, creditor_balance, creditor_position)
        if debtor_balance == 0:
            debtor_index += 1
        if creditor_balance == 0:
            creditor_index += 1
    return transfers
