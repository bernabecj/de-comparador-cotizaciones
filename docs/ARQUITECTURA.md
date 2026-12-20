# Arquitectura

## Flujo

```
data/cotizaciones/  (no confiable)
   │
   1. Ingesta ─────────── texto por línea + SHA-256
   2. Extracción ──────── reglas → IA solo si faltan campos (con caché) → verificación de citas
   3. Calidad (GE) ────── suite campos_extraidos
   4. Normalización ───── duplicados, faltantes, moneda
   5. Calidad (GE) ────── suite ofertas          ──► si falla: out/calidad.json, sin reporte
   6. Comparación ─────── potencia solo con misma unidad y régimen
   7. Recomendación ───── propuesta, nunca decisión
   │
   └──► JSON · CSV · reporte MD/HTML · decisiones.jsonl · borradores .eml
```

Cada etapa es una función pura; por eso pasa a producción sin reescribirse ([PRODUCCION.md](PRODUCCION.md)).

## Modelo de datos

Cada dato es un `Campo` con su origen:

```json
{
  "oferta": "B", "campo": "potencia", "valor": 1500, "unidad": "kVA", "regimen": "PRP",
  "estado": "extraido", "metodo": "regla:potencia_v1",
  "origen": { "archivo": "data/cotizaciones/cotizacion_B.txt", "linea": 7, "texto": "Potencia: 1.500 kVA PRP" }
}
```

`estado`: `extraido` (cita verificada), `no_indicado` (valor nulo, nunca se rellena) o `no_verificado` (la IA citó algo que no existe; se descarta).

## Puerta de calidad

Great Expectations en modo efímero, con suites en código. **Si falla, no hay reporte.** Valida que los datos estén bien formados, no si una oferta conviene: que B no sea comparable es un resultado de negocio, no un fallo de calidad.

| Suite | Expectativas principales |
|---|---|
| `campos_extraidos` | Todo campo `extraido` tiene origen y cita verificada; todo `no_indicado` tiene valor nulo; (`oferta`, `campo`) único |
| `ofertas` | Oferta, hash y combinación de datos únicos; unidad, régimen y moneda en su dominio; precio > 0; rangos de cordura (potencia 10–20.000) |

### Simulacros

`scripts/romper_muestras.py` corre el comparador sobre una copia corrupta (unidad desconocida, número mal leído, cita falsa, garantía inventada, sin deduplicar). Cada uno debe hacer fallar la puerta, y tiene su prueba.

## Reglas

Cada regla deja una línea en `out/decisiones.jsonl`.

| Id | Regla | Ejemplo en el log |
|---|---|---|
| R01 | Duplicados por hash o datos iguales | `A2 excluida por duplicado de A` |
| R02 | Faltante → `no_indicado` | `B: garantía no indicada` |
| R03 | Cita de la IA debe existir | `C: garantía de IA descartada, cita no encontrada` |
| R04 | Moneda con el tipo de cambio dado | `C: EUR 170.000 × 1,10 = USD 187.000` |
| R05 | Potencia comparable solo con unidad y régimen iguales | `B no comparable: kVA PRP frente a kW COP` |
| R06 | Potencia ≥ 1.200 kW COP | `C cumple: 1.250 kW COP` |
| R07 | Con faltantes no es recomendación principal | `C incompleta: falta garantía` |
| R08 | Entrega se anota, no descalifica | `C: 35 días, la más lenta` |
| R09 | Recomienda la más barata entre las que cumplen y están completas | `Recomendada A` |
| R10 | Borrador por oferta con faltantes o no comparable | `Borrador a B: potencia kW COP, garantía` |

Estados de oferta: `cumple`, `cumple_incompleta`, `no_evaluable`, `excluida`. **No evaluable no es lo mismo que no cumple.**

## Salidas

| Archivo | Contenido |
|---|---|
| `out/cotizaciones.json` | Campos con su origen |
| `out/comparacion.csv` | Una fila por oferta |
| `out/calidad.json` | Resultado de las suites |
| `out/reporte.md` / `.html` | Comparación y recomendación |
| `out/decisiones.jsonl` | Log de reglas |
| `out/borradores/*.eml` | Correos marcados como no enviados |

## Pruebas

Una por regla, una por patrón de extracción, los simulacros de calidad, una de inyección de instrucciones y una de extremo a extremo que fija el [resultado esperado](../README.md#resultado-esperado).
