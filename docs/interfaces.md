# Interfaces

## Django admin

Opcional: só é carregado com `django.contrib.admin` em `INSTALLED_APPS`.

1. *Configurações* é uma página única com todas as chaves, agrupadas por `group`.
2. Escalares viram campos tipados (número com mínimo/máximo, booleano, texto, escolha para `enum`).
3. Dicts de escalares viram um subcampo por item.
4. Demais valores (listas, objetos aninhados) viram um campo JSON validado.
5. Cada chave mostra a origem (`db`, `env`, `default`), o padrão e o botão *Restaurar padrão*.
6. *Histórico de configurações* é somente leitura.

## REST

```python
urlpatterns = [path("api/settings/", include("django_runtime_settings.urls"))]
```

| Método | Rota | Ação |
|---|---|---|
| `GET` | `/` | Lista `{"results": [...]}` |
| `GET` | `/<chave>/` | Valor, origem, padrão, schema, descrição |
| `PUT`/`PATCH` | `/<chave>/` | Corpo `{"value": ..., "reason": "..."}` |
| `DELETE` | `/<chave>/?reason=...` | Restaura |
| `GET` | `/<chave>/history/`, `/history/` | `{"count", "results"}`; `?limit=&offset=` |
| `GET` | `/<chave>/reveal/?reason=...` | Valor de um segredo `reveal`; registra `reveal` no histórico (403 para `write_only` e não secretos) |

Respostas de erro: `{"detail": ...}` com 400 (validação), 401, 403 ou 404.
As views são isentas de CSRF: proteja-as com autenticação por token/cabeçalho no projeto, via `RUNTIME_SETTINGS_PERMISSION` e middleware próprio.

## CLI

```bash
python manage.py runtime_settings list
python manage.py runtime_settings get IA_LIMIAR
python manage.py runtime_settings set IA_LIMIAR 0.8 --user kelson --reason "ajuste"
python manage.py runtime_settings reset IA_LIMIAR
python manage.py runtime_settings history IA_LIMIAR --limit 10
```
