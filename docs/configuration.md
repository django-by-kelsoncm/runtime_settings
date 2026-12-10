# Configuração

## `RUNTIME_SETTINGS`

Dict `chave -> opções`. Chaves não declaradas são rejeitadas em leitura e escrita.

| Opção | Obrigatória | Descrição |
|---|---|---|
| `default` | sim | Valor padrão (qualquer JSON). Devolvido como cópia. |
| `type` | não | `bool`, `int`, `float`, `str`, `list` ou `dict`; vira `{"type": ...}` no schema. |
| `schema` | não | JSON Schema. Sem `type` nem `schema`, o tipo é inferido do `default`. |
| `validators` | não | Lista de chamáveis (ou caminhos pontuados) que levantam `ValidationError`. |
| `env` | não | Nome da variável de ambiente, ou `True` para usar a própria chave. Lida como JSON; se não for JSON, vira texto. Valor inválido é ignorado. |
| `description` | não | Texto de ajuda. |
| `group` | não | Agrupamento no admin. |
| `secret` | não | `"reveal"` ou `"write_only"`; só para `str`. Ver [Segredos](#segredos). |

O `manage.py check` valida a declaração (`django_runtime_settings.E001`) e se cada `default` passa na própria validação (`E002`).

## Segredos

Para tokens, chaves e senhas que precisam ser trocados sem deploy:

```python
RUNTIME_SETTINGS = {
    "INTEGRACAO_TOKEN": {"default": "", "type": str, "secret": "reveal", "env": True},
    "OAUTH_CLIENT_SECRET": {"default": "", "type": str, "secret": "write_only", "env": True},
}
```

1. `reveal`: o admin mostra um campo de senha com o botão *Mostrar*. Pela REST, o valor só sai em `GET /<chave>/reveal/`, que exige a ação `reveal` (padrão: `change_setting`) e grava uma linha `reveal` no histórico.
2. `write_only`: o valor nunca é mostrado. No admin, deixar o campo em branco mantém o valor; para trocar, informe um novo (rotação). `reveal/` responde 403 e `runtime_settings get` recusa.
3. Nos dois modos, a lista e o detalhe REST trazem `value` e `default` nulos, `secret` e `has_value`; o histórico guarda quem, quando e o motivo, mas `old_value` e `new_value` ficam nulos; o CLI mostra `******`.
4. O código lê normalmente (`config.INTEGRACAO_TOKEN`) e a variável de ambiente continua valendo.
5. O valor fica em texto na tabela `Setting`: a proteção é da interface e da API, não do banco.

## JSON Schema

Com o extra `[jsonschema]`, usa `jsonschema` (Draft 2020-12). Sem ele, o subconjunto embutido cobre:
`type` (inclusive lista de tipos), `enum`, `const`, `properties`, `required`, `additionalProperties`,
`items`, `minItems`, `maxItems`, `minimum`, `maximum`, `exclusiveMinimum`, `exclusiveMaximum`,
`minLength`, `maxLength`, `pattern`.

## `RUNTIME_SETTINGS_CACHE`

```python
RUNTIME_SETTINGS_CACHE = {"alias": "default", "timeout": 300, "prefix": "runtime_settings"}
```

1. Uma única entrada de cache guarda todos os valores do banco: no máximo uma consulta por `timeout`.
2. `timeout = 0` desliga o cache.
3. `config.set()`/`config.reset()` invalidam a entrada (também após o commit).
4. Em vários processos, use um cache compartilhado (Redis, Memcached, banco). Com `LocMemCache`, cada processo só vê a alteração quando o TTL vence.

## `RUNTIME_SETTINGS_PERMISSION`

Função `(request, action) -> bool` (ou caminho pontuado) usada pelas views REST. `action` é `view` ou `change`.
Padrão: usuário staff com `django_runtime_settings.view_setting` / `change_setting`.
