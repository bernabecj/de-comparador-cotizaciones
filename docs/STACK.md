# Stack

| Capa | Elección |
|---|---|
| Lenguaje y procesamiento | Python 3.11+, pandas |
| Dependencias | Poetry + `requirements.txt` exportado |
| Almacenamiento | Medallón local en `data/lake/`, Parquet (`pyarrow`) |
| Modelos | Pydantic v2 |
| Calidad | Great Expectations (GX Core 1.x), modo efímero |
| Lectura | `.txt` directo; PDF con `pdfplumber` (texto seleccionable) |
| Extracción | Regex |
| IA opcional | Claude (`anthropic` SDK, `claude-opus-5-5`), salida estructurada |
| Caché | JSON en `.cache/`, clave = hash + versión + modelo |
| Reportes | Jinja2 → Markdown y HTML |
| CLI | `python -m comparador` |
| Pruebas y formato | pytest, black, isort |
| Demo | [VHS](https://github.com/charmbracelet/vhs) → GIF |

## ¿Por qué Python puro y no PySpark?

Son cuatro documentos de pocos KB. Spark añadiría Java y segundos de arranque sin beneficio. Como las etapas son funciones puras, pasarlas a Glue o Databricks es directo si el volumen crece.

## ¿Por qué medallón en un prototipo tan chico?

No es por volumen sino por trazabilidad: bronze guarda la evidencia sin tocar, silver y gold se regeneran desde ella cuando cambia una regla, y gold solo se escribe si silver pasa la puerta de calidad. Es la misma estructura que tendría en S3 ([PRODUCCION.md](PRODUCCION.md)).

## ¿Por qué Great Expectations en modo efímero?

Es el mismo patrón de puerta de calidad de [Quito Transport Platform](https://github.com/bernabecj/quito-transport-platform). El modo efímero evita el Data Context, los YAML y los stores en disco: las suites viven en código, junto a lo que validan. Pydantic valida cada registro en silver; GE valida el lote completo antes de gold (unicidad, dominios, rangos).

## ¿Por qué sin Airflow?

Corre bajo demanda en un segundo; un scheduler sería sobrecarga para quien lo revise. En producción el flujo es por eventos y espera aprobación humana, y eso encaja mejor con Step Functions ([PRODUCCION.md](PRODUCCION.md)).

## ¿Por qué reglas primero?

Son deterministas, gratis y auditables, y cubren el caso completo. La IA entra solo para campos que las reglas no encuentran, y pasa por las mismas validaciones.

## ¿Por qué un modo simulado?

Para demostrar el camino de IA (caché, verificación de citas, defensa contra inyección) sin clave ni red. Solo reemplaza la llamada a la red.

## ¿Cómo se prueba en otro entorno?

`pip install -r requirements.txt` y listo: sin nube ni clave. `pytest` confirma el resultado esperado.
