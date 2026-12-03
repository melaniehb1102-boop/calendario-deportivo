# Calendario DEPORTES

Calendario automático para Apple Calendar con los partidos de:

- **Dallas Cowboys** (NFL: temporada regular y playoffs) · fuente: dallascowboys.com/schedule
- **CF Monterrey / Rayados** (primer equipo varonil) · fuente: rayados.com (calendario oficial)
- **Texas Tech Red Raiders** (fútbol americano: temporada, Big 12 Championship, bowls y playoff) · fuente: texastech.com

Todos los horarios están en **hora de Monterrey** y cada partido con hora confirmada trae una **alerta una hora antes**.

## Dirección para suscribirse

```
https://melaniehb1102-boop.github.io/calendario-deportivo/deportes.ics
```

En el iPhone: **Ajustes → Apps → Calendario → Cuentas de calendario → Añadir cuenta → Otra → Añadir calendario suscrito**, pega la dirección, toca **Siguiente**, deja **desactivada** la opción "Eliminar alertas" y toca **Guardar**.

## Cómo funciona

1. Dos veces al día (8:00 a. m. y 8:00 p. m., hora de Monterrey) GitHub Actions ejecuta `src/actualizar.py`.
2. El programa lee las páginas oficiales, convierte los horarios a hora de Monterrey y los compara con la revisión anterior (`data/partidos.json`).
3. Genera `docs/deportes.ics`, que GitHub Pages publica siempre en la misma dirección.
4. Cada cambio queda anotado en `data/historial.md`.

Reglas:

- Cada partido tiene un identificador fijo, así que un cambio de fecha u hora **actualiza** el evento y no lo duplica.
- Si un partido tiene fecha pero no hora oficial, aparece como evento de **todo el día** con "(hora por confirmar)" y sin alerta.
- Si un partido deja de aparecer en la página, **no se borra**: queda anotado y, tras varias revisiones, se marca "⚠️ por verificar".
- Los partidos cancelados o pospuestos se marcan con ❌ o ⏸️.
- Si una página oficial no responde, se conservan los partidos anteriores. Si sigue sin responder varias revisiones, GitHub te manda un correo.

## Mantenimiento

| Quiero… | Qué hacer |
|---|---|
| Forzar una actualización | Pestaña **Actions → Actualizar calendario DEPORTES → Run workflow** |
| Ver qué cambió | Abrir `data/historial.md` |
| Saber si algo falló | Pestaña **Actions**: un círculo rojo indica un error (también llega un correo) |
| Cambiar la alerta | En `src/ics.py`, cambiar `TRIGGER:-PT1H` (por ejemplo `-PT30M` = 30 min) |

No hay contraseñas ni claves guardadas en este repositorio.
