"""Formulário com um campo por configuração (e um subcampo por item de dicts escalares)."""

from __future__ import annotations

from typing import Any

from django import forms
from django.core.exceptions import ValidationError

from .core import ResolvedSetting, config

SEP = "__"
_SCALARS = {"boolean", "integer", "number", "string"}


def _scalar_type(schema: dict[str, Any] | None) -> str | None:
    if not schema:
        return None
    t = schema.get("type")
    return t if isinstance(t, str) and t in _SCALARS else None


class RevealablePasswordInput(forms.PasswordInput):
    """Campo de senha com o valor atual e um botão que mostra ou oculta o texto."""

    template_name = "django_runtime_settings/widgets/revealable_password.html"

    def __init__(self, attrs: dict[str, Any] | None = None) -> None:
        super().__init__(attrs, render_value=True)


def _secret_field(mode: str, schema: dict[str, Any], label: str, help_text: str) -> forms.Field:
    if mode == "reveal":
        widget: forms.Widget = RevealablePasswordInput()
    else:
        widget = forms.PasswordInput(render_value=False, attrs={"autocomplete": "new-password"})
        help_text = " ".join(filter(None, [help_text, "Valor oculto: deixe em branco para manter o atual."]))
    return forms.CharField(
        required=False, max_length=schema.get("maxLength"), strip=False, widget=widget, label=label, help_text=help_text
    )


def _scalar_field(schema: dict[str, Any], label: str, help_text: str = "") -> forms.Field:
    t = schema["type"]
    kwargs: dict[str, Any] = {"label": label, "help_text": help_text}
    if "enum" in schema:
        return forms.TypedChoiceField(
            choices=[(v, str(v)) for v in schema["enum"]],
            coerce=lambda v, enum=schema["enum"]: next((e for e in enum if str(e) == v), v),
            **kwargs,
        )
    if t == "boolean":
        return forms.BooleanField(required=False, **kwargs)
    if t in ("integer", "number"):
        bounds = {"min_value": schema.get("minimum"), "max_value": schema.get("maximum")}
        cls = forms.IntegerField if t == "integer" else forms.FloatField
        return cls(**kwargs, **{k: v for k, v in bounds.items() if v is not None})
    return forms.CharField(
        required=schema.get("minLength", 0) > 0,
        max_length=schema.get("maxLength"),
        strip=False,
        **kwargs,
    )


def object_subkeys(item: ResolvedSetting) -> dict[str, dict[str, Any]] | None:
    """Se a configuração é um dict de escalares, devolve ``{subchave: schema}``; senão ``None``."""
    schema = item.definition.schema or {}
    if schema.get("type") != "object" or not isinstance(item.value, dict):
        return None
    props: dict[str, Any] = schema.get("properties", {})
    extra = schema.get("additionalProperties", True)
    keys = list(dict.fromkeys([*props, *item.default, *item.value])) if isinstance(item.default, dict) else list(props)
    result: dict[str, dict[str, Any]] = {}
    for sub in keys:
        sub_schema = props.get(sub, extra if isinstance(extra, dict) else None)
        if _scalar_type(sub_schema) is None:
            return None
        assert sub_schema is not None
        result[str(sub)] = sub_schema
    return result or None


class RuntimeSettingsForm(forms.Form):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.items: list[ResolvedSetting] = config.all()
        self.layout: list[tuple[ResolvedSetting, list[str]]] = []
        for item in self.items:
            names: list[str] = []
            subkeys = object_subkeys(item)
            scalar = _scalar_type(item.definition.schema)
            if subkeys is not None:
                for sub, sub_schema in subkeys.items():
                    name = f"{item.key}{SEP}{sub}"
                    field = _scalar_field(sub_schema, sub)
                    field.required = False  # chave ausente é omitida; "required" do schema decide
                    self.fields[name] = field
                    self.initial[name] = item.value.get(sub)
                    names.append(name)
            elif item.definition.secret is not None:
                self.fields[item.key] = _secret_field(
                    item.definition.secret, item.definition.schema or {}, item.key, item.definition.description
                )
                self.initial[item.key] = item.value if item.definition.secret == "reveal" else ""
                names.append(item.key)
            elif scalar is not None:
                self.fields[item.key] = _scalar_field(
                    item.definition.schema or {}, item.key, item.definition.description
                )
                self.initial[item.key] = item.value
                names.append(item.key)
            else:
                self.fields[item.key] = forms.JSONField(
                    label=item.key, help_text=item.definition.description, required=False
                )
                self.initial[item.key] = item.value
                names.append(item.key)
            self.layout.append((item, names))

    def clean(self) -> dict[str, Any]:
        cleaned = super().clean() or {}
        self.values: dict[str, Any] = {}
        for item, names in self.layout:
            subkeys = object_subkeys(item)
            if subkeys is not None:
                value: Any = {}
                for sub in subkeys:
                    v = cleaned.get(f"{item.key}{SEP}{sub}")
                    if v is not None and v != "":
                        value[sub] = v
            else:
                if item.key not in cleaned:
                    continue
                value = cleaned[item.key]
                if item.definition.secret == "write_only" and value == "":
                    continue  # em branco mantém o segredo atual
            try:
                item.definition.validate(value)
            except ValidationError as exc:
                for msg in exc.messages:
                    self.add_error(names[0], msg)
                continue
            self.values[item.key] = value
        return cleaned

    def changed_values(self) -> dict[str, Any]:
        """Somente as chaves cujo valor final difere do atual."""
        current = {i.key: i.value for i in self.items}
        return {k: v for k, v in self.values.items() if v != current.get(k)}

    def save(self, user: Any = None, reason: str = "") -> list[str]:
        changed = self.changed_values()
        for key, value in changed.items():
            config.set(key, value, user=user, reason=reason)
        return list(changed)
