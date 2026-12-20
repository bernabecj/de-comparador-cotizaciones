# Comparador de Cotizaciones

Prototipo que lee cotizaciones de generadores eléctricos, extrae cada dato con su origen (archivo, línea, texto), detecta duplicados y faltantes, compara solo lo comparable y prepara la decisión de compra. **No decide ni envía nada**: deja un reporte, un log de decisiones y borradores de correo para que una persona apruebe.

> **Estado: diseño.** El código se construye por bloques; avance en [docs/PLAN.md](docs/PLAN.md).

| Documento | Contenido |
|---|---|
| [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md) | Flujo, modelo de datos, puerta de calidad, reglas, salidas, pruebas |
| [docs/STACK.md](docs/STACK.md) | Herramientas y por qué |
| [docs/DECISIONES.md](docs/DECISIONES.md) | Seguridad, errores y costos |
| [docs/PRODUCCION.md](docs/PRODUCCION.md) | Cómo se llevaría a AWS |
| [docs/PLAN.md](docs/PLAN.md) | Bloques de trabajo y sus verificaciones |

---

## El caso

Se necesita un generador de **al menos 1.200 kW COP**. Tipo de cambio: **1 EUR = 1,10 USD**.

| Oferta | Potencia | Precio | Entrega | Garantía |
|---|---|---|---|---|
| A | 1.200 kW COP | USD 185.000 | 21 días | 12 meses |
| B | 1.500 kVA PRP | USD 160.000 | 14 días | No indicada |
| C | 1.250 kW COP | EUR 170.000 | 35 días | No indicada |
| A2 | Copia exacta de A | | | |

**La trampa:** COP y PRP (ISO 8528) no se convierten sin datos del fabricante, y pasar de kVA a kW exige un factor de potencia que el enunciado prohíbe asumir. Un sistema ingenuo haría 1.500 kVA × 0,8 = 1.200 kW y elegiría B, la más barata.

## Resultado esperado

| Oferta | Veredicto | Motivo |
|---|---|---|
| **A** | Cumple | Única oferta completa. USD 185.000 |
| **A2** | Excluida | Duplicado de A |
| **B** | No evaluable | kVA PRP no prueba 1.200 kW COP; falta garantía |
| **C** | Cumple, incompleta | USD 187.000 tras el cambio; falta garantía; entrega más lenta (observación) |

**Recomendación:** A. **Consultas:** a B, potencia en kW COP y garantía; a C, garantía.

## Supuestos

- **Arquitectura medallón:** bronze (documentos tal cual), silver (datos extraídos y validados), gold (comparación y reporte). [Detalle](docs/ARQUITECTURA.md#capas)
- **Python puro, no PySpark:** el volumen es de pocos KB. [Por qué](docs/STACK.md#por-qué-python-puro-y-no-pyspark)
- **Puerta de calidad con Great Expectations** entre silver y gold: si falla, no hay reporte. [Detalle](docs/ARQUITECTURA.md#puerta-de-calidad)
- **Sin orquestador en el prototipo;** en producción, Step Functions. [AWS](docs/PRODUCCION.md)
- **Entrada mixta:** A y A2 en `.txt`, B y C en PDF con texto seleccionable. Los PDF escaneados quedan fuera de alcance.
- 1.200 kW exactos cumplen. La entrega se anota, no descalifica: no hay plazo máximo.

---

## Cómo ejecutarlo

Requiere Python 3.11 o 3.12. No necesita nube ni clave de API.

**1. Instalar**

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

**2. Correr el caso**

```bash
python -m comparador
```

Lee `data/cotizaciones/`, escribe las capas en `data/lake/` e imprime el veredicto de cada oferta.

**3. Ver el resultado** en `data/lake/gold/anio=AAAA/mes=MM/dia=DD/solicitud=caso-generador/`:

| Archivo | Qué es |
|---|---|
| `reporte.md` / `reporte.html` | Comparación y recomendación |
| `decisiones.jsonl` | Por qué se decidió cada cosa |
| `borradores/` | Consultas a B y C, sin enviar |

**4. Opcional**

| Comando | Qué demuestra |
|---|---|
| `python -m comparador --modo simulado` | El camino de IA con respuestas grabadas: rechaza una cita inventada |
| `python -m comparador --modo ia` | Claude real para campos faltantes (requiere `ANTHROPIC_API_KEY` en el entorno o en `.env`) |
| `pytest` | Todas las pruebas: resultado esperado y simulacros de la puerta de calidad |

Las capas se particionan por fecha de proceso: correr de nuevo el mismo día reescribe esa partición, y `--fecha AAAA-MM-DD` reprocesa otro día.

Si la puerta de calidad falla, gold no se escribe, el detalle queda en `data/lake/calidad/` y el proceso termina con código 1.

## Estructura

```
comparador/
├── bronze.py          copia por día, hash, líneas numeradas
├── extraccion/        reglas, IA, simulado, caché, verificación de citas
├── silver.py          campos y ofertas: R01–R04
├── gold.py            comparación y recomendación: R05–R10
├── calidad/           suite de Great Expectations (silver → gold)
├── reporte.py         CSV, Markdown, HTML
└── borradores.py      correos .eml sin enviar
data/cotizaciones/     A y A2 en .txt, B y C en PDF
data/lake/             gitignored: bronze, silver, gold, calidad
tests/                 fixtures de IA y cotización con inyección
docs/                  documentación y demo
```

## Licencia

[MIT](LICENSE)
