"""Texas Tech Red Raiders (fútbol americano) — fuente oficial:
https://texastech.com/sports/football/schedule

La página incluye los datos del calendario en un bloque <script id="__NUXT_DATA__">
(formato "devalue"). Cada partido trae su id oficial, fecha, hora con zona ("7:00 PM CT"),
indicador local/visitante/neutral, rival, sede y torneo (Big 12 Championship, bowls, CFP).
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

from comun import HEADERS, ZONAS_EEUU, Partido, fecha_hora_mty

URL = "https://texastech.com/sports/football/schedule"
EQUIPO = "Texas Tech"

# Valores especiales del formato devalue
_ESPECIALES = {-1: None, -2: None, -3: float("nan"), -4: float("inf"), -5: float("-inf"), -6: -0.0}


def hidratar(datos: list):
    """Reconstruye el objeto original a partir del arreglo plano de devalue."""
    memo: dict[int, object] = {}

    def h(i):
        if isinstance(i, int) and i in _ESPECIALES:
            return _ESPECIALES[i]
        if i in memo:
            return memo[i]
        v = datos[i]
        if isinstance(v, list):
            if v and isinstance(v[0], str) and v[0] in (
                "Reactive", "ShallowReactive", "Ref", "ShallowRef", "EmptyRef", "EmptyShallowRef"
            ):
                if v[0].startswith("Empty"):
                    memo[i] = None
                else:
                    memo[i] = h(v[1])
                return memo[i]
            if v and isinstance(v[0], str) and v[0] == "Date":
                memo[i] = v[1]
                return memo[i]
            if v and isinstance(v[0], str) and v[0] in ("Set", "Map", "Object", "BigInt", "RegExp", "null"):
                memo[i] = None
                return None
            out: list = []
            memo[i] = out
            out.extend(h(x) for x in v)
            return out
        if isinstance(v, dict):
            out_d: dict = {}
            memo[i] = out_d
            for k, x in v.items():
                out_d[k] = h(x)
            return out_d
        memo[i] = v
        return v

    return h(0)


def _buscar_partidos(obj, encontrados, vistos):
    if id(obj) in vistos:
        return
    vistos.add(id(obj))
    if isinstance(obj, dict):
        if {"opponent", "time", "date", "location_indicator"} <= obj.keys():
            encontrados.append(obj)
        for v in obj.values():
            _buscar_partidos(v, encontrados, vistos)
    elif isinstance(obj, list):
        for v in obj:
            _buscar_partidos(v, encontrados, vistos)


def _titulo(x):
    if isinstance(x, dict):
        return (x.get("title") or x.get("name") or "").strip()
    return (x or "").strip() if isinstance(x, str) else ""


def obtener(html: str | None = None) -> tuple[list[Partido], list[str]]:
    if html is None:
        r = requests.get(URL, headers=HEADERS, timeout=30)
        r.raise_for_status()
        html = r.text
    m = re.search(r'<script[^>]*id="__NUXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        raise RuntimeError("texastech.com: no se encontró el bloque de datos del calendario")
    raiz = hidratar(json.loads(m.group(1)))

    crudos: list[dict] = []
    _buscar_partidos(raiz, crudos, set())
    if not crudos:
        raise RuntimeError("texastech.com: no se encontraron partidos en los datos")

    partidos, avisos, ids = [], [], set()
    for g in crudos:
        gid = g.get("id")
        if gid in ids:
            continue
        ids.add(gid)

        rival = re.sub(r"^#\d+\s+", "", _titulo(g.get("opponent")))
        if not rival:
            continue
        indicador = (g.get("location_indicator") or "").upper()
        if indicador == "A":
            local, visitante = rival, EQUIPO
        else:
            local, visitante = EQUIPO, rival

        torneo = _titulo(g.get("tournament"))
        if torneo:
            competicion = torneo
        elif g.get("conference") is True:
            competicion = "NCAA Football · Big 12"
        else:
            competicion = "NCAA Football"

        instalacion = _titulo(g.get("facility"))
        ubicacion = (g.get("location") or "").strip()
        sede = ", ".join(x for x in (instalacion, ubicacion) if x) or None

        texto_hora = (g.get("time") or "").strip()
        fecha_iso = (g.get("date") or "")[:10]
        if not fecha_iso:
            avisos.append(f"Texas Tech: {local} vs {visitante} sin fecha oficial")
            continue

        hora = None
        mh = re.match(r"^(\d{1,2}):(\d{2})\s*([AP])\.?M\.?\s*([A-Z]{1,3})?", texto_hora.upper())
        if mh and not g.get("tbd"):
            hh, mm, ampm, zona = int(mh.group(1)), int(mh.group(2)), mh.group(3), mh.group(4) or "CT"
            if ampm == "P" and hh != 12:
                hh += 12
            if ampm == "A" and hh == 12:
                hh = 0
            tz = ZoneInfo(ZONAS_EEUU.get(zona, "America/Chicago"))
            dt = datetime.fromisoformat(fecha_iso).replace(hour=hh, minute=mm, tzinfo=tz)
            fecha_iso, hora = fecha_hora_mty(dt)

        estado = "programado"
        noplay = (g.get("noplay_text") or "").lower()
        if "cancel" in noplay:
            estado = "cancelado"
        elif "postpone" in noplay or "suspend" in noplay:
            estado = "pospuesto"
        elif isinstance(g.get("result"), dict) and _resultado(g["result"]):
            estado = "finalizado"

        partidos.append(Partido(
            uid=f"texastech-{gid}@calendario-deportivo",
            equipo="Texas Tech", local=local, visitante=visitante,
            competicion=competicion, fecha=fecha_iso, hora=hora, duracion_min=210,
            sede=sede, estado=estado, fuente=URL,
        ))
    return partidos, avisos


def _resultado(r: dict) -> bool:
    return bool(r.get("status") or r.get("team_score") or r.get("opponent_score"))
