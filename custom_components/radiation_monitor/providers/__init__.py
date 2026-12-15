"""National radiation data providers, one per country."""
from __future__ import annotations

from .at import AustriaProvider
from .base import Provider, Reading
from .be import BelgiumProvider
from .cz import CzechProvider
from .de import GermanyProvider
from .ee import EstoniaProvider
from .es import SpainProvider
from .fi import FinlandProvider
from .fr import FranceProvider
from .hu import HungaryProvider
from .pl import PolandProvider
from .pt import PortugalProvider
from .se import SwedenProvider
from .sk import SlovakiaProvider

PROVIDER_CLASSES: dict[str, type[Provider]] = {
    cls.country: cls
    for cls in (
        AustriaProvider,
        BelgiumProvider,
        CzechProvider,
        EstoniaProvider,
        FinlandProvider,
        FranceProvider,
        GermanyProvider,
        HungaryProvider,
        PolandProvider,
        PortugalProvider,
        SlovakiaProvider,
        SpainProvider,
        SwedenProvider,
    )
}

COUNTRY_NAMES: dict[str, str] = {code: cls.country_name for code, cls in PROVIDER_CLASSES.items()}

__all__ = ["PROVIDER_CLASSES", "COUNTRY_NAMES", "Provider", "Reading"]
