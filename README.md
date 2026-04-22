# 🧑‍🏫 Tutores API - Asistentes Educativos con RAG

Una **API REST profesional en Django 6.0** para crear y gestionar múltiples asistentes de IA especializados (tutores) con acceso a bases de conocimiento documentales aisladas, integrada con **Qdrant** como base de datos vectorial y soporte completo para **RAG (Retrieval-Augmented Generation)**.

---

## 📋 Índice Rápido

1. [Características Principales](#-características-principales)
2. [Stack Tecnológico](#-stack-tecnológico)
3. [Requisitos Previos](#-requisitos-previos)
4. [Instalación Rápida](#-instalación-rápida)
5. [Estructura del Proyecto](#-estructura-del-proyecto)
6. [Guía de Uso](#-guía-de-uso)
7. [Referencia de API](#-referencia-de-api)
8. [Troubleshooting](#-troubleshooting)
9. [Despliegue](#-despliegue)

---

## 🎯 Características Principales

### ✅ Gestión de Asistentes
- **CRUD completo** de asistentes/tutores especializados
- Cada asistente tiene **instrucciones únicas** (prompt del sistema)
- Aislamiento total: cada asistente accede **solo a sus documentos**
- Metadatos: descripción, estado activo/inactivo, timestamps

### 📄 Gestión de Documentos  
- Subida de documentos en múltiples formatos:
  - **PDF** (extracción de texto con referencia de página)
  - **DOCX** (Microsoft Word)
  - **PPTX** (PowerPoint)
  - **TXT** (Texto plano)
  - **MD** (Markdown)
- Seguimiento de procesamiento: `pending` → `processing` → `completed` | `failed`
- Validación de archivo y manejo de errores descriptivos
- Almacenamiento en `/media/documents/` con metadatos en BD

### 🔍 Ingesta y Vectorización  
- **Extracción de texto** automática según formato
- **Chunking inteligente** (chunks de ~1000 tokens con overlap de 200)
- **Generación de embeddings** con OpenAI (`text-embedding-3-small`)
- **Almacenamiento en Qdrant** con búsqueda vectorial COSINE
- **Aislamiento por colección**: cada asistente tiene su colección propia

### 💬 Chat RAG (Retrieval-Augmented Generation)
- **Recuperación de contexto** solo de documentos del asistente
- **Flujo completo**:
  1. Usuario envía pregunta
  2. Sistema recupera fragmentos relevantes (top 5)
  3. Construye prompt con: instrucciones + historial + contexto
  4. Genera respuesta con LLM (ChatGPT-4)
  5. Extrae citas automáticas con referencias
- **Citas de fuentes**: incluye documento, página, fragmento, similitud
- **Respuestas honestas**: rechaza preguntas sin evidencia en documentos

### 📚 Persistencia de Chat
- **Historial conversacional** completo
- Múltiples conversaciones **por usuario y asistente**
- Reanudación de conversaciones
- Metadatos: tokens usados, tiempo de respuesta, recuperación

---

## 🛠️ Stack Tecnológico

| Capa | Tecnología | Versión | Propósito |
|------|-----------|---------|----------|
| **Backend** | Django | 6.0.4 | Framework web Python |
| **API** | Django REST Framework | 3.17.1 | Serialización y endpoints REST |
| **BD Relacional** | SQLite/PostgreSQL | - | Modelos, historiales, metadatos |
| **BD Vectorial** | Qdrant | 1.7+ | Búsqueda semántica, embeddings |
| **LLM** | OpenAI API | GPT-4/3.5-turbo | Generación de respuestas |
| **Embeddings** | OpenAI | text-embedding-3-small | Vectorización de texto |
| **Procesamiento** | LangChain | 1.2.15 | Orquestación RAG |
| **Extracción PDF** | PyPDF2 | - | Lectura de PDFs |
| **Extracción DOCX** | python-docx | 1.2.0 | Lectura de Word |
| **Extracción PPTX** | python-pptx | 1.0.2 | Lectura de PowerPoint |
| **CORS** | django-cors-headers | 4.9.0 | Control de CORS |
| **Containerización** | Docker | - | Qdrant containerizado |

---

## ⚙️ Requisitos Previos

### Sistema
- **Python** 3.10 o superior
- **Docker** y **Docker Compose** (para Qdrant)
- **Git** (para clonar repositorio)

### APIs y Servicios
- **OpenAI API Key** (para embeddings y LLM)
  - Obtener en: https://platform.openai.com/api-keys
  - Recomendado: modelo `gpt-4` o `gpt-3.5-turbo`

### Espacio en Disco
- Mínimo: **2 GB** (Qdrant + venv + datos de prueba)
- Recomendado: **10 GB** (para producción con muchos documentos)

---

## 🚀 Instalación Rápida

### Paso 1: Clonar o Descargar

```bash
cd /home/andrews/PracticaRAG
```

### Paso 2: Crear Entorno Virtual

```bash
python3.10 -m venv venv
source venv/bin/activate  # En Windows: venv\Scripts\activate
```

### Paso 3: Instalar Dependencias

```bash
pip install -r requirements.txt
```

### Paso 4: Configurar Variables de Entorno

```bash
cat > .env << EOF
DEBUG=True
OPENAI_API_KEY=sk-your-key-here
QDRANT_HOST=localhost
QDRANT_PORT=6333
EOF
```

### Paso 5: Iniciar Qdrant (Docker)

```bash
docker compose up -d
```

**Verificar que funciona:**
```bash
curl http://localhost:6333/health
```

### Paso 6: Migrar Base de Datos

```bash
python manage.py migrate
```

### Paso 7: Crear Superusuario (opcional)

```bash
python manage.py createsuperuser
```

### Paso 8: Iniciar Servidor

```bash
python manage.py runserver 0.0.0.0:8000
```

✅ **API disponible en:** `http://localhost:8000/api/`

---

## 📁 Estructura del Proyecto

```
/home/andrews/PracticaRAG/
│
├── 🧠 APLICACIÓN CORE
│   ├── core/                         # App secundaria (modelos base)
│   │   ├── models.py
│   │   └── ...
│   │
│   ├── tutores/                      # 🔥 App principal (RAG)
│   │   ├── models.py                # 5 modelos: Assistant, Document, DocumentChunk, Conversation, Message
│   │   ├── serializers.py           # 8 serializadores DRF
│   │   ├── views.py                 # 4 ViewSets REST
│   │   ├── urls.py                  # Rutas REST
│   │   ├── admin.py                 # Admin Django
│   │   ├── qdrant_service.py        # Gestión Qdrant + Procesamiento
│   │   ├── chat_service.py          # Servicio RAG completo
│   │   ├── migrations/              # Migraciones BD
│   │   └── tests/                   # Tests unitarios
│   │
│   ├── tutores_api/                 # Configuración Django
│   │   ├── settings.py              # Configuración (BD, apps, middleware)
│   │   ├── urls.py                  # Rutas principales
│   │   └── wsgi.py                  # WSGI para despliegue
│   │
│   ├── manage.py                    # CLI Django
│   ├── demo.py                      # Script de demostración
│   └── requirements.txt             # Dependencias pip
│
├── 🗄️ DATA & STORAGE
│   ├── db.sqlite3                   # BD SQLite (desarrollo)
│   ├── media/
│   │   └── documents/               # Documentos subidos
│   ├── qdrant_data/                 # Datos persistentes Qdrant
│   └── htmlcov/                     # Reporte de cobertura
│
├── 🐳 DEPLOYMENT
│   ├── docker-compose.yml           # Servicios (Qdrant)
│   ├── Dockerfile                   # Imagen de la app (si existe)
│   └── .env.example                 # Template de variables
│
└── 📚 DOCUMENTACIÓN
    └── Documentacion/               # (SERÁ ELIMINADA)
        ├── *.md                     # (Todo migrado a README.md)
        └── ...
```

### Modelos de Datos (tutores/models.py)

```python
# 1. Assistant - Tutor especializado
- id: UUID
- name: str (unique)
- description: str
- instructions: str (prompt del sistema)
- qdrant_collection_name: str
- is_active: bool
- created_at, updated_at: datetime

# 2. Document - Documento asociado a asistente
- id: UUID
- assistant: FK → Assistant
- file: FileField (PDF, DOCX, PPTX, TXT, MD)
- status: choice (pending/processing/completed/failed)
- num_chunks: int
- error_message: str (si falló)
- created_at, updated_at: datetime

# 3. DocumentChunk - Fragmento con embedding
- id: UUID
- document: FK → Document
- text: str
- qdrant_point_id: str (referencia a vector en Qdrant)
- page_number: int
- source_metadata: JSON
- created_at: datetime

# 4. Conversation - Sesión de chat
- id: UUID
- assistant: FK → Assistant
- user_identifier: str
- title: str
- created_at, updated_at: datetime

# 5. Message - Mensaje individual
- id: UUID
- conversation: FK → Conversation
- user_message: str
- assistant_response: str
- retrieved_context: JSON (fragmentos recuperados)
- citations: JSON (referencias de fuentes)
- response_time_ms: int
- tokens_used: int
- created_at: datetime
```

---

## 📖 Guía de Uso

### Caso 1: Crear un Asistente

```bash
curl -X POST http://localhost:8000/api/assistants/ \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Tutor de Matemáticas",
    "description": "Asistente especializado en álgebra y cálculo",
    "instructions": "Eres un profesor de matemáticas experto. Explica cada paso con claridad y proporciona ejemplos.",
    "is_active": true
  }'
```

**Respuesta:**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "name": "Tutor de Matemáticas",
  "description": "Asistente especializado en álgebra y cálculo",
  "instructions": "Eres un profesor de matemáticas experto...",
  "qdrant_collection_name": "assistant_550e8400-e29b-41d4-a716-446655440000",
  "is_active": true,
  "created_at": "2026-04-22T10:00:00Z"
}
```

### Caso 2: Subir un Documento

```bash
ASSISTANT_ID="550e8400-e29b-41d4-a716-446655440000"

curl -X POST http://localhost:8000/api/assistants/$ASSISTANT_ID/documents/ \
  -F "file=@apuntes_algebra.pdf"
```

**Estado del procesamiento:**
```bash
# Ver estado (polling)
curl http://localhost:8000/api/assistants/$ASSISTANT_ID/documents/
```

**Procesamiento automático:**
1. Archivo guardado en `/media/documents/2026/04/22/`
2. Estado: `pending` → `processing` (extracción + chunking + embeddings)
3. Estado final: `completed` ✅ o `failed` ❌

### Caso 3: Chatear con Asistente (RAG)

```bash
# 1. Crear conversación
curl -X POST http://localhost:8000/api/conversations/ \
  -H "Content-Type: application/json" \
  -d '{
    "assistant": "550e8400-e29b-41d4-a716-446655440000",
    "user_identifier": "user@example.com",
    "title": "Dudas de Álgebra"
  }'
```

**Respuesta:**
```json
{
  "id": "660f9501-f41c-52e5-b827-557766551111",
  "assistant": "550e8400-e29b-41d4-a716-446655440000",
  "user_identifier": "user@example.com",
  "title": "Dudas de Álgebra",
  "created_at": "2026-04-22T10:05:00Z"
}
```

```bash
# 2. Enviar pregunta
CONVERSATION_ID="660f9501-f41c-52e5-b827-557766551111"

curl -X POST http://localhost:8000/api/conversations/$CONVERSATION_ID/messages/ \
  -H "Content-Type: application/json" \
  -d '{
    "user_message": "¿Cómo resuelvo ecuaciones cuadráticas?"
  }'
```

**Respuesta (RAG completo):**
```json
{
  "id": "770g0612-g52d-63f6-c938-668877662222",
  "user_message": "¿Cómo resuelvo ecuaciones cuadráticas?",
  "assistant_response": "Para resolver una ecuación cuadrática ax² + bx + c = 0, puedes usar...",
  "retrieved_context": [
    {
      "text": "La fórmula general para ecuaciones cuadráticas es x = (-b ± √(b² - 4ac)) / 2a",
      "document": "apuntes_algebra.pdf",
      "page_number": 15,
      "similarity": 0.95
    },
    ...
  ],
  "citations": [
    {
      "source": "apuntes_algebra.pdf, página 15",
      "quote": "La fórmula general para ecuaciones cuadráticas...",
      "similarity": 0.95
    }
  ],
  "tokens_used": 450,
  "response_time_ms": 2340,
  "created_at": "2026-04-22T10:06:00Z"
}
```

---

## 🔗 Referencia de API

### Asistentes

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| `GET` | `/api/assistants/` | Listar todos los asistentes |
| `POST` | `/api/assistants/` | Crear nuevo asistente |
| `GET` | `/api/assistants/{id}/` | Obtener detalles de asistente |
| `PUT` | `/api/assistants/{id}/` | Actualizar asistente |
| `DELETE` | `/api/assistants/{id}/` | Eliminar asistente |

### Documentos

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| `GET` | `/api/assistants/{id}/documents/` | Listar documentos de asistente |
| `POST` | `/api/assistants/{id}/documents/` | Subir documento |
| `GET` | `/api/assistants/{id}/documents/{id}/` | Detalles de documento |
| `DELETE` | `/api/assistants/{id}/documents/{id}/` | Eliminar documento |

### Conversaciones

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| `GET` | `/api/conversations/` | Listar conversaciones |
| `POST` | `/api/conversations/` | Crear conversación |
| `GET` | `/api/conversations/{id}/` | Obtener conversación |
| `DELETE` | `/api/conversations/{id}/` | Eliminar conversación |

### Mensajes (Chat RAG)

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| `GET` | `/api/conversations/{id}/messages/` | Historial de mensajes |
| `POST` | `/api/conversations/{id}/messages/` | Enviar pregunta (RAG) |
| `GET` | `/api/conversations/{id}/messages/{id}/` | Obtener mensaje |

---

## 🐛 Troubleshooting

### ❌ Error: "Connection refused" en Qdrant

**Síntoma:** `ConnectionError: Unable to connect to Qdrant at localhost:6333`

**Solución:**
```bash
# Verificar que Qdrant está corriendo
docker ps | grep qdrant

# Si no está, iniciar
docker compose up -d

# Verificar health
curl http://localhost:6333/health
```

### ❌ Error: "OPENAI_API_KEY not set"

**Síntoma:** `openai.error.AuthenticationError: No API key provided`

**Solución:**
```bash
# Verificar variable de entorno
echo $OPENAI_API_KEY

# Si está vacía, agregar a .env
echo "OPENAI_API_KEY=sk-your-actual-key" >> .env

# Recargar (nuevo terminal)
source venv/bin/activate
```

### ❌ Error: "Documento no procesa (status: failed)"

**Síntoma:** Documento se queda en `processing` o `failed`

**Soluciones:**
1. Verificar que el archivo es válido (no corrupto)
2. Verificar tamaño: máximo recomendado ~50 MB
3. Ver error_message en respuesta GET del documento
4. Revisar logs: `python manage.py logs` o check `/tmp/`

### ❌ Error: "Chat no retorna contexto"

**Síntoma:** `retrieved_context` vacío aunque hay documentos

**Soluciones:**
1. Verificar que documento tiene status `completed`
2. Hacer otra pregunta más específica
3. Verificar que la colección Qdrant está poblada:
```bash
curl -X POST "http://localhost:6333/collections/{collection_name}/search" \
  -H "Content-Type: application/json" \
  -d '{"vector": [0.1, 0.2, ...], "limit": 5}'
```

### ❌ Error: "Similarity score muy bajo (<0.5)"

**Síntoma:** Las respuestas recuperan contexto pero con baja similitud

**Soluciones:**
1. Documentos no coinciden con preguntas (cambiar pregunta)
2. Ajustar threshold en `chat_service.py` (línea ~80)
3. Usar documentos más relevantes

---

## 🚀 Despliegue

### Local (Desarrollo)

```bash
source venv/bin/activate
python manage.py runserver 0.0.0.0:8000
```

### Docker (Recomendado para Producción)

```bash
# Build imagen
docker build -t tutores-api:latest .

# Run contenedor
docker run -d \
  --name tutores-api \
  -p 8000:8000 \
  -e OPENAI_API_KEY=sk-xxx \
  -e QDRANT_HOST=qdrant \
  --network tutores-network \
  tutores-api:latest
```

### Docker Compose (Stack Completo)

```bash
# Iniciar stack
docker compose up -d

# Ver logs
docker compose logs -f tutores

# Detener
docker compose down
```

### Variables de Entorno (Producción)

```bash
DEBUG=False
ALLOWED_HOSTS=example.com,www.example.com
SECRET_KEY=generate-new-key-with-python-m-django-core-management-utils-get_random_secret_key
DATABASE_URL=postgresql://user:pass@host:5432/tutores_prod
OPENAI_API_KEY=sk-prod-key
QDRANT_HOST=qdrant-cloud.example.com
QDRANT_PORT=6333
QDRANT_API_KEY=qdrant-cloud-key
```

### Checklist Pre-Producción

- [ ] `DEBUG=False` en `.env`
- [ ] `SECRET_KEY` nueva y segura
- [ ] Base de datos en PostgreSQL (no SQLite)
- [ ] Qdrant en producción (Qdrant Cloud o self-hosted)
- [ ] HTTPS habilitado
- [ ] CORS configurado correctamente
- [ ] Backups automáticos de BD
- [ ] Monitoreo de errores (Sentry)
- [ ] Logs centralizados
- [ ] Rate limiting activado

---

## 📞 Soporte y Contribución

### Reportar Bugs

1. Revisar [Troubleshooting](#-troubleshooting)
2. Verificar logs: `docker compose logs tutores-api`
3. Crear issue en repositorio

### Contribuir

1. Fork repositorio
2. Crear branch: `git checkout -b feature/nombre`
3. Hacer cambios + tests
4. Push: `git push origin feature/nombre`
5. Pull Request

---

## 📄 Licencia

Este proyecto está bajo licencia [MIT/Apache/etc].

---

## 🔄 Versión

**Versión Actual:** 1.0.0  
**Última Actualización:** 22 de abril de 2026  
**Estado:** Producción ✅

---

**✨ Desarrollado con ❤️ para educación y IA.**
