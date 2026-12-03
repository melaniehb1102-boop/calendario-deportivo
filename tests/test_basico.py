"""Pruebas con datos de ejemplo copiados de la estructura real de las páginas oficiales.
Ejecutar:  python -m pytest tests  (o)  python tests/test_basico.py
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from fuentes import cowboys, rayados, texastech  # noqa: E402
import ics  # noqa: E402
import actualizar  # noqa: E402

TARJETA = """
<div class="nfl-o-matchup-cards nfl-o-matchup-cards--{tipo}" data-gameid="{gid}" data-gametime="{gt}">
 <div class="nfl-o-matchup-cards__header"><p class="nfl-o-matchup-cards__date-info">
  <span><strong>{sem}</strong></span> <span>· {info}</span></p></div>
 <div class="nfl-o-matchup-cards__body"><div class="nfl-o-matchup-cards__team-box">
  <p class="nfl-o-matchup-cards__team-game-location"><span>{loc}</span></p>
  <div class="nfl-o-matchup-cards__team-name"><p class="nfl-o-matchup-cards__team-full-name">{rival}</p></div></div>
  <div class="nfl-o-matchup-cards__venue"><span class="nfl-o-matchup-cards__venue--location"> {sede} </span></div>
 </div></div>"""

HTML_COWBOYS = (
    "<h2>REGULAR SEASON</h2>"
    + TARJETA.format(tipo="pre-game", gid="ac207eae", gt="12/07/2026 19:15:00 -06:00", sem="WEEK 13",
                     info="Mon 12/07 · 7:15 PM CST", loc="AT", rival="Seattle Seahawks", sede="Lumen Field")
    + '<div class="nfl-o-matchup-cards nfl-o-matchup-cards--bye"><p class="nfl-o-matchup-cards__date-info">WEEK 14</p></div>'
    + TARJETA.format(tipo="pre-game", gid="ac9e4a3a", gt="12/27/2026 19:20:00 -06:00", sem="WEEK 16",
                     info="Sun 12/27 · 7:20 PM CST", loc="VS", rival="Jacksonville Jaguars", sede="AT&amp;T Stadium")
    + TARJETA.format(tipo="pre-game", gid="ad1f2595", gt="01/01/0001 00:00:00 +00:00", sem="WEEK 18",
                     info="TBD", loc="AT", rival="Washington Commanders", sede="Northwest Stadium")
    + "<h2>PRESEASON</h2>"
    + TARJETA.format(tipo="post-game", gid="c6e875cc", gt="08/15/2026 19:00:00 -05:00", sem="WEEK 1",
                     info="Sat 08/15 · FINAL", loc="", rival="Seattle Seahawks", sede="Lumen Field")
)

# Texto real que mostró el módulo oficial de rayados.com (resumido)
TEXTO_RAYADOS = """Calendario
Por JornadaPor Fecha
Liga MX
Season 2026/2027
Monterrey
Todas
Jornada 17
21 Nov
PUM
0 - 2
MTY
Finalizado
Semifinal - Ida
3 Dic
MTY
21:00 CST
GDL
Semifinal - Vuelta
6 Dic
GDL
20:07 CST
MTY
Item 1 of 1"""


def devalue(obj):
    """Aplana un objeto al formato devalue (para simular la página de Texas Tech)."""
    datos = []

    def f(o):
        i = len(datos)
        datos.append(None)
        if isinstance(o, dict):
            datos[i] = {k: f(v) for k, v in o.items()}
        elif isinstance(o, list):
            datos[i] = [f(v) for v in o]
        else:
            datos[i] = o
        return i
    f(obj)
    return json.dumps(datos)


def html_texastech():
    juegos = [
        {"id": 22099, "date": "2026-12-04T19:00:00", "time": "7:00 PM CT", "tbd": False,
         "location": "Arlington, Texas", "location_indicator": "N", "conference": False,
         "noplay_text": "", "opponent": {"title": "#2 Utah"}, "result": None,
         "facility": {"title": "AT&T Stadium"}, "tournament": {"title": "Edward Jones Big 12 Championship"}},
        {"id": 22100, "date": "2026-12-19T00:00:00", "time": "TBA", "tbd": True,
         "location": "Lubbock, Texas", "location_indicator": "H", "conference": False,
         "noplay_text": "", "opponent": {"title": "Ejemplo"}, "result": None,
         "facility": None, "tournament": {"title": "College Football Playoff - First Round"}},
        {"id": 22010, "date": "2026-09-12T00:00:00", "time": "9:30 PM PT", "tbd": False,
         "location": "Corvallis, Ore.", "location_indicator": "A", "conference": False,
         "noplay_text": "", "opponent": {"title": "Oregon State"}, "result": {"status": "L"},
         "facility": None, "tournament": None},
    ]
    datos = devalue({"data": {"schedule": ["Reactive", 0], "games": juegos}})
    # el marcador "Reactive" de prueba no apunta bien; lo quitamos
    d = json.loads(datos)
    return f'<script type="application/json" id="__NUXT_DATA__">{json.dumps(d)}</script>'


def test_cowboys():
    ps, avisos = cowboys.obtener(HTML_COWBOYS)
    assert [p.uid.split("@")[0] for p in ps] == ["cowboys-ac207eae", "cowboys-ac9e4a3a"]
    sea = ps[0]
    assert (sea.local, sea.visitante, sea.fecha, sea.hora) == ("Seattle Seahawks", "Dallas Cowboys", "2026-12-07", "19:15")
    assert ps[1].local == "Dallas Cowboys" and ps[1].sede == "AT&T Stadium"
    assert any("Washington" in a for a in avisos)


def test_cowboys_horario_verano():
    html = "<h2>REGULAR SEASON</h2>" + TARJETA.format(
        tipo="pre-game", gid="x1", gt="09/13/2026 19:20:00 -05:00", sem="WEEK 1",
        info="Sun 09/13 · 7:20 PM CDT", loc="AT", rival="New York Giants", sede="MetLife Stadium")
    p = cowboys.obtener(html)[0][0]
    assert p.hora == "18:20"  # en septiembre Texas va una hora adelante de Monterrey


def test_rayados():
    ps, _ = rayados.interpretar(TEXTO_RAYADOS)
    assert len(ps) == 3
    j17, ida, vuelta = ps
    assert j17.estado == "finalizado" and j17.fecha == "2026-11-21" and j17.hora is None
    assert (ida.local, ida.visitante, ida.fecha, ida.hora) == ("Rayados", "Chivas", "2026-12-03", "21:00")
    assert ida.sede.startswith("Estadio BBVA")
    assert (vuelta.local, vuelta.hora, vuelta.sede) == ("Chivas", "20:07", None)
    assert ida.uid == "rayados-2026-liga-mx-semifinal-ida@calendario-deportivo"


def test_texastech():
    ps, _ = texastech.obtener(html_texastech())
    por_id = {p.uid.split("-")[1].split("@")[0]: p for p in ps}
    camp = por_id["22099"]
    assert (camp.local, camp.visitante, camp.fecha, camp.hora) == ("Texas Tech", "Utah", "2026-12-04", "19:00")
    assert camp.competicion == "Edward Jones Big 12 Championship"
    assert por_id["22100"].hora is None
    osu = por_id["22010"]
    assert (osu.local, osu.hora, osu.estado) == ("Oregon State", "22:30", "finalizado")


def test_combinar_y_ics(tmp_path=None):
    estado = {"partidos": {}, "fuentes": {}}
    ps, _ = rayados.interpretar(TEXTO_RAYADOS)
    c1 = actualizar.combinar(estado, "Rayados", ps, "2026-12-03T20:00:00+00:00", "2026-12-03")
    assert len(c1) == 3
    # Cambia la hora de la vuelta
    ps2, _ = rayados.interpretar(TEXTO_RAYADOS.replace("20:07 CST", "19:05 CST"))
    c2 = actualizar.combinar(estado, "Rayados", ps2, "2026-12-04T20:00:00+00:00", "2026-12-03")
    assert len(c2) == 1 and "20:07 → 19:05" in c2[0]
    uid = "rayados-2026-liga-mx-semifinal-vuelta@calendario-deportivo"
    assert estado["partidos"][uid]["secuencia"] == 1
    # El partido desaparece de la página: no se borra
    ps3 = [p for p in ps2 if "vuelta" not in p.uid]
    for _ in range(actualizar.FALTAS_PARA_AVISO):
        actualizar.combinar(estado, "Rayados", ps3, "2026-12-04T21:00:00+00:00", "2026-12-03")
    assert estado["partidos"][uid]["no_listado"] is True

    texto = ics.generar(list(estado["partidos"].values()), datetime(2026, 12, 4, tzinfo=timezone.utc))
    assert "X-WR-CALNAME:DEPORTES" in texto
    assert texto.count("BEGIN:VEVENT") == 3
    assert "TRIGGER:-PT1H" in texto
    assert "DTSTART;TZID=America/Monterrey:20261203T210000" in texto
    assert all(len(l.encode()) <= 75 for l in texto.split("\r\n"))


if __name__ == "__main__":
    for nombre, f in list(globals().items()):
        if nombre.startswith("test_"):
            f()
            print("OK", nombre)
