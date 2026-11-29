from datetime import datetime, timezone

import pytest

from app.domain.expenses import calculate_shares
from app.infra.models import TripMember


def member(member_id: str, joined_hour: int) -> TripMember:
    return TripMember(
        id=member_id,
        trip_id="trip_kazan",
        user_id=member_id,
        role="member",
        joined_at=datetime(2027, 3, 1, joined_hour, 0, tzinfo=timezone.utc),
    )


def shares_map(shares) -> dict[str, int]:
    return {share.member_id: share.share_minor for share in shares}


@pytest.mark.parametrize(
    ("amount_minor", "members", "payer_id", "expected"),
    [
        (
            90000,
            [member("anya", 10), member("boris", 11), member("vera", 12)],
            "anya",
            {"anya": 30000, "boris": 30000, "vera": 30000},
        ),
        (
            300001,
            [member("boris", 11), member("anya", 10)],
            "anya",
            {"anya": 150001, "boris": 150000},
        ),
        (
            90000,
            [member("anya", 10)],
            "anya",
            {"anya": 90000},
        ),
        (
            101,
            [member("boris", 11), member("anya", 10)],
            "vera",
            {"anya": 51, "boris": 50},
        ),
    ],
)
def test_tc_edit_15_recalculate_shares(
    amount_minor: int,
    members: list[TripMember],
    payer_id: str,
    expected: dict[str, int],
) -> None:
    shares = calculate_shares(amount_minor, members, payer_id)

    assert shares_map(shares) == expected
    assert sum(share.share_minor for share in shares) == amount_minor
