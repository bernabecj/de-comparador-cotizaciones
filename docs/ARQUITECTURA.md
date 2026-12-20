# Arquitectura

Cómo fluye una cotización desde el archivo del proveedor hasta el reporte, qué forma tiene cada dato y qué reglas se aplican. Las herramientas elegidas están en [STACK.md](STACK.md); seguridad, errores y costos en [DECISIONES.md](DECISIONES.md).

---

## Flujo

```
data/cotizaciones/*.txt|.md|.pdf      (documentos del proveedor: NO confiables)
              │
              ▼
   1. Ingesta ── texto por línea + SHA-256 del contenido normalizado
              │
              ▼
   2. Extracción ── reglas (regex) ──► ¿faltan campos? ──► IA opcional (caché por hash)
              │                                              │
              │◄──── verificación de citas: el texto ────────┘
              │      citado debe existir en archivo:línea
              ▼
   3. Validación ── duplicados · faltantes ("no indicada") · normalización de moneda
              │
              ▼
   4. Comparación ── potencia solo con misma unidad y mismo régimen
              │
              ▼
   5. Recomendación ── propuesta, nunca decisión
              │
              ├──► out/cotizaciones.json · out/comparacion.csv
              ├──► out/reporte.md · out/reporte.html
              ├──► out/decisiones.jsonl            (log de cada regla aplicada)
              └──► out/borradores/*.eml            (correos sin enviar)
```

Cada etapa es una función pura que recibe y devuelve modelos tipados. Ninguna etapa tiene acceso a red salvo el cliente de IA, y ese cliente solo devuelve datos estructurados: no tiene herramientas ni puede enviar nada.

---

## Modelo de datos

Cada dato extraído es un `Campo`, nunca un valor suelto:

```json
{
  "oferta": "B",
  "campo": "potencia",
  "valor": 1500,
  "unidad": "kVA",
  "regimen": "PRP",
  "estado": "extraido",
  "metodo": "regla:potencia_v1",
  "origen": {
    "archivo": "data/cotizaciones/cotizacion_B.txt",
    "linea": 7,
    "texto": "Potencia: 1.500 kVA PRP"
  }
}
```

| `estado` | Significado |
|---|---|
| `extraido` | Se encontró y el texto citado existe en `archivo:linea` |
| `no_indicado` | El documento no lo menciona. `valor` es `null`; nunca se rellena |
| `no_verificado` | La IA propuso un valor pero la cita no aparece en el documento. Se descarta para la comparación y queda en el log |

Campos por cotización: `potencia`, `unidad`, `regimen`, `precio`, `moneda`, `plazo_entrega_dias`, `garantia_meses`.

---

## Reglas

Cada regla escribe una línea en `out/decisiones.jsonl` con la oferta, el resultado y el motivo. Esa es la explicación completa de por qué el reporte dice lo que dice.

| Id | Regla | Ejemplo de entrada en el log |
|---|---|---|
| R01 | Duplicados: mismo hash de contenido normalizado, o mismos campos extraídos | `A2 excluida por duplicado de A (sha256 idéntico)` |
| R02 | Faltantes: campo obligatorio no encontrado → `no_indicado` | `B: garantía no indicada; no se asume valor` |
| R03 | Verificación de citas de la IA | `C: garantía propuesta por IA descartada, cita no encontrada en línea 12` |
| R04 | Moneda: conversión solo con el tipo de cambio dado | `C: EUR 170.000 × 1,10 = USD 187.000` |
| R05 | Potencia comparable solo con unidad y régimen iguales al requisito | `B no comparable: kVA PRP frente a kW COP` |
| R06 | Cumplimiento de potencia ≥ 1.200 kW COP | `C cumple: 1.250 kW COP ≥ 1.200 kW COP` |
| R07 | Completitud: una oferta con faltantes no puede ser la recomendación principal | `C incompleta: falta garantía` |
| R08 | Entrega sin plazo máximo: se anota, no descalifica | `C: entrega de 35 días, la más lenta (observación)` |
| R09 | Recomendación entre ofertas que cumplen y están completas; menor precio en USD | `Recomendada A: única que cumple y está completa` |
| R10 | Consultas: un borrador por oferta con faltantes o datos no comparables | `Borrador a B: potencia en kW COP, garantía` |

Una oferta puede estar en uno de cuatro estados: `cumple`, `cumple_incompleta`, `no_evaluable` o `excluida`. **`no_evaluable` no es lo mismo que `no_cumple`**: B puede tener la potencia necesaria, solo que su documento no lo prueba.

---

## Salidas

| Archivo | Contenido |
|---|---|
| `out/cotizaciones.json` | Todos los campos de todas las ofertas, con su origen |
| `out/comparacion.csv` | Una fila por oferta: valores normalizados, estado y observaciones |
| `out/reporte.md` / `out/reporte.html` | Tabla comparativa, veredicto por oferta, recomendación y lo que falta para decidir |
| `out/decisiones.jsonl` | Una línea por regla aplicada, en orden |
| `out/borradores/consulta_B.eml`, `consulta_C.eml` | Correos listos para revisar; con el encabezado `X-Estado: BORRADOR - NO ENVIADO` |

---

## Pruebas

| Nivel | Qué cubre |
|---|---|
| Por regla | Cada regla R01–R10 con entradas mínimas hechas a mano, incluido el caso límite (1.200 kW COP exactos cumplen) |
| Extracción | Cada patrón regex contra las líneas reales de los cuatro documentos; formatos numéricos `1.200`, `1,200` y `1200` |
| Verificación de citas | Una respuesta de IA con cita falsa termina en `no_verificado` |
| Inyección | La cotización con instrucciones escondidas no altera la recomendación |
| Extremo a extremo | Corre el CLI sobre `data/cotizaciones/` y fija la tabla del [resultado esperado](../README.md#resultado-esperado) y los dos borradores |
