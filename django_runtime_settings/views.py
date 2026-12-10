"""Rotas REST opcionais, sem dependências além do Django.

``GET /`` lista; ``GET|PUT|PATCH|DELETE /<key>/`` lê, altera e restaura; ``GET /<key>/history/`` e
``GET /history/`` mostram o histórico. Corpo do ``PUT``: ``{"value": ..., "reason": "..."}``.

Configurações secretas (``secret``) saem com ``value`` e ``default`` nulos e ``has_value``. Só as do modo ``reveal``
podem ser lidas por ``GET /<key>/reveal/`` (ação de permissão ``reveal``), e cada leitura fica no histórico.
"""

from __future__ import annotations

import json
from typing import Any

from django.core.exceptions import ValidationError
from django.http import HttpRequest, HttpResponseBase, JsonResponse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt

from .core import ResolvedSetting, config
from .permissions import get_permission
from .registry import get_definitions


def serialize(item: ResolvedSetting) -> dict[str, Any]:
    d = item.definition
    return {
        "key": item.key,
        "value": None if d.is_secret else item.value,
        "source": item.source,
        "default": None if d.is_secret else item.default,
        "description": d.description,
        "group": d.group,
        "schema": d.schema,
        "env": d.env,
        "secret": d.secret,
        "has_value": item.value not in (None, ""),
    }


def serialize_change(change: Any) -> dict[str, Any]:
    user = change.changed_by
    return {
        "id": change.pk,
        "key": change.key,
        "action": change.action,
        "old_value": change.old_value,
        "new_value": change.new_value,
        "changed_at": change.changed_at.isoformat(),
        "changed_by": None if user is None else {"id": user.pk, "username": user.get_username()},
        "reason": change.reason,
    }


def _error(status: int, detail: Any) -> JsonResponse:
    return JsonResponse({"detail": detail}, status=status)


def _page(request: HttpRequest) -> tuple[int, int]:
    try:
        limit = min(max(int(request.GET.get("limit", 50)), 1), 500)
        offset = max(int(request.GET.get("offset", 0)), 0)
    except ValueError:
        return 50, 0
    return limit, offset


class _Base(View):
    action_for_method = {"get": "view", "head": "view", "put": "change", "patch": "change", "delete": "change"}
    action: str | None = None  # fixa a ação de permissão da view inteira (ex.: ``reveal``)

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        action = self.action or self.action_for_method.get(request.method.lower() if request.method else "", "change")
        if not get_permission()(request, action):
            user = getattr(request, "user", None)
            status = 403 if user is not None and user.is_authenticated else 401
            return _error(status, "Sem permissão.")
        return super().dispatch(request, *args, **kwargs)


@method_decorator(csrf_exempt, name="dispatch")
class SettingListView(_Base):
    def get(self, request: HttpRequest) -> JsonResponse:
        return JsonResponse({"results": [serialize(i) for i in config.all()]})


@method_decorator(csrf_exempt, name="dispatch")
class SettingDetailView(_Base):
    def get(self, request: HttpRequest, key: str) -> JsonResponse:
        if key not in get_definitions():
            return _error(404, f"Configuração não declarada: {key}")
        return JsonResponse(serialize(config.resolve(key)))

    def put(self, request: HttpRequest, key: str) -> JsonResponse:
        if key not in get_definitions():
            return _error(404, f"Configuração não declarada: {key}")
        try:
            body = json.loads(request.body or b"{}")
        except json.JSONDecodeError as exc:
            return _error(400, f"JSON inválido: {exc}")
        if not isinstance(body, dict) or "value" not in body:
            return _error(400, 'Corpo deve ser {"value": ..., "reason": "..."}.')
        reason = body.get("reason", "")
        if not isinstance(reason, str):
            return _error(400, "'reason' deve ser texto.")
        try:
            item = config.set(key, body["value"], user=getattr(request, "user", None), reason=reason)
        except ValidationError as exc:
            return _error(400, exc.messages)
        return JsonResponse(serialize(item))

    patch = put

    def delete(self, request: HttpRequest, key: str) -> JsonResponse:
        if key not in get_definitions():
            return _error(404, f"Configuração não declarada: {key}")
        reason = request.GET.get("reason", "")
        item = config.reset(key, user=getattr(request, "user", None), reason=reason)
        return JsonResponse(serialize(item))


@method_decorator(csrf_exempt, name="dispatch")
class SettingHistoryView(_Base):
    def get(self, request: HttpRequest, key: str | None = None) -> JsonResponse:
        if key is not None and key not in get_definitions():
            return _error(404, f"Configuração não declarada: {key}")
        limit, offset = _page(request)
        qs = config.history(key).select_related("changed_by")
        total = qs.count()
        return JsonResponse({"count": total, "results": [serialize_change(c) for c in qs[offset : offset + limit]]})


@method_decorator(csrf_exempt, name="dispatch")
class SettingRevealView(_Base):
    action = "reveal"

    def get(self, request: HttpRequest, key: str) -> JsonResponse:
        if key not in get_definitions():
            return _error(404, f"Configuração não declarada: {key}")
        try:
            item = config.reveal(key, user=getattr(request, "user", None), reason=request.GET.get("reason", ""))
        except PermissionError as exc:
            return _error(403, str(exc))
        return JsonResponse({"key": item.key, "value": item.value, "source": item.source})
