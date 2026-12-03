"""Programa principal: consulta las fuentes oficiales, compara con la revisión anterior,
registra los cambios y genera docs/deportes.ics.

Uso:  python src/actualizar.py
"""
from __future__ import annotations

import json
import sys
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from comun import MONTERREY, hoy_mty  # noqa: E402
from fuentes import cowboys, rayados, texastech  # noqa: E402
import ics  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
ESTADO = RAIZ / "data" / "partidos.json"
HISTORIAL = RAIZ / "data" / "historial.md"
SALIDA = RAIZ / "docs" / "deportes.ics"
DEPURACION = RAIZ / "data" / "depuracion"

CAMPOS = ["local", "visitante", "competicion", "fecha", "hora", "sede", "estado"]
FALTAS_PARA_AVISO = 4        # revisiones seguidas sin aparecer antes de marcarlo "por verificar"
FALLOS_PARA_ALERTA = 3       # revisiones seguidas con la fuente caída antes de avisar por correo
DIAS_PASADOS_EN_CALENDARIO = 60

FUENTES = {
    "Cowboys": lambda: cowboys.obtener(),
    "Texas Tech": lambda: texastech.obtener(),
    "Rayados": lambda: rayados.obtener(depuracion=DEPURACION),
}


def cargar() -> dict:
    if ESTADO.exists():
        return json.loads(ESTADO.read_text(encoding="utf-8"))
    return {"partidos": {}, "fuentes": {}}


def registrar(lineas: list[str], ahora_mty: datetime):
    if not lineas:
        return
    HISTORIAL.parent.mkdir(parents=True, exist_ok=True)
    if not HISTORIAL.exists():
        HISTORIAL.write_text("# Historial de cambios del calendario DEPORTES\n\n"
                             "Horas en zona America/Monterrey.\n", encoding="utf-8")
    with HISTORIAL.open("a", encoding="utf-8") as f:
        f.write(f"\n## {ahora_mty.strftime('%Y-%m-%d %H:%M')}\n")
        for l in lineas:
            f.write(f"- {l}\n")


def describir(p: dict) -> str:
    hora = p.get("hora") or "hora por confirmar"
    return f"{p['equipo']}: {p['local']} vs {p['visitante']} — {p['fecha']} {hora} ({p['competicion']})"


def combinar(estado: dict, equipo: str, nuevos, ahora_iso: str, hoy: str) -> list[str]:
    cambios = []
    guardados = estado["partidos"]
    vistos = set()
    for p in nuevos:
        n = p.dict()
        if n["fecha"] < hoy and n["estado"] == "programado":
            n["estado"] = "finalizado"  # partido de días pasados
        uid = n["uid"]
        vistos.add(uid)
        viejo = guardados.get(uid)
        if viejo is None:
            n.update(creado=ahora_iso, modificado=ahora_iso, secuencia=0, faltas=0)
            guardados[uid] = n
            cambios.append(f"NUEVO · {describir(n)}")
            continue
        # Un partido terminado ya no muestra su hora en la fuente: conservamos la que tenía
        if n["hora"] is None and n["estado"] == "finalizado" and viejo.get("hora"):
            n["hora"] = viejo["hora"]
        dif = [f"{c}: {viejo.get(c) or '—'} → {n.get(c) or '—'}"
               for c in CAMPOS if viejo.get(c) != n.get(c)]
        era_no_listado = viejo.get("no_listado")
        viejo.update({k: n[k] for k in n})
        viejo["faltas"] = 0
        viejo.pop("no_listado", None)
        if dif or era_no_listado:
            viejo["secuencia"] = viejo.get("secuencia", 0) + 1
            viejo["modificado"] = ahora_iso
            detalle = "; ".join(dif) if dif else "volvió a aparecer en la fuente"
            if dif == ["estado: programado → finalizado"]:
                continue  # terminar un partido no es un cambio que valga la pena anotar
            cambios.append(f"MODIFICADO · {describir(viejo)} · {detalle}")

    # Partidos que estaban y ya no aparecen: no se borran, se verifican
    for uid, p in guardados.items():
        if p["equipo"] != equipo or uid in vistos or p["fecha"] < hoy:
            continue
        if p.get("estado") in ("cancelado", "finalizado"):
            continue
        p["faltas"] = p.get("faltas", 0) + 1
        if p["faltas"] == 1:
            cambios.append(f"NO APARECE EN LA FUENTE (se sigue verificando) · {describir(p)}")
        if p["faltas"] >= FALTAS_PARA_AVISO and not p.get("no_listado"):
            p["no_listado"] = True
            p["secuencia"] = p.get("secuencia", 0) + 1
            p["modificado"] = ahora_iso
            cambios.append(f"POR VERIFICAR (lleva {p['faltas']} revisiones sin aparecer) · {describir(p)}")
    return cambios


def main() -> int:
    ahora = datetime.now(timezone.utc).replace(microsecond=0)
    ahora_mty = ahora.astimezone(MONTERREY)
    ahora_iso = ahora.isoformat()
    hoy = hoy_mty().isoformat()
    estado = cargar()
    cambios, alerta = [], []

    for equipo, funcion in FUENTES.items():
        info = estado["fuentes"].setdefault(equipo, {"fallos_seguidos": 0})
        try:
            partidos, avisos = funcion()
            print(f"✔ {equipo}: {len(partidos)} partidos leídos")
            for a in avisos:
                print(f"   aviso: {a}")
            cambios += combinar(estado, equipo, partidos, ahora_iso, hoy)
            if info.get("fallos_seguidos"):
                cambios.append(f"La fuente de {equipo} volvió a responder")
            info.update(fallos_seguidos=0, ultima_lectura_ok=ahora_iso, avisos=avisos)
        except Exception as e:  # la fuente no respondió o cambió de formato
            info["fallos_seguidos"] = info.get("fallos_seguidos", 0) + 1
            info["ultimo_error"] = f"{type(e).__name__}: {e}"
            print(f"✘ {equipo}: {e}")
            traceback.print_exc()
            if info["fallos_seguidos"] == 1:
                cambios.append(f"No se pudo leer la fuente de {equipo} ({e}). "
                               "Se conservan los partidos anteriores sin cambios.")
            if info["fallos_seguidos"] >= FALLOS_PARA_ALERTA:
                alerta.append(equipo)

    limite = (hoy_mty() - timedelta(days=DIAS_PASADOS_EN_CALENDARIO)).isoformat()
    visibles = [p for p in estado["partidos"].values() if p["fecha"] >= limite]

    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(ics.generar(visibles, ahora), encoding="utf-8", newline="")
    estado["ultima_revision"] = ahora_iso
    ESTADO.parent.mkdir(parents=True, exist_ok=True)
    ESTADO.write_text(json.dumps(estado, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    registrar(cambios, ahora_mty)

    print(f"\nCalendario generado con {len(visibles)} eventos. Cambios registrados: {len(cambios)}")
    for c in cambios:
        print("  ·", c)
    if alerta:
        print(f"\n⚠ Fuentes sin responder en {FALLOS_PARA_ALERTA}+ revisiones seguidas: {', '.join(alerta)}")
        return 1  # hace que GitHub te avise por correo
    return 0


if __name__ == "__main__":
    sys.exit(main())
