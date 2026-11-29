from app.domain.balances import Balance, compute_balances


def balances_map(balances: list[Balance]) -> dict[str, Balance]:
    return {balance.member_id: balance for balance in balances}


def test_tc_bal_01_trip_without_expenses_has_zero_balances() -> None:
    balances = compute_balances(
        [("anya", "Аня"), ("boris", "Борис")],
        paid_minor={},
        shares_minor={},
    )

    assert [balance.balance_minor for balance in balances] == [0, 0]
    assert all(balance.paid_minor == 0 for balance in balances)
    assert all(balance.shares_minor == 0 for balance in balances)
    assert [balance.member_id for balance in balances] == ["anya", "boris"]


def test_tc_bal_02_balance_is_paid_minus_shares() -> None:
    balances = compute_balances(
        [("anya", "Аня")],
        paid_minor={"anya": 1000},
        shares_minor={"anya": 300},
    )

    assert balances_map(balances)["anya"] == Balance(
        member_id="anya",
        name="Аня",
        paid_minor=1000,
        shares_minor=300,
        balance_minor=700,
    )


def test_tc_bal_07_balances_sum_to_zero() -> None:
    balances = compute_balances(
        [("anya", "Аня"), ("boris", "Борис"), ("vera", "Вера")],
        paid_minor={"anya": 300000, "boris": 120000},
        shares_minor={"anya": 210000, "boris": 210000, "vera": 0},
    )

    assert sum(balance.balance_minor for balance in balances) == 0
    assert balances_map(balances)["anya"].balance_minor == 90000
    assert balances_map(balances)["boris"].balance_minor == -90000
    assert balances_map(balances)["vera"].balance_minor == 0
