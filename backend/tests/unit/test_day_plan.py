from app.domain.activities import day_plan


def test_day_plan_sums_costs():
    assert day_plan([70000, 120000]) == 190000


def test_day_plan_empty_is_zero():
    assert day_plan([]) == 0
