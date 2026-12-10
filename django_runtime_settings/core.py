"""API Python: ``config.CHAVE``, ``config.get()``, ``config.set()``, ``config.reset()``."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal

from django.core.cache import caches
from django.db import transaction

from . import registry
from .signals import setting_changed

if TYPE_CHECKING:
    from django.contrib.auth.base_user import AbstractBaseUser
    from django.contrib.auth.models import AnonymousUser

Source = Literal["db", "env", "default"]

_CACHE_KEY = "values"


@dataclass(frozen=True)
class ResolvedSetting:
    key: str
    value: Any
    source: Source
    default: Any
    definition: registry.SettingDef


def _cache_key() -> str:
    return f"{registry.cache_options()['prefix']}:{_CACHE_KEY}"


def _cache_timeout() -> int:
    return int(registry.cache_options()["timeout"])


def _cache() -> Any:
    return caches[registry.cache_options()["alias"]]


def _db_values() -> dict[str, Any]:
    """Valores do banco, via cache (uma entrada para todas as chaves)."""
    from .models import Setting

    timeout = _cache_timeout()
    if timeout > 0:
        cached = _cache().get(_cache_key())
        if cached is not None:
            return dict(cached)
    values = dict(Setting.objects.values_list("key", "value"))
    if timeout > 0:
        _cache().set(_cache_key(), values, timeout)
    return values


def invalidate_cache() -> None:
    """Apaga a entrada de cache; a próxima leitura vai ao banco."""
    _cache().delete(_cache_key())


class RuntimeConfig:
    """Acesso às configurações declaradas em ``RUNTIME_SETTINGS``. Precedência: banco > env > padrão."""

    def resolve(self, key: str) -> ResolvedSetting:
        definition = registry.get_definition(key)
        return self._resolve(definition, _db_values())

    def _resolve(self, definition: registry.SettingDef, db: dict[str, Any]) -> ResolvedSetting:
        default = definition.get_default()
        if definition.key in db:
            return ResolvedSetting(definition.key, db[definition.key], "db", default, definition)
        found, env_value = definition.env_value()
        if found:
            return ResolvedSetting(definition.key, env_value, "env", default, definition)
        return ResolvedSetting(definition.key, default, "default", default, definition)

    def all(self) -> list[ResolvedSetting]:
        db = _db_values()
        return [self._resolve(d, db) for d in registry.get_definitions().values()]

    def get(self, key: str) -> Any:
        return self.resolve(key).value

    def __getattr__(self, key: str) -> Any:
        if key.startswith("_"):
            raise AttributeError(key)
        try:
            return self.get(key)
        except KeyError as exc:
            raise AttributeError(str(exc)) from exc

    def __dir__(self) -> list[str]:
        return sorted(set(super().__dir__()) | set(registry.get_definitions()))

    def validate(self, key: str, value: Any) -> None:
        registry.get_definition(key).validate(value)

    def set(
        self,
        key: str,
        value: Any,
        *,
        user: AbstractBaseUser | AnonymousUser | None = None,
        reason: str = "",
    ) -> ResolvedSetting:
        """Valida e grava ``value`` no banco, registrando o histórico."""
        from .models import Setting, SettingChange

        definition = registry.get_definition(key)
        definition.validate(value)
        user_obj = user if user is not None and getattr(user, "pk", None) is not None else None
        with transaction.atomic():
            old = self.resolve(key).value
            Setting.objects.update_or_create(key=key, defaults={"value": value, "updated_by": user_obj})
            SettingChange.objects.create(
                key=key,
                action=SettingChange.Action.SET,
                old_value=None if definition.is_secret else old,
                new_value=None if definition.is_secret else value,
                changed_by=user_obj,
                reason=reason,
            )
            self._after_change(key, old, value, user_obj)
        return self.resolve(key)

    def reset(
        self, key: str, *, user: AbstractBaseUser | AnonymousUser | None = None, reason: str = ""
    ) -> ResolvedSetting:
        """Remove o valor do banco; volta a valer env ou o padrão do código."""
        from .models import Setting, SettingChange

        definition = registry.get_definition(key)
        user_obj = user if user is not None and getattr(user, "pk", None) is not None else None
        with transaction.atomic():
            old = Setting.objects.filter(key=key).values_list("value", flat=True).first()
            deleted, _ = Setting.objects.filter(key=key).delete()
            if deleted:
                invalidate_cache()
                new = self.resolve(key).value
                SettingChange.objects.create(
                    key=key,
                    action=SettingChange.Action.RESET,
                    old_value=None if definition.is_secret else old,
                    new_value=None if definition.is_secret else new,
                    changed_by=user_obj,
                    reason=reason,
                )
                self._after_change(key, old, new, user_obj)
        return self.resolve(key)

    def reveal(
        self, key: str, *, user: AbstractBaseUser | AnonymousUser | None = None, reason: str = ""
    ) -> ResolvedSetting:
        """Devolve o valor de um segredo ``reveal`` e registra a revelação no histórico.

        Levanta ``PermissionError`` se a configuração não for secreta ou for ``write_only``.
        """
        from .models import SettingChange

        definition = registry.get_definition(key)
        if definition.secret != "reveal":
            raise PermissionError(f"{key} não pode ser revelada.")
        user_obj = user if user is not None and getattr(user, "pk", None) is not None else None
        SettingChange.objects.create(key=key, action=SettingChange.Action.REVEAL, changed_by=user_obj, reason=reason)
        return self.resolve(key)

    def history(self, key: str | None = None) -> Any:
        from .models import SettingChange

        qs = SettingChange.objects.all()
        if key is not None:
            registry.get_definition(key)
            qs = qs.filter(key=key)
        return qs

    @staticmethod
    def _after_change(key: str, old: Any, new: Any, user: Any) -> None:
        invalidate_cache()
        transaction.on_commit(invalidate_cache)
        transaction.on_commit(
            lambda: setting_changed.send(sender=RuntimeConfig, key=key, old_value=old, new_value=new, user=user)
        )


config = RuntimeConfig()
