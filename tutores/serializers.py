"""
Serializadores DRF para modelos de tutores/asistentes.

Responsabilidades:
- Validación de datos de entrada
- Serialización de salida
- Manejo de relaciones (nested, many-to-many, etc.)
"""

from rest_framework import serializers
from .models import (
    Assistant,
    Document,
    DocumentChunk,
    Conversation,
    Message,
)


class DocumentChunkSerializer(serializers.ModelSerializer):
    """Serialización simplificada de fragmentos para respuestas."""
    
    class Meta:
        model = DocumentChunk
        fields = [
            "id",
            "chunk_index",
            "text",
            "page_number",
            "source_metadata",
        ]
        read_only_fields = ["id", "chunk_index", "source_metadata"]


class DocumentSerializer(serializers.ModelSerializer):
    """Serialización de documentos con metadatos de procesamiento."""
    
    assistant_id = serializers.PrimaryKeyRelatedField(
        source="assistant.id",
        read_only=True
    )
    chunks_count = serializers.SerializerMethodField()
    file_size = serializers.SerializerMethodField()
    
    class Meta:
        model = Document
        fields = [
            "id",
            "assistant_id",
            "title",
            "file",
            "file_size",
            "file_type",
            "status",
            "error_message",
            "num_chunks",
            "chunks_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "status",
            "error_message",
            "num_chunks",
            "created_at",
            "updated_at",
        ]
    
    def get_chunks_count(self, obj):
        """Contar chunks actuales."""
        return obj.chunks.count()
    
    def get_file_size(self, obj):
        """Obtener tamaño del archivo en bytes."""
        if obj.file:
            try:
                return obj.file.size
            except:
                return None
        return None


class AssistantSerializer(serializers.ModelSerializer):
    """Serialización de asistentes con documentos relacionados."""
    
    documents_count = serializers.SerializerMethodField()
    conversations_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Assistant
        fields = [
            "id",
            "name",
            "description",
            "instructions",
            "qdrant_collection_name",
            "documents_count",
            "conversations_count",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "qdrant_collection_name",
            "created_at",
            "updated_at",
        ]
    
    def get_documents_count(self, obj):
        return obj.documents.count()
    
    def get_conversations_count(self, obj):
        return obj.conversations.count()


class AssistantDetailSerializer(AssistantSerializer):
    """Serialización detallada con documentos anidados."""
    
    documents = DocumentSerializer(many=True, read_only=True)
    
    class Meta(AssistantSerializer.Meta):
        fields = AssistantSerializer.Meta.fields + ["documents"]


class MessageSerializer(serializers.ModelSerializer):
    """Serialización de mensajes con contexto y citas."""
    
    conversation_id = serializers.PrimaryKeyRelatedField(
        source="conversation.id",
        read_only=True
    )
    
    class Meta:
        model = Message
        fields = [
            "id",
            "conversation_id",
            "user_message",
            "assistant_response",
            "retrieved_context",
            "citations",
            "tokens_used",
            "response_time_ms",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "assistant_response",
            "retrieved_context",
            "citations",
            "tokens_used",
            "response_time_ms",
            "created_at",
        ]


class ConversationSerializer(serializers.ModelSerializer):
    """Serialización de conversaciones con historial de mensajes."""
    
    assistant_name = serializers.CharField(
        source="assistant.name",
        read_only=True
    )
    assistant = serializers.PrimaryKeyRelatedField(
        queryset=Assistant.objects.all()
    )
    messages_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Conversation
        fields = [
            "id",
            "assistant",
            "assistant_name",
            "user_identifier",
            "title",
            "messages_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "assistant_name",
            "messages_count",
            "created_at",
            "updated_at",
        ]
    
    def get_messages_count(self, obj):
        return obj.messages.count()


class ConversationDetailSerializer(ConversationSerializer):
    """Serialización detallada con historial completo."""
    
    messages = MessageSerializer(many=True, read_only=True)
    
    class Meta(ConversationSerializer.Meta):
        fields = ConversationSerializer.Meta.fields + ["messages"]


class CreateMessageSerializer(serializers.Serializer):
    """
    Serializador para crear mensajes (chat).
    
    Entrada:
    - user_message: str (el mensaje del usuario)
    
    Procesamiento:
    - Recupera contexto del RAG
    - Genera respuesta con LLM
    - Guarda mensaje con citas
    """
    user_message = serializers.CharField(max_length=10000, required=True)
    
    def validate_user_message(self, value):
        if not value.strip():
            raise serializers.ValidationError("El mensaje no puede estar vacío.")
        return value.strip()


class DocumentUploadSerializer(serializers.ModelSerializer):
    """Serializador para subida de documentos con validación de archivo."""
    
    class Meta:
        model = Document
        fields = ["title", "file"]
    
    def validate(self, data):
        file = data.get("file")
        
        # Validar extensión
        allowed_extensions = ["pdf", "docx", "pptx", "txt", "md"]
        ext = file.name.split(".")[-1].lower()
        if ext not in allowed_extensions:
            raise serializers.ValidationError(
                f"Tipo de archivo no permitido. Permitidos: {', '.join(allowed_extensions)}"
            )
        
        # Validar tamaño (max 50MB)
        if file.size > 50 * 1024 * 1024:
            raise serializers.ValidationError("El archivo no debe exceder 50MB.")
        
        return data
