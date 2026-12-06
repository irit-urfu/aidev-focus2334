from app.domain.settlement import Transfer, build_settlement


def as_tuples(transfers: list[Transfer]) -> list[tuple[str, str, int]]:
    return [
        (transfer.from_member_id, transfer.to_member_id, transfer.amount_minor)
        for transfer in transfers
    ]


def test_tc_bal_04_settlement_collapses_net_balances() -> None:
    transfers = build_settlement([("anya", 700), ("boris", -500), ("vera", -200)])

    assert as_tuples(transfers) == [
        ("boris", "anya", 500),
        ("vera", "anya", 200),
    ]


def test_tc_bal_05_zero_balances_give_empty_settlement() -> None:
    assert build_settlement([("anya", 0), ("boris", 0), ("vera", 0)]) == []


def test_tc_bal_06_equal_balances_are_ordered_by_member_order() -> None:
    transfers = build_settlement([("anya", 500), ("boris", 500), ("vera", -1000)])

    assert as_tuples(transfers) == [
        ("vera", "anya", 500),
        ("vera", "boris", 500),
    ]


def test_tc_bal_07_settlement_invariants() -> None:
    transfers = build_settlement([("anya", 700), ("boris", -500), ("vera", -200)])

    assert sum(transfer.amount_minor for transfer in transfers) == 700
    assert all(transfer.amount_minor > 0 for transfer in transfers)
    assert all(
        transfer.from_member_id != transfer.to_member_id for transfer in transfers
    )
