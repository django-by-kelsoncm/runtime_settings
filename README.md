# django-runtime-settings

[![PyPI](https://img.shields.io/pypi/v/django-runtime-settings)](https://pypi.org/project/django-runtime-settings/)
[![Tests](https://github.com/django-by-kelsoncm/runtime_settings/actions/workflows/test.yml/badge.svg)](https://github.com/django-by-kelsoncm/runtime_settings/actions/workflows/test.yml)

Configurações Django alteráveis em tempo de execução, sem deploy.

1. Declaração das chaves e padrões no `settings.py` (`RUNTIME_SETTINGS`).
2. Valores JSON validados por tipo, JSON Schema e/ou validadores Python.
3. Precedência: **banco > variável de ambiente > padrão do código**.
4. Cache pelo framework de cache do Django, invalidado ao salvar.
5. Histórico de alterações: quem, quando, antes e depois, motivo.
6. Django admin opcional, com um campo por item (não JSON cru).
7. API REST opcional, sem dependências, para projetos que não usam o Django admin.
8. Comando `manage.py runtime_settings`.
9. Única dependência: Django ≥ 5.2. Python ≥ 3.10.

Documentação: <https://django-by-kelsoncm.github.io/runtime_settings/>

## Instalação

```bash
pip install django-runtime-settings
# opcional: JSON Schema completo (sem ele, um subconjunto embutido é usado)
pip install "django-runtime-settings[jsonschema]"
```

```python
INSTALLED_APPS = [..., "django_runtime_settings"]

RUNTIME_SETTINGS = {
    "SUGESTAO_PESOS": {
        "default": {"cursos": 1.0, "cnes": 1.0, "cidade": 0.25},
        "schema": {"type": "object", "additionalProperties": {"type": "number", "minimum": 0}},
        "env": "SUGESTAO_PESOS",  # JSON na variável de ambiente
        "description": "Pesos da sugestão de contatos",
        "group": "Sugestões",
    },
    "IA_LIMIAR": {"default": 0.7, "type": float, "schema": {"minimum": 0, "maximum": 1}},
    "IA_MAX_SUGESTOES": {"default": 10, "validators": ["meuapp.validators.positivo"], "env": True},
}
```

```bash
python manage.py migrate
```

## Uso

```python
from django_runtime_settings import config

config.IA_LIMIAR                     # 0.7
config.get("SUGESTAO_PESOS")["cidade"]
config.set("IA_LIMIAR", 0.8, user=request.user, reason="ajuste")
config.reset("IA_LIMIAR")            # volta para env ou padrão
config.history("IA_LIMIAR")          # QuerySet de SettingChange
```

## Segredos

Tokens e senhas com `"secret": "reveal"` (campo de senha com botão *Mostrar*; revelação auditada) ou `"secret": "write_only"` (nunca exibido; só rotação). O valor sai mascarado da REST, do admin, do CLI e do histórico; o código lê normalmente. Detalhes em [docs/configuration.md](docs/configuration.md#segredos).

## Interfaces

1. **Django admin**: com `django.contrib.admin` instalado, aparece em *Configurações online*.
2. **REST**: `path("api/settings/", include("django_runtime_settings.urls"))`.
   1. `GET /` lista; `GET|PUT|DELETE /<chave>/`; `GET /<chave>/history/`; `GET /history/`; `GET /<chave>/reveal/` (segredos `reveal`).
   2. `PUT` recebe `{"value": ..., "reason": "..."}`.
   3. Permissão: `RUNTIME_SETTINGS_PERMISSION = "meuapp.perms.pode"` (função `(request, action) -> bool`, `action` em `view`/`change`/`reveal`). Padrão: staff com `view_setting`/`change_setting`.
3. **CLI**: `python manage.py runtime_settings list|get|set|reset|history`.

## Comparação

| | django-runtime-settings | django-constance | django-dynamic-preferences |
|---|---|---|---|
| Valores JSON com schema | sim | não | parcial |
| Histórico de alterações | sim | não | não |
| Fallback para env | sim | não | não |
| UI sem Django admin | REST embutida | não | via DRF |
| Dependências | só Django | Django (+ redis opcional) | Django (+ DRF opcional) |

## Desenvolvimento

```bash
pip install -e ".[dev]"
pre-commit install
pytest --cov=django_runtime_settings
ruff check . && ruff format --check . && mypy django_runtime_settings
```

## Licença

MIT.
