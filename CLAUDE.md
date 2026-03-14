# CLAUDE.md — Finkargo Slack Support Agent
> Memoria del proyecto para Claude Code. Leer antes de cualquier acción.

---

## ¿Qué hace este proyecto?

Agente de IA conectado al canal **#soporte-tech** de Slack de Finkargo.

El canal ya tiene integración con Jira (bot SYPCO_TI) que crea tickets automáticamente.
Nuestro agente se monta **encima** de esa integración para agregar inteligencia:

1. **Lee** los hilos de soporte del canal (casos ST-XXXXX)
2. **Clasifica** cada caso por tipo de problema
3. **Construye** una base de conocimiento de casos y soluciones
4. **Sugiere** respuestas basadas en casos anteriores resueltos
5. **Responde** automáticamente casos simples (fases futuras)
6. **Genera** reportes de patrones y tendencias

### Flujo actual del canal (lo que ya existe)
```
Usuario escribe en #soporte-tech
    → SYPCO_TI (Jira bot) crea ticket ST-XXXXX
    → Hilo con: Summary, Assignee, Description, Company
    → Equipo responde en el hilo
    → Status: ABIERTA → CERRADA
```

### Lo que nuestro agente agrega
```
Nuevo mensaje en #soporte-tech
    → Agente lee el hilo completo
    → Clasifica el tipo de caso
    → Busca casos similares resueltos
    → Sugiere respuesta al agente humano
    → Registra en base de conocimiento
    → (V4) Responde automáticamente si es caso simple
```

---

## Stack Técnico

### AI
- **Modelo**: `claude-sonnet-4-6` (Anthropic API)
- **SDK**: `anthropic` Python package
- **Patrón**: Multi-turn conversation con historial en Supabase

### Backend
- **Runtime**: Python 3.11
- **Framework**: FastAPI + Mangum (ASGI adapter para Lambda)
- **Slack**: Slack Bolt for Python (`slack-bolt`)

### Infraestructura (AWS)
- **Compute**: AWS Lambda (Python 3.11)
- **API Gateway**: HTTP API — recibe webhooks de eventos de Slack
- **Secrets Manager**: `api/production/slack-chatbot`
- **CloudWatch**: logging

### Base de Datos
- **AWS RDS** (PostgreSQL)
  - Historial de conversaciones por thread
  - Base de conocimiento de casos resueltos
  - Patrones y clasificaciones

---

## Clasificación de Casos

Estas son las categorías que el agente debe identificar en cada caso:

| Categoría | Descripción | Ejemplos |
|-----------|-------------|---------|
| `ONBOARDING` | Problemas al avanzar en el proceso de registro | "No nos permite avanzar el OB en plataforma" |
| `FACTURACION` | Cobros, seguros, ajustes financieros | "Eliminar cobro de seguro" |
| `ACCESO` | Login, permisos, bloqueos de cuenta | "No puedo entrar a la plataforma" |
| `DOCUMENTOS` | Carga, validación de RUTs, PDFs | "Error al subir documentos" |
| `INTEGRACION` | Problemas con Jira, APIs, conectores | "El ticket no se creó en Jira" |
| `BUG` | Error técnico confirmado en el sistema | "La pantalla queda en blanco" |
| `CONSULTA` | Pregunta de uso, sin error técnico | "¿Cómo hago para...?" |
| `OTRO` | No encaja en las anteriores | — |

> ⚠️ Actualizar esta lista a medida que aparezcan nuevos patrones.

---

## Arquitectura del Proyecto

```
backend/
├── main.py                          # Lambda entrypoint — secrets loader PRIMERO
├── src/
│   ├── adapter/rest/
│   │   └── slack_routes.py          # POST /slack/events
│   ├── core/servicios/
│   │   ├── slack_bot_service.py     # Manejo de eventos Slack + respuesta async
│   │   ├── claude_chat_service.py   # Llamadas a Anthropic API + historial
│   │   └── clasificador_service.py  # Clasificación de casos por categoría
│   ├── repositorio/
│   │   ├── conversation_repository.py   # CRUD historial en RDS PostgreSQL
│   │   └── knowledge_repository.py      # CRUD base de conocimiento
│   └── config/
│       └── secrets_loader.py        # AWS Secrets Manager loader
└── requirements.txt
```

### Arquitectura: Clean Architecture
```
adapter (Slack/API) → core (servicios) → repositorio (Supabase)
```
- Nunca saltarse capas
- El core no conoce Slack ni Supabase directamente

---

## Patrones Críticos

### ⚠️ Timeout de Slack (3 segundos — CRÍTICO)
Slack espera HTTP 200 en menos de 3s. Lambda cold start = 6–16s.
```
SIEMPRE: acknowledge 200 inmediato → procesar async → responder vía Slack API
NUNCA: procesar primero y luego responder
```

### Carga de Secrets
```python
# main.py — PRIMERO que todo, antes de cualquier import del proyecto
from src.config.secrets_loader import load_secrets
load_secrets()
```

### Historial de conversación
- Almacenar por `thread_ts` (ID único del hilo de Slack)
- Pasar últimos N mensajes como contexto al API de Claude
- Incluir clasificación del caso en el contexto
- Conexión a RDS vía `DATABASE_URL` en Secrets Manager

---

## Schema de Base de Datos

```sql
-- Historial de conversaciones
CREATE TABLE chat_conversations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  thread_ts TEXT NOT NULL,        -- ID del hilo de Slack
  channel_id TEXT NOT NULL,       -- #soporte-tech
  jira_ticket TEXT,               -- ST-XXXXX si existe
  categoria TEXT,                 -- Clasificación del caso
  messages JSONB NOT NULL DEFAULT '[]',  -- [{role, content, ts}]
  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX ON chat_conversations(thread_ts);
CREATE INDEX ON chat_conversations(categoria);

-- Base de conocimiento
CREATE TABLE knowledge_base (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  jira_ticket TEXT,
  categoria TEXT NOT NULL,
  problema TEXT NOT NULL,         -- Descripción del problema
  solucion TEXT,                  -- Solución aplicada
  empresa TEXT,                   -- Company del caso
  status TEXT DEFAULT 'ABIERTA',  -- ABIERTA | CERRADA
  created_at TIMESTAMPTZ DEFAULT now()
);
```

---

## AWS — Configuración

### Lambda
- Runtime: `python3.11`
- Timeout: **29s** (límite de API Gateway)
- Memory: 512 MB mínimo
- IAM Role necesita:
  - `secretsmanager:GetSecretValue` en `api/production/slack-chatbot`
  - `logs:CreateLogGroup`, `logs:CreateLogStream`, `logs:PutLogEvents`

### API Gateway
- Tipo: HTTP API
- Ruta: `POST /slack/events`
- Integración: Lambda proxy

### Secrets Manager
Secret: `api/production/slack-chatbot`
```json
{
  "SLACK_BOT_TOKEN": "xoxb-...",
  "SLACK_SIGNING_SECRET": "...",
  "ANTHROPIC_API_KEY": "sk-ant-...",
  "DATABASE_URL": "postgresql://user:password@rds-endpoint:5432/dbname"
}
```

### Slack App — Bot OAuth Scopes
- `chat:write` — publicar mensajes
- `app_mentions:read` — responder @menciones
- `channels:history` — leer historial del canal

---

## Principios de Código

### SOLID — No negociable
- **S**: Cada clase/función tiene una sola responsabilidad
- **O**: Abierto a extensión, cerrado a modificación
- **L**: Subclases sustituibles por su base
- **I**: Interfaces específicas, no generales
- **D**: Depender de abstracciones, no implementaciones

> Si escribes código que viola SOLID, refactoriza antes de hacer commit.

---

## Flujo de Trabajo con Git

1. Antes de cualquier cambio: crear rama `feature-[descripción-corta]`
2. Escribir pruebas para toda funcionalidad nueva
3. Compilar y pasar todas las pruebas antes de commit
4. Commit con mensaje detallado: qué cambió y por qué
5. Todo cambio va en la rama de feature, nunca directo a main

---

## Quality Gates

- Código compila sin warnings
- Cobertura de tests > 80%
- Todos los tests pasan antes de commit
- Sin errores de linting

---

## Roadmap del Producto

| Versión | Meta | Estado |
|---------|------|--------|
| V1 | Leer canal y clasificar casos por categoría | 🔨 En construcción |
| V2 | Sugerir respuestas basadas en casos anteriores resueltos | ⏳ Pendiente |
| V3 | Conexión en tiempo real + base de conocimiento activa | ⏳ Pendiente |
| V4 | Responder automáticamente casos simples, escalar complejos | ⏳ Pendiente |

---

## Comandos de Desarrollo

```bash
# Levantar servidor local
cd backend
python -m uvicorn main:app --reload --port 8003

# Instalar dependencias
pip install fastapi uvicorn mangum slack-bolt anthropic psycopg2-binary sqlalchemy

# Variables de entorno locales (.env)
SLACK_BOT_TOKEN=xoxb-...
SLACK_SIGNING_SECRET=...
ANTHROPIC_API_KEY=sk-ant-...
DATABASE_URL=postgresql://user:password@rds-endpoint:5432/dbname
```

---

> Actualizar este archivo cada vez que se agregue una feature, cambie el stack o se descubra un nuevo patrón de casos de soporte.
