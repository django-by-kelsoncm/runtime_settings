# Changelog

## 0.2.0 (2026-12-10)

1. Segredos: opção `secret` (`reveal` ou `write_only`) para configurações `str`. Valor mascarado na REST, no admin, no CLI e no histórico; `GET /<chave>/reveal/` auditado para `reveal`; `write_only` só pode ser trocado (issue #4).
2. Nova ação `reveal` no histórico (migração `0002`).

## 0.1.0 (2026-12-03)

1. Versão inicial: `RUNTIME_SETTINGS`, modelos `Setting` e `SettingChange`, validação por tipo/JSON Schema/validadores, cache, precedência banco > env > padrão, admin opcional, REST opcional, comando `runtime_settings` e sinal `setting_changed`.
