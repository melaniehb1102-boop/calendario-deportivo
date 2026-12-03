"""Dallas Cowboys — fuente oficial: https://www.dallascowboys.com/schedule/

Cada tarjeta de partido trae:
  data-gameid   -> identificador oficial y estable del partido
  data-gametime -> fecha y hora con zona horaria, p. ej. "12/07/2026 19:15:00 -06:00"
                   ("01/01/0001 ..." significa que la NFL aún no publica fecha)
"""
from __future__ import annotations

import re
from datetime import datetime

import requests
from bs4 import BeautifulSoup

from comun import HEADERS, Partido, fecha_hora_mty

URL = "https://www.dallascowboys.com/schedule/"
EQUIPO = "Dallas Cowboys"

SECCIONES = {
    "REGULAR SEASON": "NFL · Temporada regular",
    "POSTSEASON": "NFL · Playoffs",
    "PLAYOFFS": "NFL · Playoffs",
}


def _texto(nodo, selector):
    el = nodo.select_one(selector)
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip() if el else ""


def obtener(html: str | None = None) -> tuple[list[Partido], list[str]]:
    """Devuelve (partidos, avisos)."""
    if html is None:
        r = requests.get(URL, headers=HEADERS, timeout=30)
        r.raise_for_status()
        html = r.text
    soup = BeautifulSoup(html, "html.parser")
    tarjetas = soup.select(".nfl-o-matchup-cards")
    if not tarjetas:
        raise RuntimeError("No se encontraron tarjetas de partidos en dallascowboys.com")

    partidos, avisos = [], []
    for t in tarjetas:
        gid = t.get("data-gameid")
        if not gid:
            continue  # semana de descanso (BYE)
        encabezado = t.find_previous(["h1", "h2", "h3", "h4"])
        seccion = encabezado.get_text(" ", strip=True).upper() if encabezado else ""
        competicion = next((v for k, v in SECCIONES.items() if k in seccion), None)
        if competicion is None:
            continue  # pretemporada u otras secciones: no se incluyen

        info = _texto(t, ".nfl-o-matchup-cards__date-info")
        semana = re.search(r"WEEK\s+(\d+)", info)
        if semana and "Playoffs" not in competicion:
            competicion += f" · Semana {semana.group(1)}"
        elif info:
            ronda = info.split("·")[0].strip().title()
            if ronda and "Playoffs" in competicion:
                competicion += f" · {ronda}"

        rival = _texto(t, ".nfl-o-matchup-cards__team-full-name")
        lugar = _texto(t, ".nfl-o-matchup-cards__team-game-location").upper()
        sede = _texto(t, ".nfl-o-matchup-cards__venue--location") or None
        if not lugar:
            # Los partidos ya jugados no muestran "VS/AT"; se usa la sede (AT&T Stadium = casa)
            lugar = "VS" if sede and "AT&T Stadium" in sede else "AT"
        if lugar == "AT":
            local, visitante = rival, EQUIPO
        else:
            local, visitante = EQUIPO, rival

        crudo = t.get("data-gametime", "")
        estado = "finalizado" if "post-game" in " ".join(t.get("class", [])) else "programado"
        if re.search(r"POSTPONED|SUSPENDED", info, re.I):
            estado = "pospuesto"
        elif re.search(r"CANCEL", info, re.I):
            estado = "cancelado"

        if not crudo or crudo.startswith("01/01/0001"):
            avisos.append(f"Cowboys: {local} vs {visitante} sin fecha oficial todavía (TBD)")
            continue
        dt = datetime.strptime(crudo, "%m/%d/%Y %H:%M:%S %z")
        fecha, hora = fecha_hora_mty(dt)
        # La NFL a veces publica la fecha pero deja la hora pendiente ("TBD" en la tarjeta)
        if re.search(r"\bTBD\b|\bTBA\b", info) and estado == "programado":
            hora = None

        partidos.append(Partido(
            uid=f"cowboys-{gid}@calendario-deportivo",
            equipo="Cowboys", local=local, visitante=visitante,
            competicion=competicion, fecha=fecha, hora=hora, duracion_min=210,
            sede=sede, estado=estado, fuente=URL,
        ))
    if not partidos:
        raise RuntimeError("dallascowboys.com no devolvió partidos de temporada regular ni playoffs")
    return partidos, avisos
