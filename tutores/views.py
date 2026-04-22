"""
ViewSets DRF para endpoints REST.

Endpoints:
- /api/assistants/ (CRUD)
- /api/assistants/{id}/documents/ (Gestión de documentos)
- /api/conversations/ (Chat)
- /api/conversations/{id}/messages/ (Historial)
"""

import logging
import uuid
from rest_framework import viewsets, status, views
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser
from django.shortcuts import get_object_or_404
from django.db import transaction

from .models import (
    Assistant,
    Document,
    Conversation,
    Message,
)
from .serializers import (
    AssistantSerializer,
    AssistantDetailSerializer,
    DocumentSerializer,
    DocumentUploadSerializer,
    ConversationSerializer,
    ConversationDetailSerializer,
    MessageSerializer,
    CreateMessageSerializer,
)
from .qdrant_service import QdrantManager, DocumentProcessor
from .chat_service_mock import get_chat_service

logger = logging.getLogger(__name__)


class AssistantViewSet(viewsets.ModelViewSet):
    """
    CRUD de asistentes/tutores.
    
    Endpoints:
    - GET /api/assistants/ → Listar todos
    - POST /api/assistants/ → Crear
    - GET /api/assistants/{id}/ → Detalle
    - PUT /api/assistants/{id}/ → Actualizar
    - DELETE /api/assistants/{id}/ → Eliminar
    """
    queryset = Assistant.objects.all()
    serializer_class = AssistantSerializer
    filterset_fields = ["name", "is_active"]
    ordering_fields = ["name", "created_at"]
    ordering = ["-created_at"]
    
    def get_serializer_class(self):
        """Usar serializer detallado en retrieve."""
        if self.action == "retrieve":
            return AssistantDetailSerializer
        return AssistantSerializer
    
    @transaction.atomic
    def create(self, request, *args, **kwargs):
        """Crear asistente y su colección en Qdrant."""
        response = super().create(request, *args, **kwargs)
        
        if response.status_code == status.HTTP_201_CREATED:
            # Crear colección en Qdrant
            assistant = Assistant.objects.get(id=response.data["id"])
            try:
                qdrant_manager = QdrantManager()
                qdrant_manager.create_collection(
                    assistant.qdrant_collection_name
                )
                logger.info(
                    f"Colección Qdrant creada para {assistant.name}"
                )
            except Exception as e:
                logger.error(
                    f"Error creando colección Qdrant: {e}"
                )
                # No es crítico, la conversación puede continuar
        
        return response
    
    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        """Eliminar asistente y su colección en Qdrant."""
        assistant = self.get_object()
        collection_name = assistant.qdrant_collection_name
        
        # Eliminar de DB
        response = super().destroy(request, *args, **kwargs)
        
        # Eliminar colección de Qdrant
        if response.status_code == status.HTTP_204_NO_CONTENT:
            try:
                qdrant_manager = QdrantManager()
                qdrant_manager.delete_collection(collection_name)
                logger.info(
                    f"Colección Qdrant eliminada para {collection_name}"
                )
            except Exception as e:
                logger.error(
                    f"Error eliminando colección Qdrant: {e}"
                )
        
        return response


class DocumentViewSet(viewsets.ModelViewSet):
    """
    Gestión de documentos por asistente.
    
    Endpoints:
    - GET /api/assistants/{assistant_id}/documents/ → Listar
    - POST /api/assistants/{assistant_id}/documents/ → Subir
    - GET /api/assistants/{assistant_id}/documents/{id}/ → Detalle
    - DELETE /api/assistants/{assistant_id}/documents/{id}/ → Eliminar
    """
    serializer_class = DocumentSerializer
    parser_classes = (MultiPartParser, FormParser)
    filterset_fields = ["status", "file_type"]
    ordering_fields = ["created_at", "status"]
    ordering = ["-created_at"]
    
    def get_queryset(self):
        """Filtrar documentos del asistente."""
        assistant_id = self.kwargs.get("assistant_id")
        return Document.objects.filter(assistant_id=assistant_id)
    
    def get_serializer_class(self):
        """Usar serializer específico para upload."""
        if self.action == "create":
            return DocumentUploadSerializer
        return DocumentSerializer
    
    @transaction.atomic
    def create(self, request, *args, **kwargs):
        """Subir documento y procesarlo."""
        assistant_id = self.kwargs.get("assistant_id")
        assistant = get_object_or_404(Assistant, id=assistant_id)
        
        # Validar entrada
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        # Crear documento en status "pending"
        file = request.data["file"]
        file_type = file.name.split(".")[-1].lower()
        
        document = Document.objects.create(
            assistant=assistant,
            title=serializer.validated_data["title"],
            file=file,
            file_type=file_type,
            status="pending",
        )
        
        logger.info(f"Documento creado: {document.id}")
        
        # Procesar en background (Celery) o sincrónico
        # Por ahora, procesamiento sincrónico para simplicidad
        self._process_document(document, assistant)
        
        return Response(
            DocumentSerializer(document).data,
            status=status.HTTP_201_CREATED,
        )
    
    def _process_document(self, document: Document, assistant: Assistant):
        """
        Procesar documento: extracción → chunking → vectorización.
        
        TODO: Mover a tarea Celery para procesamiento asincrónico.
        """
        try:
            document.status = "processing"
            document.save()
            
            # Procesar
            processor = DocumentProcessor()
            chunks_data, error_msg = processor.process_document(
                file_path=document.file.path,
                file_type=document.file_type,
                document_title=document.title,
                assistant_id=assistant.id,
            )
            
            if error_msg:
                document.status = "failed"
                document.error_message = error_msg
                document.save()
                logger.error(f"Error procesando documento: {error_msg}")
                return
            
            # Garantizar que la colección existe en Qdrant
            from qdrant_client.models import PointStruct
            qdrant_manager = QdrantManager()
            
            try:
                # Intentar crear la colección (si ya existe, no hace nada)
                qdrant_manager.create_collection(assistant.qdrant_collection_name)
            except Exception as e:
                logger.warning(f"No se pudo crear colección: {e}")
            
            # Guardar chunks en DB
            points = []
            
            for chunk_data in chunks_data:
                # Crear punto para Qdrant
                point_id = str(
                    uuid.uuid5(
                        uuid.NAMESPACE_URL,
                        f"document:{document.id}:chunk:{chunk_data['index']}"
                    )
                )
                
                point = PointStruct(
                    id=point_id,
                    vector=chunk_data["embedding"],
                    payload=chunk_data["metadata"],
                )
                points.append(point)
                
                # Crear registro en DB
                from .models import DocumentChunk
                chunk = DocumentChunk.objects.create(
                    document=document,
                    text=chunk_data["text"],
                    chunk_index=chunk_data["index"],
                    qdrant_point_id=point_id,
                    source_metadata=chunk_data["metadata"],
                )
            
            # Insertar en Qdrant
            qdrant_manager.insert_points(
                collection_name=assistant.qdrant_collection_name,
                points=points,
            )
            
            # Actualizar documento
            document.status = "completed"
            document.num_chunks = len(chunks_data)
            document.save()
            
            logger.info(
                f"Documento procesado: {document.title} "
                f"({len(chunks_data)} chunks)"
            )
        
        except Exception as e:
            document.status = "failed"
            document.error_message = str(e)
            document.save()
            logger.error(f"Error crítico procesando documento: {e}")
    
    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        """Eliminar documento y sus chunks de Qdrant."""
        document = self.get_object()
        assistant = document.assistant
        
        # Obtener IDs de puntos
        point_ids = document.chunks.values_list(
            "qdrant_point_id",
            flat=True
        )
        
        # Eliminar de Qdrant
        if point_ids:
            try:
                qdrant_manager = QdrantManager()
                qdrant_manager.delete_points(
                    collection_name=assistant.qdrant_collection_name,
                    point_ids=list(point_ids),
                )
                logger.info(f"Chunks eliminados de Qdrant: {document.title}")
            except Exception as e:
                logger.error(f"Error eliminando de Qdrant: {e}")
        
        # Eliminar de DB
        return super().destroy(request, *args, **kwargs)


class ConversationViewSet(viewsets.ModelViewSet):
    """
    Gestión de conversaciones (sesiones de chat).
    
    Endpoints:
    - GET /api/conversations/ → Listar por usuario
    - POST /api/conversations/ → Crear nueva
    - GET /api/conversations/{id}/ → Ver historial
    - DELETE /api/conversations/{id}/ → Eliminar
    """
    serializer_class = ConversationSerializer
    filterset_fields = ["assistant", "user_identifier"]
    ordering_fields = ["created_at", "updated_at"]
    ordering = ["-updated_at"]
    
    def get_queryset(self):
        """Filtrar por usuario (desde header o query param)."""
        user_id = self.request.query_params.get(
            "user_id",
            self.request.headers.get("X-User-ID", "anonymous")
        )
        return Conversation.objects.filter(user_identifier=user_id)
    
    def get_serializer_class(self):
        """Serializer detallado en retrieve."""
        if self.action == "retrieve":
            return ConversationDetailSerializer
        return ConversationSerializer
    
    def create(self, request, *args, **kwargs):
        """Crear nueva conversación."""
        user_id = request.data.get(
            "user_identifier",
            request.headers.get("X-User-ID", "anonymous")
        )
        # Aceptar 'assistant' o 'assistant_id' por compatibilidad
        assistant_id = request.data.get("assistant") or request.data.get("assistant_id")
        title = request.data.get("title", "")
        
        if not assistant_id:
            return Response(
                {"error": "assistant o assistant_id es requerido"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        
        assistant = get_object_or_404(Assistant, id=assistant_id)
        
        conversation = Conversation.objects.create(
            assistant=assistant,
            user_identifier=user_id,
            title=title,
        )
        
        return Response(
            ConversationSerializer(conversation).data,
            status=status.HTTP_201_CREATED,
        )


class MessageViewSet(viewsets.ModelViewSet):
    """
    Gestión de mensajes dentro de una conversación.
    
    Endpoints:
    - GET /api/conversations/{conversation_id}/messages/ → Historial
    - POST /api/conversations/{conversation_id}/messages/ → Enviar mensaje
    """
    serializer_class = MessageSerializer
    ordering = ["created_at"]
    
    def get_queryset(self):
        """Filtrar mensajes de la conversación."""
        conversation_id = self.kwargs.get("conversation_id")
        return Message.objects.filter(conversation_id=conversation_id)
    
    @transaction.atomic
    def create(self, request, *args, **kwargs):
        """
        Crear mensaje, generar respuesta con RAG y guardar.
        
        Request:
        {
            "user_message": "¿Cuál es la capital de Francia?"
        }
        
        Response:
        {
            "id": "...",
            "user_message": "...",
            "assistant_response": "...",
            "retrieved_context": [...],
            "citations": [...],
            "created_at": "..."
        }
        """
        conversation_id = self.kwargs.get("conversation_id")
        conversation = get_object_or_404(Conversation, id=conversation_id)
        
        # Validar input
        serializer = CreateMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        user_message = serializer.validated_data["user_message"]
        
        try:
            # Generar respuesta con RAG
            chat_service = get_chat_service(assistant=conversation.assistant)
            (
                assistant_response,
                retrieved_context,
                citations,
                response_time_ms
            ) = chat_service.chat(
                conversation=conversation,
                user_message=user_message,
            )
            
            # Crear mensaje en DB
            message = Message.objects.create(
                conversation=conversation,
                user_message=user_message,
                assistant_response=assistant_response,
                retrieved_context=[
                    {
                        "id": ctx["id"],
                        "document": ctx["document_title"],
                        "text": ctx["text"][:500],
                        "score": ctx["score"],
                    }
                    for ctx in retrieved_context
                ],
                citations=citations,
                response_time_ms=response_time_ms,
            )
            
            # Actualizar título de conversación si es el primer mensaje
            if conversation.messages.count() == 1:
                conversation.title = (
                    user_message[:50] + "..."
                    if len(user_message) > 50
                    else user_message
                )
                conversation.save()
            
            return Response(
                MessageSerializer(message).data,
                status=status.HTTP_201_CREATED,
            )
        
        except Exception as e:
            logger.error(f"Error generando respuesta: {e}")
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
    
    def list(self, request, *args, **kwargs):
        """Listar historial de conversación."""
        queryset = self.filter_queryset(self.get_queryset())
        
        # Aplicar paginación
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = self.get_serializer(queryset, many=True)
        return Response({"results": serializer.data})
