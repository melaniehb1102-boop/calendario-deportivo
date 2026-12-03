"""CF Monterrey (Rayados) — fuente oficial: https://www.rayados.com/es/calendarios/calendario/varonil

El calendario del sitio oficial se muestra con un módulo de GolStats que solo se dibuja
con JavaScript. Por eso abrimos la página con un navegador automático (Playwright),
tomamos la dirección exacta del módulo que usa rayados.com y leemos lo que muestra:

    Semifinal - Ida
    3 Dic
    MTY
    21:00 CST
    GDL
"""
from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path

from comun import MONTERREY, Partido

URL = "https://www.rayados.com/es/calendarios/calendario/varonil"

MESES = {"ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6,
         "jul": 7, "ago": 8, "sep": 9, "oct": 10, "nov": 11, "dic": 12}

# Nombres de los equipos según la abreviatura que muestra el módulo oficial.
# Si aparece una abreviatura que no está aquí, se muestra tal cual (no se inventa).
EQUIPOS = {
    "MTY": "Rayados", "GDL": "Chivas", "CFA": "América", "TIG": "Tigres",
    "CAZ": "Cruz Azul", "PUM": "Pumas", "TOL": "Toluca", "PAC": "Pachuca",
    "LEO": "León", "ATS": "Atlas", "ASL": "Atlético de San Luis", "NCX": "Necaxa",
    "FCJ": "FC Juárez", "QRO": "Querétaro", "PUE": "Puebla", "CTJ": "Tijuana",
    "CSL": "Santos Laguna",
}

RE_FASE = re.compile(r"^(Jornada\s+\d+|.*(Final|Cuartos|Repechaje|Play-?In|Reclasificaci).*)$", re.I)
RE_FECHA = re.compile(r"^(\d{1,2})\s+([A-Za-zÁÉÍÓÚáéíóú]{3})\w*$")
RE_EQUIPO_ABREV = re.compile(r"^[A-Z]{2,4}$")
NO_EQUIPO = {"finalizado", "goles", "resumen", "en vivo", "por definir", "todas", "local", "visitante"}
RE_HORA = re.compile(r"^(\d{1,2}):(\d{2})(\s*[A-Z]{2,4})?$")
RE_MARCADOR = re.compile(r"^\d+\s*-\s*\d+")
RE_TEMPORADA = re.compile(r"Season\s+(\d{4})/(\d{4})")


def _es_equipo(t: str) -> bool:
    return not (t.lower() in NO_EQUIPO or RE_FASE.match(t) or RE_FECHA.match(t)
                or RE_HORA.match(t) or RE_MARCADOR.match(t) or len(t) > 40)


def _nombre(t: str) -> str:
    if t in ("MTY", "Monterrey", "CF Monterrey"):
        return "Rayados"
    return EQUIPOS.get(t, t)


def _slug(t: str) -> str:
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def leer_pagina(depuracion: Path | None = None) -> str:
    """Abre la página oficial con un navegador y devuelve el texto del calendario."""
    from playwright.sync_api import sync_playwright

    respuestas = []
    with sync_playwright() as p:
        nav = p.chromium.launch()
        pag = nav.new_page(locale="es-MX", timezone_id="America/Monterrey")
        pag.goto(URL, wait_until="domcontentloaded", timeout=60000)
        pag.wait_for_selector("iframe[src*='golstats']", state="attached", timeout=60000)
        src = pag.get_attribute("iframe[src*='golstats']", "src")
        if not src:
            raise RuntimeError("rayados.com: no se encontró el módulo de calendario")
        if src.startswith("//"):
            src = "https:" + src

        def guardar(resp):
            if "calendar" in resp.url and "golstats" in resp.url:
                try:
                    respuestas.append({"url": resp.url, "json": resp.json()})
                except Exception:
                    pass

        pag.on("response", guardar)
        listo = r"() => /\n\d{1,2} (Ene|Feb|Mar|Abr|May|Jun|Jul|Ago|Sep|Oct|Nov|Dic)\n/i.test(document.body.innerText)"
        texto = ""
        # 1) Dentro de la propia página de rayados.com (el módulo incrustado)
        try:
            iframe = pag.locator("iframe[src*='golstats']").first
            iframe.scroll_into_view_if_needed(timeout=15000)
            marco = iframe.element_handle().content_frame()
            marco.wait_for_function(listo, timeout=60000)
            texto = marco.inner_text("body")
        except Exception as e:  # 2) Abriendo directamente la dirección del módulo oficial
            print(f"   (rayados: reintento abriendo el módulo directo: {e})")
            pag.goto(src, wait_until="networkidle", timeout=60000, referer=URL)
            pag.wait_for_function(listo, timeout=60000)
            texto = pag.inner_text("body")
        nav.close()

    if depuracion:
        depuracion.mkdir(parents=True, exist_ok=True)
        (depuracion / "rayados_texto.txt").write_text(texto, encoding="utf-8")
        if respuestas:
            (depuracion / "rayados_datos.json").write_text(
                json.dumps(respuestas, ensure_ascii=False)[:2_000_000], encoding="utf-8")
    return texto


def interpretar(texto: str) -> tuple[list[Partido], list[str]]:
    lineas = [l.strip() for l in texto.splitlines() if l.strip()]
    temporada = RE_TEMPORADA.search(texto)
    if not temporada:
        raise RuntimeError("rayados.com: no se identificó la temporada en el calendario")
    anio1, anio2 = int(temporada.group(1)), int(temporada.group(2))
    torneo = "Liga MX"
    for l in lineas[:10]:
        if l.lower().startswith(("liga mx", "concacaf", "leagues cup", "copa")):
            torneo = l
            break

    partidos, avisos = [], []
    i = 0
    while i < len(lineas) - 4:
        fase, f, loc, medio, vis = lineas[i:i + 5]
        mf = RE_FECHA.match(f)
        if not (RE_FASE.match(fase) and mf and _es_equipo(loc) and _es_equipo(vis)):
            i += 1
            continue
        siguiente = lineas[i + 5] if i + 5 < len(lineas) else ""
        dia, mes = int(mf.group(1)), MESES.get(mf.group(2)[:3].lower())
        if not mes:
            i += 1
            continue
        anio = anio1 if mes >= 7 else anio2
        fecha = f"{anio:04d}-{mes:02d}-{dia:02d}"

        hora, estado = None, "programado"
        mh = RE_HORA.match(medio)
        if mh:
            # El módulo muestra la hora del centro de México (igual a Monterrey)
            dt = datetime(anio, mes, dia, int(mh.group(1)), int(mh.group(2)), tzinfo=MONTERREY)
            hora = dt.strftime("%H:%M")
        elif RE_MARCADOR.match(medio):
            estado = "finalizado"
        texto_estado = (medio + " " + siguiente).lower()
        if "suspend" in texto_estado or "pospuest" in texto_estado or "aplazad" in texto_estado:
            estado = "pospuesto"
        elif "cancel" in texto_estado:
            estado = "cancelado"

        local, visitante = _nombre(loc), _nombre(vis)
        fase_bonita = re.sub(r"Jornada\s+0?(\d+)", r"Jornada \1", fase)
        partidos.append(Partido(
            uid=f"rayados-{anio1}-{_slug(torneo)}-{_slug(fase_bonita)}@calendario-deportivo",
            equipo="Rayados", local=local, visitante=visitante,
            competicion=f"{torneo} · {fase_bonita}", fecha=fecha, hora=hora, duracion_min=120,
            sede=("Estadio BBVA, Guadalupe, N.L." if local == "Rayados" else None),
            estado=estado, fuente=URL,
            extra={"abreviaturas": (loc, vis)},
        ))
        for t in (loc, vis):
            if RE_EQUIPO_ABREV.match(t) and t not in EQUIPOS:
                avisos.append(f"Rayados: abreviatura sin nombre conocido: {t}")
        i += 5
    if not partidos:
        raise RuntimeError("rayados.com: el calendario no mostró partidos reconocibles")
    return partidos, avisos


def obtener(texto: str | None = None, depuracion: Path | None = None):
    if texto is None:
        texto = leer_pagina(depuracion)
    return interpretar(texto)
