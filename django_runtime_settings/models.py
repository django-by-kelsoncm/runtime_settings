from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class Setting(models.Model):
    """Valor sobrescrito no banco. Chaves sem linha usam env ou o padrão do código."""

    key = models.CharField(_("chave"), max_length=255, unique=True)
    value = models.JSONField(_("valor"), null=True)
    updated_at = models.DateTimeField(_("alterado em"), auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("alterado por"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    class Meta:
        verbose_name = _("configuração")
        verbose_name_plural = _("configurações")
        ordering = ["key"]

    def __str__(self) -> str:
        return self.key


class SettingChange(models.Model):
    """Histórico de alterações."""

    class Action(models.TextChoices):
        SET = "set", _("alterado")
        RESET = "reset", _("restaurado")
        REVEAL = "reveal", _("revelado")

    key = models.CharField(_("chave"), max_length=255, db_index=True)
    action = models.CharField(_("ação"), max_length=10, choices=Action.choices, default=Action.SET)
    old_value = models.JSONField(_("valor anterior"), null=True, blank=True)
    new_value = models.JSONField(_("novo valor"), null=True, blank=True)
    changed_at = models.DateTimeField(_("alterado em"), auto_now_add=True, db_index=True)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("alterado por"),
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    reason = models.TextField(_("motivo"), blank=True, default="")

    class Meta:
        verbose_name = _("alteração de configuração")
        verbose_name_plural = _("histórico de configurações")
        ordering = ["-changed_at", "-id"]

    def __str__(self) -> str:
        return f"{self.key} @ {self.changed_at:%Y-%m-%d %H:%M}"
