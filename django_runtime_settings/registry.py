"""Leitura da declaração ``RUNTIME_SETTINGS`` do ``settings.py``."""

from __future__ import annotations

import copy
import json
import os
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.utils.module_loading import import_string

from .schema import validate_schema

_PY_TYPES: dict[type, str] = {
    bool: "boolean",
    int: "integer",
    float: "number",
    str: "string",
    list: "array",
    dict: "object",
}

Validator = Callable[[Any], None]

SECRET_MODES = ("reveal", "write_only")
"""Modos de segredo: ``reveal`` pode ser revelado (e a revelação fica no histórico); ``write_only`` nunca."""


@dataclass(frozen=True)
class SettingDef:
    """Uma configuração declarada."""

    key: str
    default: Any
    description: str = ""
    group: str = ""
    schema: dict[str, Any] | None = None
    validators: tuple[Validator, ...] = field(default_factory=tuple)
    env: str | None = None
    secret: str | None = None

    @property
    def is_secret(self) -> bool:
        return self.secret is not None

    def validate(self, value: Any) -> None:
        """Valida pelo schema e depois pelos validadores Python."""
        if self.schema is not None:
            validate_schema(value, self.schema)
        for validator in self.validators:
            validator(value)

    def env_value(self) -> tuple[bool, Any]:
        """Retorna ``(True, valor)`` se a variável de ambiente existir e for válida."""
        if not self.env or self.env not in os.environ:
            return False, None
        raw = os.environ[self.env]
        try:
            value = json.loads(raw)
        except json.JSONDecodeError:
            value = raw
        try:
            self.validate(value)
        except ValidationError:
            return False, None
        return True, value

    def get_default(self) -> Any:
        return copy.deepcopy(self.default)


def _build(key: str, spec: Any) -> SettingDef:
    if not isinstance(spec, dict) or "default" not in spec:
        raise ImproperlyConfigured(f"RUNTIME_SETTINGS[{key!r}] precisa ser um dict com a chave 'default'.")
    unknown = set(spec) - {"default", "description", "group", "schema", "type", "validators", "env", "secret"}
    if unknown:
        raise ImproperlyConfigured(f"RUNTIME_SETTINGS[{key!r}]: opções desconhecidas {sorted(unknown)}.")
    schema = spec.get("schema")
    py_type = spec.get("type")
    if py_type is not None:
        if py_type not in _PY_TYPES:
            raise ImproperlyConfigured(f"RUNTIME_SETTINGS[{key!r}]: 'type' deve ser um de {list(_PY_TYPES)}.")
        if schema is None:
            schema = {"type": _PY_TYPES[py_type]}
        elif "type" not in schema:
            schema = {**schema, "type": _PY_TYPES[py_type]}
    elif schema is None:
        default = spec["default"]
        for t, name in _PY_TYPES.items():
            if type(default) is t:
                schema = {"type": name}
                break
    validators: list[Validator] = []
    for v in spec.get("validators", ()):
        validators.append(import_string(v) if isinstance(v, str) else v)
    secret = spec.get("secret")
    if secret is not None:
        if secret not in SECRET_MODES:
            raise ImproperlyConfigured(f"RUNTIME_SETTINGS[{key!r}]: 'secret' deve ser um de {list(SECRET_MODES)}.")
        if (schema or {}).get("type") != "string":
            raise ImproperlyConfigured(f"RUNTIME_SETTINGS[{key!r}]: 'secret' só vale para configurações do tipo str.")
    env = spec.get("env")
    if env is True:
        env = key
    return SettingDef(
        key=key,
        default=spec["default"],
        description=spec.get("description", ""),
        group=spec.get("group", ""),
        schema=schema,
        validators=tuple(validators),
        env=env or None,
        secret=secret,
    )


def get_definitions() -> dict[str, SettingDef]:
    """Lê ``settings.RUNTIME_SETTINGS`` (relido a cada chamada, para respeitar ``override_settings``)."""
    raw = getattr(settings, "RUNTIME_SETTINGS", {})
    if not isinstance(raw, dict):
        raise ImproperlyConfigured("RUNTIME_SETTINGS deve ser um dict.")
    return {key: _build(key, spec) for key, spec in raw.items()}


def get_definition(key: str) -> SettingDef:
    defs = get_definitions()
    if key not in defs:
        raise KeyError(f"Configuração não declarada em RUNTIME_SETTINGS: {key!r}")
    return defs[key]


def cache_options() -> dict[str, Any]:
    opts: dict[str, Any] = {"alias": "default", "timeout": 300, "prefix": "runtime_settings"}
    opts.update(getattr(settings, "RUNTIME_SETTINGS_CACHE", {}))
    return opts
