# Producción en AWS

No se construye en el ejercicio. Muestra cómo el prototipo pasaría a uso diario con la misma arquitectura medallón y sin reescribir sus etapas. El principio se mantiene: **el sistema prepara la decisión, una persona la toma.**

## Flujo

```
Correo (SES) / carga manual
   │
   ▼
S3 bronze/anio=/mes=/dia=/solicitud=<id>/   documentos originales (análisis de malware, Object Lock)
   │  cierre de recepción o fecha límite (EventBridge)
   ▼
Step Functions: una ejecución por solicitud
   │  Lambda extracción (+ Bedrock) → verificación de citas
   ▼
S3 silver/anio=/mes=/dia=/solicitud=<id>/   campos, ofertas (Parquet)
   │  Lambda normalización → Puerta GE ofertas   ──► falla: alerta SNS, sin gold
   ▼
S3 gold/anio=/mes=/dia=/solicitud=<id>/     comparación, reporte, borradores, decisiones
   │
   ▼
Espera de aprobación del comprador → Athena sobre las tres capas (Glue Data Catalog)
```

## Capas en AWS

| Capa | Ubicación | Retención y acceso |
|---|---|---|
| Bronze | `s3://…/bronze/` | Inmutable (Object Lock); solo la Lambda de ingesta escribe; nadie la modifica |
| Silver | `s3://…/silver/` | Regenerable desde bronze; tablas en Glue Data Catalog |
| Gold | `s3://…/gold/` | Lo que lee el comprador; `decisiones` también con Object Lock |

Con el historial en Athena, gold sirve además para analizar proveedores: plazos, faltantes recurrentes, precios por kW.

## Servicios

| Necesidad | Servicio |
|---|---|
| Recepción | SES + S3, GuardDuty Malware Protection |
| Orquestación | Step Functions, EventBridge |
| Etapas | Lambda (imagen de contenedor) |
| IA | Claude en Amazon Bedrock (sin clave; los datos no salen de la cuenta) |
| Catálogo y consulta | Glue Data Catalog + Athena |
| Aprobación | SNS + API Gateway |
| Infraestructura y despliegue | Terraform |
| Monitoreo | CloudWatch, CloudTrail |

## ¿Por qué Step Functions y no Airflow?

El flujo se dispara por eventos y espera días a una persona. Step Functions espera sin costo de cómputo y no cobra en reposo; Airflow (MWAA) tiene costo fijo por hora y está pensado para lotes con horario.

## Seguridad

- Un rol por capa: la extracción lee bronze y escribe silver; solo ella invoca Bedrock. **Ningún rol puede enviar correo.**
- Lambdas sin salida a internet, cifrado con KMS, enlaces prefirmados de vida corta.

## Operación

- **Métricas:** % de campos por IA, citas no verificadas, fallos de la puerta de calidad, costo por documento.
- **Evaluación continua:** set de cotizaciones reales etiquetadas; si un cambio de prompt, reglas o modelo baja la precisión, no se despliega.
- **Reprocesamiento:** un cambio de reglas regenera silver y gold desde bronze; cada decisión registra la versión de reglas, prompt y modelo.

## Fases

1. **Prototipo:** este repositorio, medallón local.
2. **Piloto:** generadores, con el área de compras; requisitos por solicitud.
3. **Escala:** catálogo de requisitos por tipo de equipo; envío de consultas solo tras aprobación.

Si el volumen llega a miles de documentos diarios: Glue o Databricks para bronze → silver, tablas Iceberg, Textract para escaneados.
