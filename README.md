# Comparador de Cotizaciones

Prototipo que lee cotizaciones de generadores eléctricos, extrae cada dato con su origen (archivo, línea, texto), detecta duplicados y faltantes, compara solo lo comparable y prepara la decisión de compra. **No decide ni envía nada**: deja un reporte, un log de decisiones y borradores de correo para que una persona apruebe.

> **Estado: diseño.** El código, las pruebas y la demo se construyen sobre estos documentos.

| Documento | Contenido |
|---|---|
| [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md) | Flujo, modelo de datos, puerta de calidad, reglas, salidas, pruebas |
| [docs/STACK.md](docs/STACK.md) | Herramientas y por qué |
| [docs/DECISIONES.md](docs/DECISIONES.md) | Seguridad, errores y costos |
| [docs/PRODUCCION.md](docs/PRODUCCION.md) | Cómo se llevaría a AWS |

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

- **Python puro, no PySpark:** el volumen es de pocos KB. [Por qué](docs/STACK.md#por-qué-python-puro-y-no-pyspark)
- **Puerta de calidad con Great Expectations:** si falla, no hay reporte. [Detalle](docs/ARQUITECTURA.md#puerta-de-calidad)
- **Sin orquestador en el prototipo;** en producción, Step Functions. [AWS](docs/PRODUCCION.md)
- 1.200 kW exactos cumplen. La entrega se anota, no descalifica: no hay plazo máximo.

---

## Primeros pasos

Requiere Python 3.11 o 3.12.

```bash
poetry install --with dev               # o: pip install -r requirements.txt
python -m comparador                    # modo reglas: data/cotizaciones → out/
python -m comparador --modo simulado    # camino de IA con respuestas grabadas, sin red
python -m comparador --modo ia          # Claude para campos faltantes; requiere ant auth login o ANTHROPIC_API_KEY
pytest                                  # sin red; incluye el caso de extremo a extremo
python scripts/romper_muestras.py --todos   # simulacros de la puerta de calidad
```

Código de salida 1 si un documento no se lee o la puerta de calidad falla; el detalle queda en `out/calidad.json`.

## Estructura

```
comparador/
├── ingesta.py         lectura por línea, hash, PDF opcional
├── extraccion/        reglas, IA, simulado, caché, verificación de citas
├── calidad/           suites de Great Expectations
├── reglas.py          R01–R10 y log de decisiones
├── reporte.py         JSON, CSV, Markdown, HTML
└── borradores.py      correos .eml sin enviar
data/cotizaciones/     A, A2, B, C
scripts/               romper_muestras.py
tests/                 fixtures de IA y cotización con inyección
docs/                  documentación y demo
```

## Licencia

[MIT](LICENSE)
