# Comparador de Cotizaciones

Prototipo que lee cotizaciones de proveedores de generadores eléctricos, extrae cada dato con su origen (archivo, línea y texto original), detecta duplicados y faltantes, compara solo lo que es comparable y prepara la decisión de compra. **No decide ni envía nada solo**: deja un reporte, un log de decisiones y borradores de correo para que una persona revise y apruebe.

> **Estado: diseño.** Este README y los documentos de `docs/` fijan el alcance, las reglas, el stack y las decisiones de seguridad, errores y costos. El código, las pruebas y la demo se construyen sobre lo que está escrito ahí.

| Documento                                    | Contenido                                                            |
| -------------------------------------------- | -------------------------------------------------------------------- |
| [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md) | Flujo por etapas, modelo de datos, reglas R01–R10, salidas y pruebas |
| [docs/STACK.md](docs/STACK.md)               | Herramientas elegidas y por qué                                      |
| [docs/DECISIONES.md](docs/DECISIONES.md)     | Seguridad, manejo de errores y costos                                |

---

## El caso

Una empresa necesita comprar un generador de **al menos 1.200 kW COP**. Llegaron cuatro cotizaciones:

| Oferta | Potencia          | Precio      | Entrega | Garantía    |
| ------ | ----------------- | ----------- | ------- | ----------- |
| A      | 1.200 kW COP      | USD 185.000 | 21 días | 12 meses    |
| B      | 1.500 kVA PRP     | USD 160.000 | 14 días | No indicada |
| C      | 1.250 kW COP      | EUR 170.000 | 35 días | No indicada |
| A2     | Copia exacta de A |             |         |             |

Tipo de cambio dado: **1 EUR = 1,10 USD**.

### Las dos trampas

- **COP frente a PRP** (ISO 8528). COP es la potencia que el generador entrega sin parar a carga constante; PRP es la potencia a carga variable y suele ser mayor. No se convierten entre sí sin datos del fabricante.
- **kW frente a kVA.** kW es potencia real, kVA es aparente: `kW = kVA × factor de potencia`. Es habitual asumir 0,8, pero el enunciado prohíbe asumir equivalencias.

La consecuencia es que **B no se puede evaluar**, aunque sea la más barata. Un sistema ingenuo que convierte 1.500 kVA × 0,8 = 1.200 kW la elegiría. Este prototipo existe para no caer ahí.

---

## Resultado esperado

Esto es lo que el prototipo tiene que concluir. Si no llega a esto, algo está mal, y las pruebas de extremo a extremo lo verifican.

| Oferta | Veredicto                      | Motivo                                                                      |
| ------ | ------------------------------ | --------------------------------------------------------------------------- |
| **A**  | Cumple                         | 1.200 kW COP, única oferta completa. USD 185.000                            |
| **A2** | Excluida                       | Duplicado exacto de A; no cuenta como oferta                                |
| **B**  | No evaluable                   | 1.500 kVA PRP no prueba 1.200 kW COP; falta garantía                        |
| **C**  | Cumple en potencia, incompleta | 1.250 kW COP; USD 187.000 tras el cambio; falta garantía; entrega más lenta |

**Recomendación:** A, como la única oferta que cumple y está completa. C queda como alternativa si confirma garantía (cuesta USD 2.000 más y tarda 14 días más). B solo puede entrar si demuestra su potencia en kW COP.

**Consultas a redactar:** a B, potencia en kW COP y garantía; a C, garantía.

El enunciado no fija plazo máximo de entrega, así que los 35 días de C se anotan como **observación**, no como incumplimiento.

Cómo se llega a esto, regla por regla, está en [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md#reglas).

---

## Primeros pasos

Requiere Python 3.11 o 3.12.

**Con Poetry:**

```bash
poetry install --with dev               # crea .venv/
poetry install --with dev,pdf,ia        # más pdfplumber y el SDK de Anthropic
```

**Con un venv simple.** `requirements.txt` se exporta desde `poetry.lock` y CI falla si los dos se desalinean:

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Ejecutar

```bash
python -m comparador                                   # modo reglas, entrada data/cotizaciones, salida out/
python -m comparador --modo simulado                   # camino de IA con respuestas grabadas, sin red
python -m comparador --modo ia                         # IA real para campos faltantes (necesita clave)
python -m comparador --entrada otra/carpeta --salida /tmp/out --tipo-cambio EUR=1.10
```

| `--modo`               | Qué hace                                                                 | Necesita clave |
| ---------------------- | ------------------------------------------------------------------------ | -------------- |
| `reglas` (por defecto) | Solo expresiones regulares                                               | No             |
| `simulado`             | Reglas + extractor de IA con respuestas grabadas en `tests/fixtures/ia/` | No             |
| `ia`                   | Reglas + Claude para lo que las reglas no encuentren                     | Sí             |

Para el modo `ia`, la credencial se toma del entorno, nunca del código:

```bash
ant auth login                          # o: cp .env.example .env y definir ANTHROPIC_API_KEY
```

Código de salida 0 si el análisis terminó, aunque haya ofertas no evaluables. Código 1 si un documento no se pudo leer o un campo no pasó la validación del esquema. Las salidas que se generan están en [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md#salidas).

### Formato y pruebas

```bash
black . && isort .
pytest                                  # sin red; incluye la prueba de extremo a extremo del caso
```

---

## Estructura del repositorio

```
de-comparador-cotizaciones/
├── comparador/
│   ├── __main__.py          # CLI: python -m comparador
│   ├── modelos.py           # Campo, Origen, Oferta, Decision (Pydantic)
│   ├── ingesta.py           # lectura por línea, hash, PDF opcional
│   ├── extraccion/
│   │   ├── reglas.py        # patrones regex por campo
│   │   ├── ia.py            # extractor Claude con salida estructurada
│   │   ├── simulado.py      # extractor con respuestas grabadas
│   │   ├── cache.py         # caché por hash de contenido
│   │   └── verificacion.py  # R03: la cita existe en archivo:línea
│   ├── reglas.py            # R01–R10 y el log de decisiones
│   ├── reporte.py           # JSON, CSV, Markdown, HTML
│   ├── borradores.py        # correos .eml sin enviar
│   └── plantillas/          # Jinja2: reporte.md.j2, reporte.html.j2, consulta.eml.j2
├── data/
│   └── cotizaciones/        # cotizacion_A.txt, _A2.txt, _B.txt, _C.txt
├── tests/
│   ├── fixtures/            # respuestas de IA grabadas, cotización con inyección
│   └── ...
├── docs/
│   ├── ARQUITECTURA.md
│   ├── STACK.md
│   ├── DECISIONES.md
│   ├── demo.tape            # guion de VHS
│   └── demo.gif
├── out/                     # gitignored: salidas de cada ejecución
├── .cache/                  # gitignored: extracciones de IA
├── .env.example
├── pyproject.toml
├── requirements.txt
└── README.md
```

## Licencia

[MIT](LICENSE)
