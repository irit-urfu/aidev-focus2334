from app.domain.budget import budget_left, category_left


def test_budget_left_is_budget_minus_spent():
    assert budget_left(3000000, 420000) == 2580000


def test_budget_left_without_budget_is_none():
    assert budget_left(None, 420000) is None


def test_category_left_is_limit_minus_spent():
    assert category_left(1000000, 300000) == 700000
