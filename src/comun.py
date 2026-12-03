"""Utilidades compartidas: modelo de partido y zona horaria."""
from __future__ import annotations

from dataclasses import dataclass, asdict, field
from datetime import datetime, date
from zoneinfo import ZoneInfo

MONTERREY = ZoneInfo("America/Monterrey")

# Abreviaturas de zona horaria que usan las páginas oficiales de EE. UU.
ZONAS_EEUU = {
    "ET": "America/New_York", "EST": "America/New_York", "EDT": "America/New_York",
    "CT": "America/Chicago", "CST": "America/Chicago", "CDT": "America/Chicago",
    "MT": "America/Denver", "MST": "America/Denver", "MDT": "America/Denver",
    "PT": "America/Los_Angeles", "PST": "America/Los_Angeles", "PDT": "America/Los_Angeles",
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0 Safari/537.36 calendario-deportivo"
    ),
    "Accept-Language": "es-MX,es;q=0.9,en;q=0.8",
}


@dataclass
class Partido:
    uid: str                 # identificador estable (no cambia aunque cambie la fecha)
    equipo: str              # "Cowboys", "Rayados", "Texas Tech"
    local: str
    visitante: str
    competicion: str
    fecha: str               # AAAA-MM-DD en hora de Monterrey
    hora: str | None         # HH:MM en hora de Monterrey; None = sin hora oficial
    duracion_min: int
    sede: str | None = None
    estado: str = "programado"   # programado | cancelado | pospuesto | finalizado
    fuente: str = ""
    nota: str | None = None
    extra: dict = field(default_factory=dict)

    @property
    def titulo(self) -> str:
        return f"{self.local} vs {self.visitante}"

    def dict(self) -> dict:
        d = asdict(self)
        d.pop("extra", None)
        return d


def a_monterrey(dt: datetime) -> datetime:
    """Convierte un datetime con zona horaria a la hora de Monterrey."""
    if dt.tzinfo is None:
        raise ValueError("El datetime debe tener zona horaria")
    return dt.astimezone(MONTERREY)


def fecha_hora_mty(dt: datetime) -> tuple[str, str]:
    m = a_monterrey(dt)
    return m.strftime("%Y-%m-%d"), m.strftime("%H:%M")


def hoy_mty() -> date:
    return datetime.now(MONTERREY).date()
