"""Configurações Django alteráveis online."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

__version__ = "0.2.0"

if TYPE_CHECKING:
    from .core import RuntimeConfig

    config: RuntimeConfig


def __getattr__(name: str) -> Any:
    # Import tardio: permite ``from django_runtime_settings import config`` em settings/urls sem carregar models cedo.
    if name == "config":
        from .core import config

        return config
    raise AttributeError(name)


__all__ = ["config", "__version__"]
