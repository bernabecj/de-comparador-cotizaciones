# Producción en AWS

No se construye en el ejercicio. Muestra cómo el prototipo pasaría a uso diario sin reescribir sus etapas. El principio se mantiene: **el sistema prepara la decisión, una persona la toma.**

## Flujo

```
Correo (SES) / carga manual ──► S3 entrada/{solicitud}/  (no confiable, análisis de malware)
                                   │  cierre de recepción o fecha límite
                                   ▼
                    Step Functions: una ejecución por solicitud
     Ingesta → Extracción (+ Bedrock) → Calidad GE → Reglas → Reporte
                                   │
                    Espera de aprobación del comprador
                                   ▼
          S3 salidas/  ·  S3 auditoría (Object Lock) → Athena
```

## Servicios

| Necesidad | Servicio |
|---|---|
| Recepción | SES + S3, GuardDuty Malware Protection |
| Orquestación | Step Functions, EventBridge |
| Etapas | Lambda (imagen de contenedor) |
| IA | Claude en Amazon Bedrock (sin clave; los datos no salen de la cuenta) |
| Auditoría | S3 Object Lock + Athena |
| Aprobación | SNS + API Gateway |
| Infraestructura y despliegue | Terraform, GitHub Actions con OIDC |
| Monitoreo | CloudWatch, CloudTrail |

## ¿Por qué Step Functions y no Airflow?

El flujo se dispara por eventos y espera días a una persona. Step Functions espera sin costo de cómputo y no cobra en reposo; Airflow (MWAA) tiene costo fijo por hora y está pensado para lotes con horario.

## Seguridad

- Un rol por etapa; solo la extracción invoca Bedrock. **Ningún rol puede enviar correo.**
- Lambdas sin salida a internet, cifrado con KMS, enlaces prefirmados de vida corta.

## Operación

- **Métricas:** % de campos por IA, citas no verificadas, fallos de calidad, costo por documento.
- **Evaluación continua:** set de cotizaciones reales etiquetadas; si un cambio de prompt, reglas o modelo baja la precisión, no se despliega.
- **Versionado:** cada decisión registra la versión de reglas, prompt y modelo.

## Fases

1. **Prototipo:** este repositorio.
2. **Piloto:** generadores, con el área de compras; requisitos por solicitud.
3. **Escala:** catálogo de requisitos por tipo de equipo; envío de consultas solo tras aprobación.

Si el volumen llega a miles de documentos diarios: Glue o Databricks para la extracción, Textract para escaneados.
