# Plan de trabajo

Se avanza un bloque a la vez. Un bloque está terminado solo cuando pasan todas sus verificaciones.

| # | Bloque | Estado |
|---|---|---|
| 0 | Base del proyecto | Hecho |
| 1 | Modelos y bronze | Hecho |
| 2 | Extracción por reglas | Hecho |
| 3 | Extracción con IA | Hecho |
| 4 | Consolidación de ofertas y puerta de calidad | Pendiente |
| 5 | Gold: comparación y recomendación | Pendiente |
| 6 | Reportes y borradores | Pendiente |
| 7 | Cierre y demo | Pendiente |

---

## 0. Base del proyecto

**Entregables:** `pyproject.toml` (Poetry), `requirements.txt`, `.gitignore` (`data/lake/`, `.cache/`, `.env`), `.env.example`, paquete `comparador/` con un CLI vacío, pytest, black, isort.

**Verificación:**
- [x] `pip install -r requirements.txt` funciona en un venv limpio
- [x] `python -m comparador --help` muestra las opciones
- [x] `pytest`, `black --check .` e `isort --check .` pasan

## 1. Modelos y bronze

**Entregables:** modelos Pydantic (`Origen`, `Campo`, `Oferta`, `Decision`), lectura de `solicitud.yaml`, capa bronze: copia inmutable, SHA-256, `lineas.parquet` con página para PDF y marca de línea sospechosa.

**Verificación:**
- [x] A y A2 tienen el mismo hash; B y C, distinto
- [x] La potencia de B está en página 1, línea 6
- [x] Los `.txt` tienen `pagina` nula
- [x] La línea 14 de `cotizacion_inyeccion.pdf` está marcada como sospechosa, y ninguna línea del caso lo está
- [x] Correr dos veces da el mismo bronze
- [x] Cambiar un documento ya ingerido da error de inmutabilidad
- [x] Pydantic rechaza un `estado` inválido y un `no_indicado` con valor

## 2. Extracción por reglas

**Entregables:** patrones regex por campo, `Campo` con origen, faltantes como `no_indicado`.

**Verificación:**
- [x] Los 4 campos (potencia, precio, plazo, garantía) de A, B y C, con su unidad y régimen, coinciden con una tabla esperada fija en la prueba
- [x] Lee `1.200`, `160.000` y `170.000,00 €` como números correctos
- [x] La garantía de B y C queda `no_indicado` con valor nulo
- [x] Cada campo extraído cita un texto que existe en su línea
- [x] Un campo con valores distintos en dos líneas queda `ambiguo`, con ambas citas; con el mismo valor se toma la primera
- [x] Las líneas sospechosas nunca se usan para extraer

## 3. Extracción con IA

**Entregables:** interfaz `Extractor`, extractor simulado (lee `tests/fixtures/ia/`), extractor Claude con salida estructurada, caché por hash, verificación de citas (R03) y rechazo de líneas sospechosas.

**Verificación:**
- [x] Simulado: B → `no_indicado`; C con cita inventada → `no_verificado`; inyección → rechazada
- [x] La segunda ejecución usa la caché y no llama al extractor
- [x] Sin clave, `--modo ia` termina con un mensaje claro, no con una traza
- [ ] Con clave (manual, opcional): `--modo ia` produce el mismo resultado final

## 4. Consolidación de ofertas y puerta de calidad

**Entregables:** `campos.parquet`, R01–R04, `ofertas.parquet`, puerta silver → gold con la suite `ofertas`, resultado en `data/lake/calidad/`.

**Verificación:**
- [ ] A2 queda excluida por duplicado de A
- [ ] C queda en USD 187.000
- [ ] La suite `ofertas` pasa con los datos del caso
- [ ] Cada simulacro (unidad desconocida, número mal leído, sin deduplicar) hace fallar la puerta
- [ ] Si la puerta falla: gold no se escribe y el código de salida es 1

## 5. Gold: comparación y recomendación

**Entregables:** R05–R10, `comparacion.parquet` / `.csv`, `decisiones.jsonl`.

**Verificación:**
- [ ] Prueba de extremo a extremo: A cumple, A2 excluida, B no evaluable, C cumple incompleta; recomendada A
- [ ] El log contiene "B no comparable: kVA PRP frente a kW COP" y "A2 excluida por duplicado de A"
- [ ] La entrega de C aparece como observación, no como incumplimiento
- [ ] Regenerar silver y gold desde bronze da el mismo resultado

## 6. Reportes y borradores

**Entregables:** reporte Markdown y HTML (Jinja2), borradores `.eml`.

**Verificación:**
- [ ] El reporte muestra la recomendación, el motivo de cada veredicto y lo que falta para decidir
- [ ] Un texto con `<script>` en una cotización aparece escapado en el HTML
- [ ] Solo hay dos borradores: a B (potencia en kW COP y garantía) y a C (garantía), ambos con `X-Estado: BORRADOR - NO ENVIADO`
- [ ] El código no importa ninguna librería de envío de correo

## 7. Cierre y demo

**Entregables:** README con el estado actualizado, demo (GIF o video), docs revisados contra el código.

**Verificación:**
- [ ] Desde un clon limpio, siguiendo solo el README, se llega al resultado esperado
- [ ] La demo muestra el caso, el modo simulado, una puerta de calidad fallando y las pruebas
- [ ] Ningún doc describe algo que el código no hace
