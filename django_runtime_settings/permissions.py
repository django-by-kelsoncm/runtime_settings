"""Permissão plugável das views REST (``RUNTIME_SETTINGS_PERMISSION``)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from django.conf import settings
from django.http import HttpRequest
from django.utils.module_loading import import_string

PermissionFunc = Callable[[HttpRequest, str], bool]


def default_permission(request: HttpRequest, action: str) -> bool:
    """Padrão: usuário staff; ``view`` exige ``view_setting``; ``change`` e ``reveal`` exigem ``change_setting``."""
    user: Any = getattr(request, "user", None)
    if user is None or not user.is_authenticated or not user.is_staff:
        return False
    perm = "django_runtime_settings.view_setting" if action == "view" else "django_runtime_settings.change_setting"
    return bool(user.has_perm(perm))


def get_permission() -> PermissionFunc:
    value = getattr(settings, "RUNTIME_SETTINGS_PERMISSION", None)
    if value is None:
        return default_permission
    func: PermissionFunc = import_string(value) if isinstance(value, str) else value
    return func
