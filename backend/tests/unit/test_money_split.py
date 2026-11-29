import pytest

from app.domain.money_split import split_equally


def shares_map(shares) -> dict[str, int]:
    return {share.member_id: share.share_minor for share in shares}


def test_tc_exp_02_remainder_goes_to_payer_first() -> None:
    shares = split_equally(300001, ["anya", "boris"], "anya")

    assert shares_map(shares) == {"anya": 150001, "boris": 150000}
    assert sum(share.share_minor for share in shares) == 300001


def test_tc_exp_03_three_members_in_joined_order() -> None:
    shares = split_equally(100, ["anya", "boris", "vera"], "anya")

    assert [share.share_minor for share in shares] == [34, 33, 33]
    assert sum(share.share_minor for share in shares) == 100


def test_tc_exp_04_minimum_amount() -> None:
    shares = split_equally(1, ["anya", "boris", "vera"], "anya")

    assert [share.share_minor for share in shares] == [1, 0, 0]


def test_tc_exp_05_payer_outside_split_gets_no_share() -> None:
    shares = split_equally(101, ["anya", "boris"], "vera")

    assert shares_map(shares) == {"anya": 51, "boris": 50}
    assert "vera" not in shares_map(shares)


@pytest.mark.parametrize("amount_minor", [1, 2, 3, 99, 100, 101, 300001])
@pytest.mark.parametrize(
    "member_ids",
    [
        ["anya"],
        ["anya", "boris"],
        ["anya", "boris", "vera"],
    ],
)
def test_tc_exp_12_sum_invariant(amount_minor: int, member_ids: list[str]) -> None:
    shares = split_equally(amount_minor, member_ids, "anya")
    base, remainder = divmod(amount_minor, len(member_ids))

    assert sum(share.share_minor for share in shares) == amount_minor
    assert {share.share_minor for share in shares} <= {base, base + 1}
    assert sum(1 for share in shares if share.share_minor == base + 1) == remainder
