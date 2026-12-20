# Stack

Qué herramientas usa el prototipo y por qué. El flujo que las conecta está en [ARQUITECTURA.md](ARQUITECTURA.md).

---

| Capa | Elección | Por qué |
|---|---|---|
| Lenguaje | Python 3.11+ | Lo más común para datos; cualquiera lo puede ejecutar |
| Dependencias | Poetry, con `requirements.txt` exportado | Igual que el resto de mis proyectos; `pip` funciona sin Poetry |
| Modelos de datos | Pydantic v2 | Esquemas estrictos; el mismo esquema valida la salida de la IA |
| Lectura de PDF | `pdfplumber` (opcional) | Conserva el número de línea por página para la trazabilidad |
| Extracción | Reglas con expresiones regulares | Deterministas, gratis, auditables; cubren los cuatro documentos del caso |
| IA opcional | Claude (`anthropic` SDK), modelo `claude-opus-5-5`, salida estructurada | Solo para campos que las reglas no encuentran; validada contra el esquema |
| Modo sin clave | Extractor simulado con respuestas grabadas | Ejercita todo el camino de IA (caché, verificación de citas) sin red ni costo |
| Caché | Archivos JSON en `.cache/`, clave = hash del documento + versión del extractor + modelo | Ningún documento se procesa dos veces; se invalida sola al cambiar el prompt |
| Reportes | Jinja2 → Markdown y HTML | Plantillas separadas del código; el HTML no carga nada externo |
| CLI | `argparse`, `python -m comparador` | Sin dependencias extra |
| Pruebas | pytest | Unitarias por regla más una de extremo a extremo que fija el resultado esperado |
| Formato | black + isort | Mismo estilo que el resto de mis repositorios |
| CI | GitHub Actions | Formato, sincronía de `requirements.txt` y pytest en cada push |
| Demo | [VHS](https://github.com/charmbracelet/vhs) (`docs/demo.tape` → `docs/demo.gif`) | El GIF se regenera desde un script, no se graba a mano |

---

## ¿Por qué reglas primero y la IA después?

Las cuatro cotizaciones del caso tienen un formato que unas pocas expresiones regulares resuelven con certeza, sin costo y con resultados reproducibles. La IA entra solo cuando una regla no encuentra un campo obligatorio, por ejemplo en un PDF con redacción libre. Así el caso base corre sin clave de API, y cuando la IA sí se usa, su salida pasa por las mismas validaciones que la de las reglas.

## ¿Por qué un proveedor de IA y no dos?

El enunciado menciona Claude u OpenAI. El extractor está detrás de una interfaz (`Extractor.extraer(documento) -> list[Campo]`), así que agregar otro proveedor es una clase nueva y no toca las reglas. Se implementa uno solo para no mantener dos integraciones en un prototipo; el modo simulado cumple el requisito de que funcione sin clave.

## ¿Por qué un modo simulado?

Sin él, quien revise el ejercicio sin clave de API solo vería el camino de reglas, y la caché, la verificación de citas y la defensa contra inyección quedarían sin demostrar. El modo `simulado` reemplaza solo la llamada a la red con respuestas grabadas en `tests/fixtures/ia/`; todo lo demás es el mismo código que corre en modo `ia`. Una de esas respuestas trae a propósito una cita falsa, para que la verificación tenga algo que rechazar.

## ¿Por qué archivos y no una base de datos?

Son cuatro documentos y una ejecución por caso. JSON, CSV y Markdown se leen sin instalar nada, se pueden versionar y se adjuntan tal cual a la decisión de compra. Una base de datos solo tendría sentido si el comparador procesara cotizaciones de forma continua.
