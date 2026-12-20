# Stack

| Capa | Elección |
|---|---|
| Lenguaje y procesamiento | Python 3.11+, pandas |
| Dependencias | Poetry + `requirements.txt` exportado |
| Modelos | Pydantic v2 |
| Calidad | Great Expectations (GX Core 1.x), modo efímero |
| Extracción | Regex; `pdfplumber` opcional |
| IA opcional | Claude (`anthropic` SDK, `claude-opus-5-5`), salida estructurada |
| Caché | JSON en `.cache/`, clave = hash + versión + modelo |
| Reportes | Jinja2 → Markdown y HTML |
| CLI | `python -m comparador` |
| Pruebas y formato | pytest, black, isort |
| CI | GitHub Actions |
| Demo | [VHS](https://github.com/charmbracelet/vhs) → GIF |

## ¿Por qué Python puro y no PySpark?

Son cuatro documentos de pocos KB. Spark añadiría Java y segundos de arranque sin beneficio. Como las etapas son funciones puras, pasarlas a Glue o Databricks es directo si el volumen crece.

## ¿Por qué Great Expectations en modo efímero?

Es el mismo patrón de puerta de calidad de [Quito Transport Platform](https://github.com/bernabecj/quito-transport-platform). El modo efímero evita el Data Context, los YAML y los stores en disco: las suites viven en código, junto a lo que validan. Pydantic valida registros; GE valida el lote (unicidad, condiciones entre columnas).

## ¿Por qué sin Airflow?

Corre bajo demanda en un segundo; un scheduler sería sobrecarga para quien lo revise. En producción el flujo es por eventos y espera aprobación humana, y eso encaja mejor con Step Functions ([PRODUCCION.md](PRODUCCION.md)).

## ¿Por qué reglas primero?

Son deterministas, gratis y auditables, y cubren el caso completo. La IA entra solo para campos que las reglas no encuentran, y pasa por las mismas validaciones.

## ¿Por qué un modo simulado?

Para demostrar el camino de IA (caché, verificación de citas, defensa contra inyección) sin clave ni red. Solo reemplaza la llamada a la red.

## ¿Cómo se prueba en otro entorno?

`pip install -r requirements.txt` y listo: sin nube ni clave. CI lo corre en un Linux limpio en cada push.
