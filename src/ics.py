"""Genera el archivo .ics (formato iCalendar) que lee Apple Calendar."""
from __future__ import annotations

from datetime import datetime, date, timedelta, timezone

from comun import MONTERREY

NOMBRE_CALENDARIO = "DEPORTES"
ICONO = {"Cowboys": "🏈", "Texas Tech": "🏈", "Rayados": "⚽"}


def _escapar(t: str) -> str:
    return (t.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
             .replace("\r\n", "\\n").replace("\n", "\\n"))


def _plegar(linea: str) -> str:
    """Corta las líneas a 75 bytes como pide el estándar (sin partir caracteres)."""
    salida, actual, tam = [], "", 0
    for c in linea:
        b = len(c.encode("utf-8"))
        if tam + b > (75 if not salida else 74):
            salida.append(actual)
            actual, tam = "", 0
        actual += c
        tam += b
    salida.append(actual)
    return "\r\n ".join(salida)


def _utc(ts: str) -> str:
    return datetime.fromisoformat(ts).astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def titulo(p: dict) -> str:
    base = f"{ICONO.get(p['equipo'], '')} {p['local']} vs {p['visitante']}".strip()
    estado = p.get("estado")
    if estado == "cancelado":
        return f"❌ CANCELADO · {base}"
    if estado == "pospuesto":
        return f"⏸️ POSPUESTO · {base}"
    if p.get("no_listado"):
        base = f"⚠️ {base} (por verificar)"
    if not p.get("hora") and estado != "finalizado":
        base += " (hora por confirmar)"
    return base


def evento(p: dict, ahora: datetime) -> list[str]:
    l = ["BEGIN:VEVENT", f"UID:{p['uid']}", f"DTSTAMP:{ahora.strftime('%Y%m%dT%H%M%SZ')}",
         f"LAST-MODIFIED:{_utc(p['modificado'])}", f"CREATED:{_utc(p['creado'])}",
         f"SEQUENCE:{p.get('secuencia', 0)}"]
    d = date.fromisoformat(p["fecha"])
    timed = bool(p.get("hora"))
    if timed:
        h, m = map(int, p["hora"].split(":"))
        ini = datetime(d.year, d.month, d.day, h, m, tzinfo=MONTERREY)
        fin = ini + timedelta(minutes=p.get("duracion_min", 180))
        l.append(f"DTSTART;TZID=America/Monterrey:{ini.strftime('%Y%m%dT%H%M%S')}")
        l.append(f"DTEND;TZID=America/Monterrey:{fin.strftime('%Y%m%dT%H%M%S')}")
    else:
        l.append(f"DTSTART;VALUE=DATE:{d.strftime('%Y%m%d')}")
        l.append(f"DTEND;VALUE=DATE:{(d + timedelta(days=1)).strftime('%Y%m%d')}")
        l.append("TRANSP:TRANSPARENT")
    l.append(f"SUMMARY:{_escapar(titulo(p))}")
    if p.get("sede"):
        l.append(f"LOCATION:{_escapar(p['sede'])}")
    desc = [p["competicion"]]
    if not timed and p.get("estado") == "programado":
        desc.append("Horario oficial aún no publicado. Se actualizará en cuanto se anuncie.")
    if p.get("nota"):
        desc.append(p["nota"])
    if p.get("no_listado"):
        desc.append("Este partido dejó de aparecer en la fuente oficial; se está verificando.")
    desc.append(f"Fuente oficial: {p['fuente']}")
    l.append(f"DESCRIPTION:{_escapar(chr(10).join(desc))}")
    l.append(f"CATEGORIES:{_escapar(p['equipo'])}")
    l.append("STATUS:CANCELLED" if p.get("estado") == "cancelado" else "STATUS:CONFIRMED")
    if p.get("url"):
        l.append(f"URL:{p['url']}")
    if timed and p.get("estado") == "programado":
        l += ["BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{_escapar(titulo(p))}",
              "TRIGGER:-PT1H", "END:VALARM"]
    l.append("END:VEVENT")
    return l


def generar(partidos: list[dict], ahora: datetime) -> str:
    lineas = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//calendario-deportivo//DEPORTES//ES",
        "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
        f"X-WR-CALNAME:{NOMBRE_CALENDARIO}", f"NAME:{NOMBRE_CALENDARIO}",
        "X-WR-CALDESC:Partidos de Dallas Cowboys\\, Rayados y Texas Tech (hora de Monterrey)",
        "X-WR-TIMEZONE:America/Monterrey",
        "REFRESH-INTERVAL;VALUE=DURATION:PT6H", "X-PUBLISHED-TTL:PT6H",
        # Monterrey no tiene horario de verano desde 2022: UTC-6 todo el año
        "BEGIN:VTIMEZONE", "TZID:America/Monterrey",
        "BEGIN:STANDARD", "DTSTART:19700101T000000", "TZOFFSETFROM:-0600",
        "TZOFFSETTO:-0600", "TZNAME:CST", "END:STANDARD", "END:VTIMEZONE",
    ]
    for p in sorted(partidos, key=lambda x: (x["fecha"], x.get("hora") or "")):
        lineas += evento(p, ahora)
    lineas.append("END:VCALENDAR")
    return "\r\n".join(_plegar(x) for x in lineas) + "\r\n"
