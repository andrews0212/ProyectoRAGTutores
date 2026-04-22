"""
Tests de serializadores DRF.
Verifica validación de entrada y formato de salida.
"""

import io
import uuid
from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIRequestFactory

from tutores.models import Assistant, Conversation, Document, DocumentChunk, Message, DocumentStatus
from tutores.serializers import (
    AssistantDetailSerializer,
    AssistantSerializer,
    ConversationDetailSerializer,
    ConversationSerializer,
    CreateMessageSerializer,
    DocumentSerializer,
    DocumentUploadSerializer,
    MessageSerializer,
)


@pytest.mark.unit
class TestAssistantSerializer:
    """Tests del AssistantSerializer."""
    
    def test_serialize_assistant(self, db, assistant):
        """✅ Serializa asistente correctamente."""
        serializer = AssistantSerializer(assistant)
        
        assert uuid.UUID(serializer.data["id"]) == assistant.id
        assert serializer.data["name"] == assistant.name
        assert serializer.data["instructions"] == assistant.instructions
        assert serializer.data["is_active"] is True
    
    def test_deserialize_valid_assistant(self, db):
        """✅ Deserializa datos válidos."""
        data = {
            "name": "Test Tutor",
            "instructions": "You are a test tutor"
        }
        serializer = AssistantSerializer(data=data)
        
        assert serializer.is_valid(), serializer.errors
        assistant = serializer.save()
        assert assistant.name == "Test Tutor"
    
    def test_assistant_name_required(self, db):
        """❌ Falla si falta nombre."""
        data = {
            "instructions": "No name provided"
        }
        serializer = AssistantSerializer(data=data)
        
        assert not serializer.is_valid()
        assert "name" in serializer.errors
    
    def test_assistant_instructions_required(self, db):
        """❌ Falla si faltan instrucciones."""
        data = {
            "name": "Test Tutor"
        }
        serializer = AssistantSerializer(data=data)
        
        assert not serializer.is_valid()
        assert "instructions" in serializer.errors
    
    def test_assistant_detail_serializer(self, db, assistant):
        """✅ DetailSerializer incluye documentos."""
        serializer = AssistantDetailSerializer(assistant)
        
        assert "documents" in serializer.data
        assert "conversations_count" in serializer.data
        assert isinstance(serializer.data["documents"], list)
    
    def test_assistant_name_unique_validation(self, db, assistant):
        """❌ Falla si nombre ya existe."""
        data = {
            "name": assistant.name,  # Duplicado
            "instructions": "Different instructions"
        }
        serializer = AssistantSerializer(data=data)
        
        assert not serializer.is_valid()
        assert "name" in serializer.errors


@pytest.mark.unit
class TestDocumentSerializer:
    """Tests del DocumentSerializer."""
    
    def test_serialize_document(self, db, document):
        """✅ Serializa documento."""
        serializer = DocumentSerializer(document)
        
        assert uuid.UUID(serializer.data["id"]) == document.id
        assert serializer.data["title"] == document.title
        assert serializer.data["status"] == document.status
        assert serializer.data["num_chunks"] == 0
    
    def test_deserialize_valid_document(self, db, assistant):
        """✅ Deserializa documento válido."""
        pdf_file = SimpleUploadedFile(
            "test.pdf",
            b"PDF content",
            content_type="application/pdf"
        )
        data = {
            "title": "New Document",
            "file": pdf_file,
            "file_type": "pdf"
        }
        serializer = DocumentSerializer(data=data)
        
        assert serializer.is_valid(), serializer.errors
    
    def test_document_title_required(self, db):
        """❌ Falta título."""
        data = {
            "status": DocumentStatus.PENDING
        }
        serializer = DocumentSerializer(data=data)
        
        assert not serializer.is_valid()
        assert "title" in serializer.errors


@pytest.mark.unit
class TestDocumentUploadSerializer:
    """Tests de validación de upload de archivos."""
    
    def test_upload_valid_pdf(self, db):
        """✅ Acepta PDF válido."""
        pdf_file = SimpleUploadedFile(
            "test.pdf",
            b"PDF content here",
            content_type="application/pdf"
        )
        data = {"title": "Test PDF", "file": pdf_file}
        
        serializer = DocumentUploadSerializer(data=data)
        assert serializer.is_valid(), serializer.errors
    
    def test_upload_valid_txt(self, db):
        """✅ Acepta TXT válido."""
        txt_file = SimpleUploadedFile(
            "test.txt",
            b"Text content",
            content_type="text/plain"
        )
        data = {"title": "Test TXT", "file": txt_file}
        
        serializer = DocumentUploadSerializer(data=data)
        assert serializer.is_valid(), serializer.errors
    
    def test_upload_valid_docx(self, db):
        """✅ Acepta DOCX válido."""
        docx_file = SimpleUploadedFile(
            "test.docx",
            b"DOCX content",
            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )
        data = {"title": "Test DOCX", "file": docx_file}
        
        serializer = DocumentUploadSerializer(data=data)
        assert serializer.is_valid(), serializer.errors
    
    def test_upload_invalid_extension_fails(self, db):
        """❌ Rechaza extensión no permitida."""
        exe_file = SimpleUploadedFile(
            "malware.exe",
            b"malicious",
            content_type="application/x-msdownload"
        )
        data = {"title": "Bad File", "file": exe_file}
        
        serializer = DocumentUploadSerializer(data=data)
        assert not serializer.is_valid()
    
    def test_upload_missing_file_fails(self, db):
        """❌ Falla si falta archivo."""
        data = {"title": "No File"}
        
        serializer = DocumentUploadSerializer(data=data)
        assert not serializer.is_valid()
    
    def test_upload_oversized_file_fails(self, db):
        """❌ Rechaza archivo > 50MB."""
        # Simular archivo grande
        large_file = SimpleUploadedFile(
            "large.pdf",
            b"x" * (51 * 1024 * 1024),  # 51MB
            content_type="application/pdf"
        )
        data = {"title": "Too Large", "file": large_file}
        
        serializer = DocumentUploadSerializer(data=data)
        assert not serializer.is_valid()


@pytest.mark.unit
class TestDocumentChunkSerializer:
    """Tests de DocumentChunkSerializer."""
    
    def test_serialize_chunk(self, db, document_chunk):
        """✅ Serializa chunk."""
        from tutores.serializers import DocumentChunkSerializer
        
        serializer = DocumentChunkSerializer(document_chunk)
        
        assert uuid.UUID(serializer.data["id"]) == document_chunk.id
        assert serializer.data["text"] == document_chunk.text
        assert serializer.data["chunk_index"] == 0
        assert serializer.data["page_number"] == 1


@pytest.mark.unit
class TestConversationSerializer:
    """Tests de ConversationSerializer."""
    
    def test_serialize_conversation(self, db, conversation):
        """✅ Serializa conversación."""
        serializer = ConversationSerializer(conversation)
        
        assert uuid.UUID(serializer.data["id"]) == conversation.id
        assert serializer.data["assistant_name"] == conversation.assistant.name
        assert serializer.data["user_identifier"] == conversation.user_identifier
    
    def test_detail_serializer_includes_messages(self, db, conversation, message):
        """✅ DetailSerializer incluye mensajes."""
        serializer = ConversationDetailSerializer(conversation)
        
        assert "messages" in serializer.data
        assert isinstance(serializer.data["messages"], list)
        assert len(serializer.data["messages"]) >= 1


@pytest.mark.unit
class TestMessageSerializer:
    """Tests de MessageSerializer."""
    
    def test_serialize_message(self, db, message):
        """✅ Serializa mensaje completo."""
        serializer = MessageSerializer(message)
        
        assert uuid.UUID(serializer.data["id"]) == message.id
        assert serializer.data["user_message"] == message.user_message
        assert serializer.data["assistant_response"] == message.assistant_response
        assert isinstance(serializer.data["retrieved_context"], list)
        assert isinstance(serializer.data["citations"], list)
    
    def test_message_tokens_displayed(self, db, message):
        """✅ Incluye tokens_used en serialización."""
        serializer = MessageSerializer(message)
        
        assert "tokens_used" in serializer.data
        assert serializer.data["tokens_used"] == 150
    
    def test_message_response_time_displayed(self, db, message):
        """✅ Incluye response_time_ms en serialización."""
        serializer = MessageSerializer(message)
        
        assert "response_time_ms" in serializer.data
        assert serializer.data["response_time_ms"] == 1500


@pytest.mark.unit
class TestCreateMessageSerializer:
    """Tests de CreateMessageSerializer (para POST)."""
    
    def test_create_message_valid(self, db):
        """✅ Deserializa mensaje de entrada válido."""
        data = {
            "user_message": "What is the meaning of life?"
        }
        serializer = CreateMessageSerializer(data=data)
        
        assert serializer.is_valid(), serializer.errors
    
    def test_create_message_empty_fails(self, db):
        """❌ Falla si mensaje vacío."""
        data = {
            "user_message": ""
        }
        serializer = CreateMessageSerializer(data=data)
        
        assert not serializer.is_valid()
    
    def test_create_message_too_long_fails(self, db):
        """❌ Falla si mensaje > 10k caracteres."""
        data = {
            "user_message": "x" * 10001  # Excede límite
        }
        serializer = CreateMessageSerializer(data=data)
        
        assert not serializer.is_valid()
    
    def test_create_message_required(self, db):
        """❌ Falta user_message."""
        data = {}
        serializer = CreateMessageSerializer(data=data)
        
        assert not serializer.is_valid()
        assert "user_message" in serializer.errors


@pytest.mark.unit
class TestSerializerEdgeCases:
    """Tests de casos límite en serializadores."""
    
    def test_serialize_with_none_values(self, db, conversation):
        """✅ Maneja valores None/empty correctamente."""
        msg = Message.objects.create(
            conversation=conversation,
            user_message="Test",
            assistant_response="Response",
            retrieved_context=[],  # Empty list en lugar de None
            citations=[]  # Empty list en lugar de None
        )
        
        serializer = MessageSerializer(msg)
        assert serializer.data["retrieved_context"] == []
        assert serializer.data["citations"] == []
    
    def test_serialize_large_json_fields(self, db, conversation):
        """✅ Maneja JSON fields grandes."""
        large_context = [
            {"text": f"Fragment {i}", "score": 0.9 - (i * 0.01)}
            for i in range(100)  # 100 fragmentos
        ]
        
        msg = Message.objects.create(
            conversation=conversation,
            user_message="Test",
            assistant_response="Response",
            retrieved_context=large_context
        )
        
        serializer = MessageSerializer(msg)
        assert len(serializer.data["retrieved_context"]) == 100
