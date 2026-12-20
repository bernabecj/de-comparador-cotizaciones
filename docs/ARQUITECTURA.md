# Arquitectura

Arquitectura medallón local: cada capa se escribe en `data/lake/`, y **silver solo se promueve a gold si pasa la puerta de calidad**.

## Flujo

```
data/cotizaciones/  (no confiable)
   │
   ▼
BRONZE ── documentos tal cual: copia del día, SHA-256, líneas numeradas
   │      extracción: reglas → IA solo si faltan campos (caché) → verificación de citas
   ▼
SILVER ── campos con origen · ofertas sin duplicados, moneda normalizada
   │
   ├── Puerta GE: ofertas            ──► si falla: data/lake/calidad/, sin gold
   ▼
GOLD ──── comparación, recomendación, reporte, borradores, log de decisiones
```

Cada etapa es una función pura sobre una capa; por eso pasa a producción sin reescribirse ([PRODUCCION.md](PRODUCCION.md)).

## Capas

Todas las capas se particionan por fecha de proceso y solicitud: `data/lake/<capa>/anio=AAAA/mes=MM/dia=DD/solicitud=<id>/`. Por ahora, correr de nuevo el mismo día reescribe la partición completa (idempotente: mismo resultado) y las de otros días no se tocan. `--fecha` elige el día.

| Capa | Tabla | Contenido |
|---|---|---|
| Bronze | `documentos/` | Copia original de cada archivo, sin modificar |
| | `documentos.parquet` | `archivo`, `oferta`, `formato`, `sha256`, `recibido_en` |
| | `lineas.parquet` | `archivo`, `pagina` (nula en `.txt`), `linea`, `texto`, `sospechosa`: la base para verificar citas |
| Silver | `campos.parquet` | Un `Campo` por fila, con origen y estado |
| | `ofertas.parquet` | Una fila por oferta: datos extraídos, `precio_usd` y `tipo_cambio` (R04), `faltantes` y `duplicada_de` (R01: la copia se marca, no se borra) |
| Gold | `comparacion.parquet` / `.csv` | Por oferta: `estado`, datos clave, `faltantes`, `observaciones`, `consultas`, `recomendada` y `motivo` |
| | `reporte.md` / `.html` | Comparación y recomendación |
| | `borradores/*.eml` | Consultas marcadas como no enviadas |
| | `decisiones.jsonl` | Log de cada regla aplicada |

Bronze nunca se interpreta ni se corrige: es la evidencia. Si una regla cambia, silver y gold se regeneran desde bronze.

## Modelo de datos

Cada fila de `campos` es un `Campo`:

```json
{
  "oferta": "B", "campo": "potencia", "valor": 1500, "unidad": "kVA", "regimen": "PRP",
  "estado": "extraido", "metodo": "regla:potencia_v1",
  "origen": { "archivo": "cotizacion_B.pdf", "pagina": 1, "linea": 6, "texto": "Potencia nominal: 1.500 kVA (Prime / PRP)" }
}
```

`estado`: `extraido` (cita verificada), `no_indicado` (valor nulo, nunca se rellena), `ambiguo` (el documento da valores distintos en varias líneas; no se elige ninguno y se guardan todas las citas en `candidatos`) o `no_verificado` (la IA citó algo que no existe; se descarta).

## Puerta de calidad

Entre silver y gold: Great Expectations en modo efímero (sin carpeta `gx/` ni analítica), con la suite `ofertas` en código. Se aplica a las ofertas vigentes, sin `duplicada_de`, y el resultado queda en `data/lake/calidad/`. Valida que los datos estén bien formados, no si una oferta conviene: que B no sea comparable es un resultado de gold, no un fallo de calidad.

| Suite | Expectativas principales |
|---|---|
| `ofertas` | Oferta, hash y combinación de datos únicos; unidad, régimen y moneda en su dominio; precio > 0; rangos de cordura (potencia 10–20.000) |

Al llegar a silver, cada `Campo` se valida con Pydantic al crearse (un `no_indicado` no puede tener valor, un `extraido` necesita cita) y R03 descarta las citas que no existen o están en líneas sospechosas.

Las pruebas corren el flujo sobre copias corruptas en una carpeta temporal (unidad desconocida, número mal leído, sin deduplicar). Cada caso debe impedir que se escriba gold.

## Reglas

Silver aplica R01–R04; gold aplica R05–R10. Cada regla deja una línea en `decisiones.jsonl`.

| Id | Capa | Regla | Ejemplo en el log |
|---|---|---|---|
| R01 | Silver | Duplicados por hash o datos iguales | `A2 excluida por duplicado de A` |
| R02 | Silver | Faltante → `no_indicado` | `B: garantía no indicada` |
| R03 | Silver | Cita de la IA debe existir en bronze | `C: garantía de IA descartada, cita no encontrada` |
| R04 | Silver | Moneda con el tipo de cambio dado | `C: EUR 170.000 × 1,10 = USD 187.000` |
| R05 | Gold | Potencia comparable solo con unidad y régimen iguales | `B no comparable: kVA PRP frente a kW COP` |
| R06 | Gold | Potencia ≥ 1.200 kW COP | `C cumple: 1.250 kW COP` |
| R07 | Gold | Con faltantes no es recomendación principal | `C incompleta: falta garantía` |
| R08 | Gold | Entrega se anota, no descalifica | `C: 35 días, la más lenta` |
| R09 | Gold | La más barata entre las que cumplen y están completas | `Recomendada A` |
| R10 | Gold | Borrador por oferta con faltantes o no comparable | `Borrador a B: potencia kW COP, garantía` |

Estados de oferta: `cumple`, `cumple_incompleta`, `no_evaluable`, `no_cumple`, `excluida`. **No evaluable no es lo mismo que no cumple.**

## Pruebas

Una por regla, una por patrón de extracción, los simulacros de calidad, una de inyección de instrucciones, una que regenera silver y gold desde bronze y compara (idempotencia), y una de extremo a extremo que fija el [resultado esperado](../README.md#resultado-esperado).
