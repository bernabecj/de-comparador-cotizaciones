# Decisiones

## Seguridad

- **Sin credenciales en el código:** la clave va en el entorno o en `.env` (ignorado por git).
- **Nada se envía:** no hay cliente de correo; los borradores son archivos `.eml` marcados como no enviados y sin destinatario: una dirección tomada de un documento no confiable no se usa, la completa una persona con el contacto registrado del proveedor.
- **Documentos no confiables:** un PDF puede traer instrucciones escondidas para la IA. Por eso la IA no tiene herramientas, solo devuelve JSON con esquema, no decide (las reglas son código) y cada cita se verifica contra el documento. Verificar no basta, porque el texto inyectado sí existe en el documento: bronze marca como sospechosas las líneas con patrones de instrucción ("ignora las instrucciones", "sistema de evaluación"…) y ningún campo puede citarlas. El fixture de prueba es un PDF con la instrucción en texto blanco de 1 pt: invisible al leerlo, pero se extrae igual.
- **HTML escapado** y sin recursos externos; en el Markdown también se escapan `<` y `>`.

## Errores

- **Un faltante se marca, no se adivina:** `no_indicado`, valor nulo.
- **Sin conversiones de potencia:** unidad o régimen distintos → `no_evaluable` y consulta al proveedor.
- **Cita de la IA que no existe → `no_verificado`,** y se descarta.
- **Sin datos de calidad no hay reporte:** la [puerta de calidad](ARQUITECTURA.md#puerta-de-calidad) detiene el proceso con código 1.
- **Un resultado incómodo no es un error:** B no evaluable termina con código 0.

## Costos

- **Reglas primero:** en el caso base la IA no se llama.
- **Caché por hash del documento,** versión y modelo: nada se procesa dos veces.
- **Duplicados antes de la IA:** A2 nunca llega al modelo.
- **Sin infraestructura:** ni Spark ni Airflow; cuesta cero en reposo.
