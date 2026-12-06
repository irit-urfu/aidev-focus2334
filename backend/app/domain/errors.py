class NotFoundError(Exception):
    """Объект не найден или пользователь не участник (ФТ-32)."""


class ForbiddenError(Exception):
    """Действие запрещено ролью или авторством (ФТ-9)."""
