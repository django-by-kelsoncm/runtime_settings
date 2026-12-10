from typing import Any

import pytest
from django.contrib.auth.models import Permission
from django.core.exceptions import ImproperlyConfigured
from django.test import Client, override_settings

from django_runtime_settings import config
from django_runtime_settings.core import invalidate_cache
from django_runtime_settings.forms import RuntimeSettingsForm
from django_runtime_settings.models import Setting, SettingChange
from django_runtime_settings.registry import get_definitions

pytestmark = pytest.mark.django_db
API = "/api/settings/"


@pytest.fixture(autouse=True)
def _clear_cache() -> None:
    invalidate_cache()


@pytest.fixture
def admin(django_user_model: Any) -> Client:
    c = Client()
    c.force_login(django_user_model.objects.create_superuser("admin", "a@a.com", "x"))
    return c


def test_declaracao_invalida() -> None:
    with override_settings(RUNTIME_SETTINGS={"X": {"default": "", "secret": "talvez"}}):
        with pytest.raises(ImproperlyConfigured, match="secret"):
            get_definitions()
    with override_settings(RUNTIME_SETTINGS={"X": {"default": 1, "secret": "reveal"}}):
        with pytest.raises(ImproperlyConfigured, match="tipo str"):
            get_definitions()


def test_codigo_le_o_valor_e_historico_nao_guarda() -> None:
    config.set("TOKEN", "abc", reason="primeiro")
    config.set("TOKEN", "def")
    config.reset("TOKEN")
    assert config.TOKEN == ""
    config.set("CHAVE", "s3gr3do")
    assert config.CHAVE == "s3gr3do"
    assert Setting.objects.get(key="CHAVE").value == "s3gr3do"  # no banco continua em texto
    valores = SettingChange.objects.filter(key__in=["TOKEN", "CHAVE"]).values_list("old_value", "new_value")
    assert valores.count() == 4 and set(valores) == {(None, None)}


def test_rest_mascara(admin: Client) -> None:
    config.set("TOKEN", "abc")
    config.set("CHAVE", "s3gr3do")
    itens = {i["key"]: i for i in admin.get(API).json()["results"]}
    assert itens["TOKEN"]["value"] is None and itens["TOKEN"]["has_value"] and itens["TOKEN"]["secret"] == "reveal"
    assert itens["CHAVE"]["value"] is None and itens["CHAVE"]["secret"] == "write_only"
    assert itens["NOME"]["secret"] is None and itens["NOME"]["value"] == "Sabiá"
    assert admin.get(f"{API}CHAVE/").json()["value"] is None
    r = admin.put(f"{API}CHAVE/", {"value": "novo"}, content_type="application/json")
    assert r.status_code == 200 and r.json()["value"] is None and config.CHAVE == "novo"
    hist = admin.get(f"{API}CHAVE/history/").json()["results"]
    assert all(h["old_value"] is None and h["new_value"] is None for h in hist)
    assert "s3gr3do" not in admin.get(f"{API}history/").content.decode()


def test_rest_revelar(admin: Client) -> None:
    config.set("TOKEN", "abc")
    r = admin.get(f"{API}TOKEN/reveal/?reason=conferir")
    assert r.status_code == 200 and r.json()["value"] == "abc"
    ultima = SettingChange.objects.filter(key="TOKEN").first()
    assert ultima is not None and ultima.action == "reveal" and ultima.reason == "conferir"
    assert ultima.changed_by is not None and ultima.new_value is None


def test_rest_write_only_nunca_revela(admin: Client) -> None:
    config.set("CHAVE", "s3gr3do")
    r = admin.get(f"{API}CHAVE/reveal/")
    assert r.status_code == 403 and "s3gr3do" not in r.content.decode()
    assert admin.get(f"{API}NOME/reveal/").status_code == 403
    assert admin.get(f"{API}NADA/reveal/").status_code == 404


def test_revelar_exige_change(client: Client, django_user_model: Any) -> None:
    config.set("TOKEN", "abc")
    user = django_user_model.objects.create_user("s", password="x", is_staff=True)
    user.user_permissions.add(Permission.objects.get(codename="view_setting"))
    client.force_login(user)
    assert client.get(f"{API}TOKEN/").status_code == 200
    assert client.get(f"{API}TOKEN/reveal/").status_code == 403


def test_env_vale_para_segredo(monkeypatch: pytest.MonkeyPatch, admin: Client) -> None:
    monkeypatch.setenv("TEST_TOKEN", "do-env")
    assert config.TOKEN == "do-env"
    item = {i["key"]: i for i in admin.get(API).json()["results"]}["TOKEN"]
    assert item["source"] == "env" and item["value"] is None and item["has_value"]


def test_formulario() -> None:
    config.set("TOKEN", "abc")
    config.set("CHAVE", "s3gr3do")
    form = RuntimeSettingsForm()
    assert form.initial["TOKEN"] == "abc" and form.initial["CHAVE"] == ""
    html = str(form["CHAVE"]) + str(form["TOKEN"])
    assert 'type="password"' in html and "s3gr3do" not in html and "Mostrar" in html
    dados = {k: ("" if v is None else v) for k, v in form.initial.items() if not isinstance(v, (dict, list, bool))}
    dados.update(
        {"PESOS__cursos": 1.0, "PESOS__cnes": 1.0, "PESOS__cidade": 0.25, "LISTA": '["a", "b"]', "ATIVO": "on"}
    )
    dados["CHAVE"] = ""  # em branco mantém
    form = RuntimeSettingsForm(dados)
    assert form.is_valid(), form.errors
    assert "CHAVE" not in form.changed_values()
    dados["CHAVE"] = "rodado"
    form = RuntimeSettingsForm(dados)
    assert form.is_valid() and form.save() == ["CHAVE"] and config.CHAVE == "rodado"


def test_pagina_do_admin(admin: Client) -> None:
    config.set("CHAVE", "s3gr3do")
    html = admin.get("/admin/django_runtime_settings/setting/").content.decode()
    assert "s3gr3do" not in html and "Segredo (write_only)" in html


def test_cli_mascara() -> None:
    from io import StringIO

    from django.core.management import CommandError, call_command

    config.set("CHAVE", "s3gr3do")
    out = StringIO()
    call_command("runtime_settings", "list", stdout=out)
    call_command("runtime_settings", "set", "TOKEN", "abc", stdout=out)
    assert "s3gr3do" not in out.getvalue() and "abc" not in out.getvalue() and "CHAVE [db] = ******" in out.getvalue()
    with pytest.raises(CommandError, match="somente escrita"):
        call_command("runtime_settings", "get", "CHAVE")
