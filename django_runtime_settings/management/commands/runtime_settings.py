from __future__ import annotations

import json
from typing import Any

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError, CommandParser

from django_runtime_settings.core import config


class Command(BaseCommand):
    help = "Lista, lê, altera e restaura configurações online (RUNTIME_SETTINGS)."

    def add_arguments(self, parser: CommandParser) -> None:
        sub = parser.add_subparsers(dest="action", required=True)
        sub.add_parser("list", help="Lista chaves, valor e origem.")
        p_get = sub.add_parser("get", help="Mostra o valor (JSON).")
        p_get.add_argument("key")
        p_set = sub.add_parser("set", help="Altera o valor; VALUE é JSON (texto puro vira string).")
        p_set.add_argument("key")
        p_set.add_argument("value")
        p_set.add_argument("--reason", default="")
        p_set.add_argument("--user", help="username do responsável")
        p_reset = sub.add_parser("reset", help="Remove o valor do banco.")
        p_reset.add_argument("key")
        p_reset.add_argument("--reason", default="")
        p_reset.add_argument("--user", help="username do responsável")
        p_hist = sub.add_parser("history", help="Histórico de alterações.")
        p_hist.add_argument("key", nargs="?")
        p_hist.add_argument("--limit", type=int, default=20)

    @staticmethod
    def _show(item: Any) -> str:
        if item.definition.is_secret:
            return "******" if item.value not in (None, "") else '""'
        return json.dumps(item.value, ensure_ascii=False)

    def _user(self, username: str | None) -> Any:
        if not username:
            return None
        model = get_user_model()
        try:
            return model._default_manager.get_by_natural_key(username)
        except model.DoesNotExist as exc:
            raise CommandError(f"Usuário não encontrado: {username}") from exc

    def handle(self, *args: Any, **opts: Any) -> None:
        action = opts["action"]
        try:
            if action == "list":
                for item in config.all():
                    self.stdout.write(f"{item.key} [{item.source}] = {self._show(item)}")
            elif action == "get":
                if config.resolve(opts["key"]).definition.secret == "write_only":
                    raise CommandError(f"{opts['key']} é somente escrita: não pode ser lida.")
                self.stdout.write(json.dumps(config.get(opts["key"]), ensure_ascii=False, indent=2))
            elif action == "set":
                try:
                    value = json.loads(opts["value"])
                except json.JSONDecodeError:
                    value = opts["value"]
                item = config.set(opts["key"], value, user=self._user(opts["user"]), reason=opts["reason"])
                self.stdout.write(self.style.SUCCESS(f"{item.key} = {self._show(item)}"))
            elif action == "reset":
                item = config.reset(opts["key"], user=self._user(opts["user"]), reason=opts["reason"])
                self.stdout.write(self.style.SUCCESS(f"{item.key} [{item.source}] = {self._show(item)}"))
            elif action == "history":
                for c in config.history(opts["key"])[: opts["limit"]]:
                    who = c.changed_by.get_username() if c.changed_by else "-"
                    self.stdout.write(
                        f"{c.changed_at:%Y-%m-%d %H:%M:%S} {c.key} {c.action} {who}: "
                        f"{json.dumps(c.old_value, ensure_ascii=False)} -> "
                        f"{json.dumps(c.new_value, ensure_ascii=False)}"
                    )
        except KeyError as exc:
            raise CommandError(str(exc.args[0])) from exc
        except ValidationError as exc:
            raise CommandError("; ".join(exc.messages)) from exc
