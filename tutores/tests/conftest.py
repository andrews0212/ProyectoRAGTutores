"""
Configuración compartida para pytest.
Define fixtures reutilizables en toda la suite de tests.
"""

import os
import uuid
from io import BytesIO

import pytest
from django.contrib.auth.models import User
from django.test import override_settings
from faker import Faker
from rest_framework.test import APIClient

from tutores.models import Assistant, Conversation, Document, DocumentChunk, Message, DocumentStatus
from tutores.qdrant_service import QdrantManager

fake = Faker()


# ============================================================================
# PYTEST MARKS
# ============================================================================

def pytest_configure(config):
    """Registra custom markers para pytest."""
    config.addinivalue_line(
        "markers", "slow: marca tests que son lentos (requieren Qdrant/OpenAI)"
    )
    config.addinivalue_line(
        "markers", "integration: marca tests de integración (flujos completos)"
    )
    config.addinivalue_line(
        "markers", "unit: marca tests unitarios (sin dependencias externas)"
    )


# ============================================================================
# FIXTURES COMPARTIDAS
# ============================================================================

@pytest.fixture
def api_client():
    """Cliente REST para tests de API."""
    return APIClient()


@pytest.fixture
def user(db):
    """Usuario de prueba."""
    return User.objects.create_user(
        username="testuser",
        email="test@example.com",
        password="testpass123"
    )


@pytest.fixture
def assistant(db):
    """Asistente de prueba (SIN Qdrant)."""
    return Assistant.objects.create(
        name=f"Asistente Test {fake.word()}",
        instructions="Eres un asistente de prueba para testing.",
        qdrant_collection_name=f"test_collection_{uuid.uuid4().hex[:8]}",
        is_active=True
    )


@pytest.fixture
def conversation(db, assistant):
    """Conversación de prueba."""
    return Conversation.objects.create(
        assistant=assistant,
        user_identifier=fake.user_name(),
        title="Test Conversation"
    )


@pytest.fixture
def document(db, assistant):
    """Documento de prueba (sin procesamiento)."""
    return Document.objects.create(
        assistant=assistant,
        title="Test Document",
        file="test_docs/test.txt",
        status=DocumentStatus.PENDING,
        num_chunks=0
    )


@pytest.fixture
def document_chunk(db, document):
    """Fragmento de documento con embedding simulado."""
    return DocumentChunk.objects.create(
        document=document,
        text="Este es un fragmento de prueba para testing.",
        chunk_index=0,
        qdrant_point_id=f"test_point_{uuid.uuid4().hex[:8]}",
        page_number=1,
        source_metadata={"source": "test", "format": "txt"}
    )


@pytest.fixture
def message(db, conversation, document_chunk):
    """Mensaje de prueba con contexto."""
    return Message.objects.create(
        conversation=conversation,
        user_message="¿Cuál es el tema principal?",
        assistant_response="El tema principal es testing.",
        retrieved_context=[
            {
                "text": document_chunk.text,
                "document_id": str(document_chunk.document.id),  # UUID → string
                "page_number": 1,
                "similarity_score": 0.95
            }
        ],
        citations=[
            {
                "document_id": str(document_chunk.document.id),  # UUID → string
                "page_number": 1,
                "snippet": "tema principal",
                "similarity_score": 0.95,
                "explicitly_mentioned": True
            }
        ],
        tokens_used=150,
        response_time_ms=1500
    )


@pytest.fixture
def api_client_with_user(db, user):
    """Cliente API autenticado (si lo necesitamos después)."""
    client = APIClient()
    # client.force_authenticate(user=user)  # Descomentar si hay auth
    return client


@pytest.fixture
def mock_pdf_file():
    """Archivo PDF simulado."""
    pdf_content = b"%PDF-1.4\n%Test content\n"
    pdf_file = BytesIO(pdf_content)
    pdf_file.name = "test.pdf"
    return pdf_file


@pytest.fixture
def mock_text_file():
    """Archivo TXT simulado."""
    text_content = b"Este es contenido de prueba para testing.\nConiene varias lineas."
    text_file = BytesIO(text_content)
    text_file.name = "test.txt"
    return text_file


# ============================================================================
# OVERRIDES DE DJANGO
# ============================================================================

@pytest.fixture
def settings_override():
    """Context manager para override de settings temporales."""
    return override_settings(
        DEBUG=True,
        TESTING=True,
        QDRANT_URL="http://localhost:6333",
        OPENAI_API_KEY="test-api-key-12345"
    )


# ============================================================================
# UTILIDADES
# ============================================================================

@pytest.fixture
def clean_qdrant():
    """
    Limpia colecciones de test en Qdrant después de cada test.
    USAR CON CUIDADO: Solo si Qdrant está disponible.
    """
    def cleanup():
        try:
            qm = QdrantManager()
            collections = qm.client.get_collections().collections
            for collection in collections:
                if "test_" in collection.name:
                    qm.delete_collection(collection.name)
        except Exception as e:
            print(f"⚠️  No se pudo limpiar Qdrant: {e}")
    
    yield
    cleanup()
