# 🏗️ Construir Tutores API Desde Cero

**Guía paso a paso para reconstruir completamente el proyecto de Asistentes Educativos con RAG, desde la estructura inicial hasta producción.**

---

## 📑 Índice

1. [Fase 1: Preparación del Entorno](#fase-1-preparación-del-entorno)
2. [Fase 2: Estructura Django](#fase-2-estructura-django)
3. [Fase 3: Modelos de Datos](#fase-3-modelos-de-datos)
4. [Fase 4: Servicios RAG](#fase-4-servicios-rag)
5. [Fase 5: API REST](#fase-5-api-rest)
6. [Fase 6: Integración Qdrant](#fase-6-integración-qdrant)
7. [Fase 7: Testing](#fase-7-testing)
8. [Fase 8: Despliegue](#fase-8-despliegue)

---

## Fase 1: Preparación del Entorno

### 1.1 Crear Directorio del Proyecto

```bash
mkdir -p /home/andrews/PracticaRAG
cd /home/andrews/PracticaRAG
git init
```

### 1.2 Python Virtual Environment

```bash
python3.10 -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
```

### 1.3 Dependencias Core

**requirements.txt:**
```
# Django 6.0
Django==6.0.4
djangorestframework==3.17.1
django-cors-headers==4.9.0
django-filter==25.2

# BD
psycopg2-binary==2.9.11

# Qdrant (Vectorial)
qdrant-client==1.7.0

# LLM & RAG
langchain==1.2.15
langchain-openai==1.1.14
openai==2.32.0

# Procesamiento de Documentos
PyPDF2==4.0.0
python-docx==1.2.0
python-pptx==1.0.2

# Utilities
python-dotenv==1.2.2
requests==2.33.1

# Testing
pytest==9.0.3
pytest-django==4.12.0
pytest-cov==7.1.0

# Production
gunicorn==21.2.0
whitenoise==6.5.0
```

**Instalar:**
```bash
pip install -r requirements.txt
```

### 1.4 Variables de Entorno

**.env:**
```bash
# Django
DEBUG=True
SECRET_KEY=django-insecure-your-secret-key-here
ALLOWED_HOSTS=localhost,127.0.0.1

# OpenAI
OPENAI_API_KEY=sk-your-api-key-here

# Qdrant
QDRANT_HOST=localhost
QDRANT_PORT=6333

# BD
DATABASE_URL=sqlite:///db.sqlite3
# Para producción: postgresql://user:pass@localhost:5432/tutores_prod
```

### 1.5 Docker Compose para Qdrant

**docker-compose.yml:**
```yaml
version: '3.8'

services:
  qdrant:
    image: qdrant/qdrant:latest
    ports:
      - "6333:6333"
    volumes:
      - ./qdrant_data:/qdrant/storage
    environment:
      - QDRANT_API_KEY=your-api-key-optional
    networks:
      - tutores-network
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:6333/health"]
      interval: 30s
      timeout: 10s
      retries: 3

networks:
  tutores-network:
    driver: bridge
```

**Iniciar:**
```bash
docker compose up -d
curl http://localhost:6333/health  # Verificar
```

---

## Fase 2: Estructura Django

### 2.1 Crear Proyecto Django

```bash
django-admin startproject tutores_api .
django-admin startapp tutores
django-admin startapp core
```

**Estructura:**
```
/home/andrews/PracticaRAG/
├── tutores_api/
│   ├── __init__.py
│   ├── settings.py        # ← Modificar
│   ├── urls.py            # ← Modificar
│   ├── asgi.py
│   └── wsgi.py
├── tutores/               # ← App principal
│   ├── migrations/
│   ├── __init__.py
│   ├── admin.py
│   ├── apps.py
│   ├── models.py          # ← Crear modelos
│   ├── serializers.py     # ← Crear serializadores
│   ├── views.py           # ← Crear ViewSets
│   ├── urls.py            # ← Crear rutas
│   ├── qdrant_service.py  # ← Servicio Qdrant
│   ├── chat_service.py    # ← Servicio RAG
│   └── tests.py
├── core/
│   ├── models.py
│   └── ...
├── manage.py
├── requirements.txt
├── .env
├── docker-compose.yml
└── db.sqlite3
```

### 2.2 Configurar Settings

**tutores_api/settings.py:**
```python
from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()
BASE_DIR = Path(__file__).resolve().parent.parent

# Security
SECRET_KEY = os.getenv('SECRET_KEY', 'django-insecure-dev-key')
DEBUG = os.getenv('DEBUG', 'True') == 'True'
ALLOWED_HOSTS = os.getenv('ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')

# Apps
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    
    # Third party
    'rest_framework',
    'django_filters',
    'corsheaders',
    
    # Local
    'tutores.apps.TutoresConfig',
    'core.apps.CoreConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'tutores_api.urls'

TEMPLATES = [{
    'BACKEND': 'django.template.backends.django.DjangoTemplates',
    'DIRS': [],
    'APP_DIRS': True,
    'OPTIONS': {
        'context_processors': [
            'django.template.context_processors.debug',
            'django.template.context_processors.request',
            'django.contrib.auth.context_processors.auth',
            'django.contrib.messages.context_processors.messages',
        ],
    },
}]

WSGI_APPLICATION = 'tutores_api.wsgi.application'

# Database
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# REST Framework
REST_FRAMEWORK = {
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    'DEFAULT_FILTER_BACKENDS': ['django_filters.rest_framework.DjangoFilterBackend'],
}

# CORS
CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:8000",
]

# Media files
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Static files
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

# Auth
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# Qdrant
QDRANT_HOST = os.getenv('QDRANT_HOST', 'localhost')
QDRANT_PORT = int(os.getenv('QDRANT_PORT', '6333'))
```

### 2.3 Configurar URLs Principales

**tutores_api/urls.py:**
```python
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('tutores.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
```

---

## Fase 3: Modelos de Datos

**tutores/models.py:**
```python
import uuid
from django.db import models
from django.core.validators import FileExtensionValidator
from django.utils.translation import gettext_lazy as _


class DocumentStatus(models.TextChoices):
    PENDING = "pending", _("Pendiente")
    PROCESSING = "processing", _("Procesando")
    COMPLETED = "completed", _("Completado")
    FAILED = "failed", _("Error")


class Assistant(models.Model):
    """Asistente/tutor especializado."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255, unique=True)
    description = models.TextField(blank=True)
    instructions = models.TextField(
        help_text="Prompt del sistema: cómo debe comportarse el asistente"
    )
    qdrant_collection_name = models.CharField(max_length=255, unique=True, editable=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["name"]),
            models.Index(fields=["is_active"]),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.qdrant_collection_name:
            self.qdrant_collection_name = f"assistant_{str(self.id).replace('-', '_')}"
        super().save(*args, **kwargs)


class Document(models.Model):
    """Documento asociado a un asistente."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assistant = models.ForeignKey(Assistant, on_delete=models.CASCADE, related_name='documents')
    file = models.FileField(
        upload_to='documents/%Y/%m/%d/',
        validators=[FileExtensionValidator(allowed_extensions=['pdf', 'docx', 'pptx', 'txt', 'md'])]
    )
    status = models.CharField(
        max_length=20,
        choices=DocumentStatus.choices,
        default=DocumentStatus.PENDING
    )
    num_chunks = models.IntegerField(default=0)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["assistant", "status"]),
        ]

    def __str__(self):
        return f"{self.assistant.name} - {self.file.name}"


class DocumentChunk(models.Model):
    """Fragmento de documento con embedding."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name='chunks')
    text = models.TextField()
    qdrant_point_id = models.CharField(max_length=255, unique=True)
    page_number = models.IntegerField(null=True, blank=True)
    source_metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["document", "page_number"]
        indexes = [
            models.Index(fields=["document", "qdrant_point_id"]),
        ]


class Conversation(models.Model):
    """Sesión de chat por usuario y asistente."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assistant = models.ForeignKey(Assistant, on_delete=models.CASCADE, related_name='conversations')
    user_identifier = models.CharField(max_length=255)  # email, user_id, etc.
    title = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["assistant", "user_identifier"]),
        ]

    def __str__(self):
        return f"{self.assistant.name} - {self.user_identifier}"


class Message(models.Model):
    """Mensaje individual en una conversación."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    user_message = models.TextField()
    assistant_response = models.TextField(blank=True)
    retrieved_context = models.JSONField(default=list, blank=True)  # Fragmentos recuperados
    citations = models.JSONField(default=list, blank=True)  # Referencias
    response_time_ms = models.IntegerField(null=True, blank=True)
    tokens_used = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["conversation", "created_at"]),
        ]
```

### 3.1 Crear Migraciones

```bash
python manage.py makemigrations tutores
python manage.py migrate
```

### 3.2 Registrar en Admin

**tutores/admin.py:**
```python
from django.contrib import admin
from .models import Assistant, Document, DocumentChunk, Conversation, Message

@admin.register(Assistant)
class AssistantAdmin(admin.ModelAdmin):
    list_display = ('name', 'is_active', 'created_at')
    search_fields = ('name', 'description')
    list_filter = ('is_active', 'created_at')

@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ('file', 'assistant', 'status', 'num_chunks', 'created_at')
    list_filter = ('status', 'assistant', 'created_at')
    search_fields = ('file', 'assistant__name')

@admin.register(DocumentChunk)
class DocumentChunkAdmin(admin.ModelAdmin):
    list_display = ('document', 'page_number', 'created_at')
    list_filter = ('document__assistant', 'created_at')

@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ('assistant', 'user_identifier', 'created_at')
    list_filter = ('assistant', 'created_at')

@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('conversation', 'response_time_ms', 'tokens_used', 'created_at')
    list_filter = ('conversation__assistant', 'created_at')
    readonly_fields = ('created_at',)
```

---

## Fase 4: Servicios RAG

### 4.1 Servicio Qdrant

**tutores/qdrant_service.py:**
```python
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from openai import OpenAI
import uuid

client = OpenAI()

class QdrantManager:
    def __init__(self, host='localhost', port=6333):
        self.client = QdrantClient(host=host, port=port)

    def create_collection(self, collection_name):
        """Crear colección para asistente."""
        try:
            self.client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(
                    size=1536,  # text-embedding-3-small
                    distance=Distance.COSINE
                )
            )
            return True
        except Exception as e:
            print(f"Error creando colección: {e}")
            return False

    def delete_collection(self, collection_name):
        """Eliminar colección."""
        try:
            self.client.delete_collection(collection_name=collection_name)
            return True
        except Exception:
            return False

    def embed_text(self, text):
        """Generar embedding con OpenAI."""
        response = client.embeddings.create(
            input=text,
            model="text-embedding-3-small"
        )
        return response.data[0].embedding

    def add_chunks(self, collection_name, chunks):
        """Agregar fragmentos a colección."""
        points = []
        for i, chunk in enumerate(chunks):
            point_id = str(uuid.uuid4())
            embedding = self.embed_text(chunk['text'])
            
            point = PointStruct(
                id=point_id,
                vector=embedding,
                payload={
                    'text': chunk['text'],
                    'document_id': str(chunk['document_id']),
                    'page_number': chunk.get('page_number'),
                    'source': chunk.get('source'),
                }
            )
            points.append(point)
        
        self.client.upsert(collection_name=collection_name, points=points)
        return [p.id for p in points]

    def search(self, collection_name, query, limit=5):
        """Buscar fragmentos similares."""
        query_vector = self.embed_text(query)
        
        results = self.client.search(
            collection_name=collection_name,
            query_vector=query_vector,
            limit=limit
        )
        
        return [
            {
                'text': hit.payload['text'],
                'document_id': hit.payload['document_id'],
                'page_number': hit.payload.get('page_number'),
                'similarity': hit.score,
            }
            for hit in results
        ]
```

### 4.2 Servicio RAG (Chat)

**tutores/chat_service.py:**
```python
from openai import OpenAI

client = OpenAI()

class RAGChatService:
    def __init__(self, qdrant_manager):
        self.qdrant = qdrant_manager

    def generate_response(self, assistant, question, conversation_history, collection_name):
        """
        Generar respuesta RAG:
        1. Recuperar contexto
        2. Construir prompt
        3. Generar con LLM
        4. Extraer citas
        """
        
        # 1. Recuperar contexto
        retrieved = self.qdrant.search(collection_name, question, limit=5)
        context = "\n".join([f"- {item['text']}" for item in retrieved])
        
        # 2. Construir prompt
        system_prompt = f"{assistant.instructions}\n\nContexto de fuentes:\n{context}"
        
        messages = []
        # Agregar historial
        for msg in conversation_history[-5:]:  # Últimos 5 mensajes
            messages.append({"role": "user", "content": msg['user']})
            if msg.get('assistant'):
                messages.append({"role": "assistant", "content": msg['assistant']})
        
        # Agregar pregunta actual
        messages.append({"role": "user", "content": question})
        
        # 3. Generar respuesta
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            system=system_prompt,
            messages=messages,
            temperature=0.7,
            max_tokens=1000
        )
        
        answer = response.choices[0].message.content
        tokens = response.usage.total_tokens
        
        # 4. Extraer citas
        citations = self._extract_citations(retrieved)
        
        return {
            'response': answer,
            'context': retrieved,
            'citations': citations,
            'tokens': tokens,
        }

    def _extract_citations(self, retrieved_context):
        """Extraer citas de contexto recuperado."""
        citations = []
        for item in retrieved_context:
            if item['similarity'] > 0.7:  # Solo high confidence
                citations.append({
                    'source': f"Documento: {item['document_id']}, Página: {item.get('page_number', 'N/A')}",
                    'quote': item['text'][:200] + "...",
                    'similarity': item['similarity'],
                })
        return citations
```

---

## Fase 5: API REST

### 5.1 Serializadores

**tutores/serializers.py:**
```python
from rest_framework import serializers
from .models import Assistant, Document, Conversation, Message, DocumentChunk

class AssistantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Assistant
        fields = ['id', 'name', 'description', 'instructions', 'is_active', 'created_at']

class DocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Document
        fields = ['id', 'file', 'status', 'num_chunks', 'error_message', 'created_at']

class DocumentChunkSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentChunk
        fields = ['id', 'text', 'page_number', 'source_metadata']

class MessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Message
        fields = ['id', 'user_message', 'assistant_response', 'retrieved_context', 
                  'citations', 'response_time_ms', 'tokens_used', 'created_at']

class ConversationSerializer(serializers.ModelSerializer):
    messages = MessageSerializer(many=True, read_only=True)
    
    class Meta:
        model = Conversation
        fields = ['id', 'assistant', 'user_identifier', 'title', 'messages', 'created_at']
```

### 5.2 ViewSets

**tutores/views.py:**
```python
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from .models import Assistant, Document, Conversation, Message
from .serializers import (AssistantSerializer, DocumentSerializer, 
                         ConversationSerializer, MessageSerializer)

class AssistantViewSet(viewsets.ModelViewSet):
    queryset = Assistant.objects.all()
    serializer_class = AssistantSerializer

class DocumentViewSet(viewsets.ModelViewSet):
    serializer_class = DocumentSerializer
    
    def get_queryset(self):
        assistant_id = self.kwargs.get('assistant_id')
        return Document.objects.filter(assistant_id=assistant_id)

class ConversationViewSet(viewsets.ModelViewSet):
    queryset = Conversation.objects.all()
    serializer_class = ConversationSerializer

class MessageViewSet(viewsets.ModelViewSet):
    serializer_class = MessageSerializer
    
    def get_queryset(self):
        conversation_id = self.kwargs.get('conversation_id')
        return Message.objects.filter(conversation_id=conversation_id)
    
    @action(detail=False, methods=['post'])
    def send_message(self, request):
        """Enviar pregunta y obtener respuesta RAG."""
        # Implementar lógica RAG aquí
        pass
```

### 5.3 URLs

**tutores/urls.py:**
```python
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import AssistantViewSet, DocumentViewSet, ConversationViewSet, MessageViewSet

router = DefaultRouter()
router.register(r'assistants', AssistantViewSet)

urlpatterns = [
    path('', include(router.urls)),
    # Anidadas
    path('assistants/<uuid:assistant_id>/documents/', 
         DocumentViewSet.as_view({'get': 'list', 'post': 'create'})),
    path('conversations/', 
         ConversationViewSet.as_view({'get': 'list', 'post': 'create'})),
]
```

---

## Fase 6: Integración Qdrant

### 6.1 Procesamiento de Documentos

**tutores/document_processor.py:**
```python
from PyPDF2 import PdfReader
from docx import Document as DocxDocument
from pptx import Presentation
import re

class DocumentProcessor:
    CHUNK_SIZE = 1000
    OVERLAP = 200

    def extract_text(self, file_path, file_type):
        """Extraer texto según tipo."""
        if file_type == 'pdf':
            return self._extract_pdf(file_path)
        elif file_type == 'docx':
            return self._extract_docx(file_path)
        elif file_type == 'pptx':
            return self._extract_pptx(file_path)
        elif file_type in ['txt', 'md']:
            with open(file_path, 'r') as f:
                return [{'text': f.read(), 'page': 1}]

    def _extract_pdf(self, file_path):
        """Extraer de PDF con referencias de página."""
        pages = []
        with open(file_path, 'rb') as f:
            reader = PdfReader(f)
            for page_num, page in enumerate(reader.pages, 1):
                text = page.extract_text()
                pages.append({'text': text, 'page': page_num})
        return pages

    def _extract_docx(self, file_path):
        """Extraer de DOCX."""
        doc = DocxDocument(file_path)
        text = '\n'.join([para.text for para in doc.paragraphs])
        return [{'text': text, 'page': 1}]

    def _extract_pptx(self, file_path):
        """Extraer de PPTX."""
        prs = Presentation(file_path)
        slides = []
        for slide_num, slide in enumerate(prs.slides, 1):
            text = '\n'.join([shape.text for shape in slide.shapes if hasattr(shape, 'text')])
            slides.append({'text': text, 'page': slide_num})
        return slides

    def chunk_text(self, text_pages):
        """Dividir en chunks con overlap."""
        chunks = []
        for page_data in text_pages:
            text = page_data['text']
            page_num = page_data['page']
            
            # Dividir por palabras
            words = text.split()
            
            for i in range(0, len(words), self.CHUNK_SIZE - self.OVERLAP):
                chunk_words = words[i:i + self.CHUNK_SIZE]
                chunk_text = ' '.join(chunk_words)
                
                if len(chunk_text) > 100:  # Ignorar chunks muy pequeños
                    chunks.append({
                        'text': chunk_text,
                        'page': page_num,
                        'source': f"Página {page_num}"
                    })
        
        return chunks
```

---

## Fase 7: Testing

### 7.1 Tests Unitarios

**tutores/tests.py:**
```python
from django.test import TestCase
from rest_framework.test import APIClient
from .models import Assistant, Document, Conversation
import uuid

class AssistantTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.assistant = Assistant.objects.create(
            name="Tutor Test",
            instructions="Test instructions"
        )

    def test_create_assistant(self):
        response = self.client.post('/api/assistants/', {
            'name': 'Nuevo Tutor',
            'instructions': 'Instrucciones'
        })
        self.assertEqual(response.status_code, 201)

    def test_list_assistants(self):
        response = self.client.get('/api/assistants/')
        self.assertEqual(response.status_code, 200)

    def test_document_isolation(self):
        """Verificar aislamiento entre asistentes."""
        assistant2 = Assistant.objects.create(
            name="Tutor 2",
            instructions="Test 2"
        )
        doc1 = Document.objects.create(
            assistant=self.assistant,
            file='test.pdf'
        )
        doc2 = Document.objects.create(
            assistant=assistant2,
            file='test2.pdf'
        )
        
        # doc1 no debe ser accesible desde assistant2
        docs = Document.objects.filter(assistant=assistant2)
        self.assertNotIn(doc1, docs)
```

### 7.2 Ejecutar Tests

```bash
pytest tutores/tests.py -v
pytest tutores/tests.py --cov=tutores
```

---

## Fase 8: Despliegue

### 8.1 Checklist Pre-Producción

- [ ] Todos los tests pasan
- [ ] No hay warnings de linting
- [ ] `DEBUG=False`
- [ ] `SECRET_KEY` nueva
- [ ] BD en PostgreSQL
- [ ] Qdrant en producción
- [ ] HTTPS configurado
- [ ] Backups automáticos

### 8.2 Despliegue en Heroku

```bash
# 1. Crear app
heroku create mi-tutores-api

# 2. Configurar variables
heroku config:set OPENAI_API_KEY=sk-xxx
heroku config:set DEBUG=False

# 3. Proveer BD
heroku addons:create heroku-postgresql:standard-0

# 4. Deploy
git push heroku main

# 5. Migraciones
heroku run python manage.py migrate
```

### 8.3 Docker Compose (Completo)

**docker-compose.yml (Producción):**
```yaml
version: '3.8'

services:
  web:
    build: .
    command: gunicorn tutores_api.wsgi --bind 0.0.0.0:8000
    ports:
      - "8000:8000"
    environment:
      - DEBUG=False
      - OPENAI_API_KEY=${OPENAI_API_KEY}
    depends_on:
      - db
      - qdrant
    networks:
      - app-network

  db:
    image: postgres:15
    environment:
      - POSTGRES_DB=tutores_prod
      - POSTGRES_USER=tutores
      - POSTGRES_PASSWORD=secure-password
    volumes:
      - postgres_data:/var/lib/postgresql/data
    networks:
      - app-network

  qdrant:
    image: qdrant/qdrant:latest
    ports:
      - "6333:6333"
    volumes:
      - qdrant_data:/qdrant/storage
    networks:
      - app-network

volumes:
  postgres_data:
  qdrant_data:

networks:
  app-network:
    driver: bridge
```

**Iniciar:**
```bash
docker compose -f docker-compose.prod.yml up -d
```

---

## 🎓 Próximos Pasos

1. **Autenticación:** Implementar JWT o OAuth2
2. **Caché:** Redis para sesiones y caché RAG
3. **Monitoreo:** Sentry para errores, Datadog para métricas
4. **CDN:** CloudFlare para archivos media
5. **CI/CD:** GitHub Actions para tests automáticos

---

**¡Proyecto completamente reconstruido desde cero! 🚀**
