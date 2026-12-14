class NotFoundError(Exception):
    """Объект не найден или пользователь не участник (ФТ-32)."""


class ForbiddenError(Exception):
    """Действие запрещено ролью или авторством (ФТ-9)."""


class ConflictError(Exception):
    """Нарушение состояния: например, участник связан с расходом (ФТ-30)."""


class LimitExceededError(Exception):
    """Превышен лимит сущностей поездки (НФТ-12, ФТ-6)."""


class RateLimitedError(Exception):
    """Превышен лимит попыток принятия приглашения (НФТ-11)."""
