"""Integração opcional com o Django admin (carregada só se ``django.contrib.admin`` estiver instalado)."""

from __future__ import annotations

from typing import Any

from django.contrib import admin, messages
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import path, reverse

from .core import config
from .forms import RuntimeSettingsForm
from .models import Setting, SettingChange


@admin.register(Setting)
class SettingAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    """A lista de ``Setting`` vira uma página única com o formulário de todas as configurações."""

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def get_urls(self) -> list[Any]:
        info = self.opts.app_label, self.opts.model_name
        return [
            path("", self.admin_site.admin_view(self.settings_view), name="%s_%s_changelist" % info),
            path(
                "<str:key>/reset/",
                self.admin_site.admin_view(self.reset_view),
                name="%s_%s_reset" % info,
            ),
        ]

    def settings_view(self, request: HttpRequest) -> HttpResponse:
        if not self.has_view_permission(request):
            from django.core.exceptions import PermissionDenied

            raise PermissionDenied
        can_change = self.has_change_permission(request)
        if request.method == "POST" and can_change:
            form = RuntimeSettingsForm(request.POST)
            if form.is_valid():
                changed = form.save(user=request.user, reason=request.POST.get("_reason", ""))
                if changed:
                    messages.success(request, f"Configurações alteradas: {', '.join(changed)}.")
                else:
                    messages.info(request, "Nenhuma alteração.")
                return HttpResponseRedirect(request.path)
        else:
            form = RuntimeSettingsForm()
        groups: dict[str, list[dict[str, Any]]] = {}  # segredos aparecem mascarados (ver o template)
        for item, names in form.layout:
            groups.setdefault(item.definition.group or "", []).append(
                {"item": item, "fields": [form[n] for n in names]}
            )
        context = {
            **self.admin_site.each_context(request),
            "title": str(self.opts.verbose_name_plural).capitalize(),
            "opts": self.opts,
            "form": form,
            "groups": groups,
            "can_change": can_change,
            "history_url": reverse("admin:django_runtime_settings_settingchange_changelist"),
        }
        return TemplateResponse(request, "admin/django_runtime_settings/settings.html", context)

    def reset_view(self, request: HttpRequest, key: str) -> HttpResponse:
        if request.method != "POST" or not self.has_change_permission(request):
            from django.core.exceptions import PermissionDenied

            raise PermissionDenied
        try:
            config.reset(key, user=request.user, reason=request.POST.get("_reason", ""))
        except KeyError:
            messages.error(request, f"Configuração não declarada: {key}")
        else:
            messages.success(request, f"{key} restaurada.")
        return HttpResponseRedirect(reverse("admin:django_runtime_settings_setting_changelist"))


@admin.register(SettingChange)
class SettingChangeAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("changed_at", "key", "action", "changed_by", "reason")
    list_filter = ("key", "action")
    search_fields = ("key", "reason")
    date_hierarchy = "changed_at"
    readonly_fields = ("key", "action", "old_value", "new_value", "changed_at", "changed_by", "reason")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False
