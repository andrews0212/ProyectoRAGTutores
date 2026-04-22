"""
Modelos de datos para la aplicación de asistentes/tutores con RAG.

Arquitectura:
- Assistant: Tutor/asistente especializado con instrucciones propias.
- Document: Archivo asociado a un asistente.
- DocumentChunk: Fragmentos del documento con embeddings.
- Conversation: Sesión de chat (por usuario + asistente).
- Message: Mensaje individual con contexto recuperado y respuesta.
"""

from django.db import models
from django.core.validators import FileExtensionValidator
from django.utils.translation import gettext_lazy as _
import uuid


# ============================================================================
# Choices/Enums para modelos (Django 4.0+ TextChoices)
# ============================================================================

class DocumentStatus(models.TextChoices):
    """Estados posibles de procesamiento de documentos."""
    PENDING = "pending", _("Pendiente")
    PROCESSING = "processing", _("Procesando")
    COMPLETED = "completed", _("Completado")
    FAILED = "failed", _("Error")


class Assistant(models.Model):
    """
    Un asistente/tutor especializado con instrucciones y documentos propios.
    
    Ejemplo:
    - Nombre: "Tutor de Ciencias"
    - Instrucciones: "Eres un profesor de biología especializado en..."
    - Documentos: Apuntes, libros, artículos específicos de ciencias.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(
        max_length=255,
        unique=True,
        verbose_name=_("Nombre del asistente")
    )
    description = models.TextField(
        blank=True,
        verbose_name=_("Descripción")
    )
    instructions = models.TextField(
        verbose_name=_("Instrucciones/Prompt del sistema"),
        help_text=_("Define cómo debe comportarse el asistente")
    )
    
    # Configuración de recuperación
    qdrant_collection_name = models.CharField(
        max_length=255,
        unique=True,
        verbose_name=_("Nombre de colección en Qdrant"),
        editable=False
    )
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["name"]),
            models.Index(fields=["is_active"]),
        ]
    
    def __str__(self):
        return self.name
    
    def save(self, *args, **kwargs):
        """Generar nombre de colección Qdrant si no existe."""
        if not self.qdrant_collection_name:
            # Format: assistant_{uuid}
            self.qdrant_collection_name = f"assistant_{self.id}"
        super().save(*args, **kwargs)


class Document(models.Model):
    """
    Documento asociado a un asistente específico.
    
    Soporta: PDF, DOCX, PPTX, TXT, Markdown.
    Cada documento se procesa, divide en chunks y vectoriza.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assistant = models.ForeignKey(
        Assistant,
        on_delete=models.CASCADE,
        related_name="documents",
        verbose_name=_("Asistente propietario")
    )
    
    title = models.CharField(max_length=255, verbose_name=_("Título"))
    file = models.FileField(
        upload_to="documents/%Y/%m/%d/",
        validators=[
            FileExtensionValidator(
                allowed_extensions=["pdf", "docx", "pptx", "txt", "md"]
            )
        ],
        verbose_name=_("Archivo")
    )
    
    # Metadata del documento
    file_type = models.CharField(
        max_length=10,
        choices=[
            ("pdf", "PDF"),
            ("docx", "Word"),
            ("pptx", "PowerPoint"),
            ("txt", "Texto"),
            ("md", "Markdown"),
        ],
        verbose_name=_("Tipo de archivo")
    )
    
    # Estado del procesamiento (usando TextChoices enum)
    status = models.CharField(
        max_length=20,
        choices=DocumentStatus.choices,
        default=DocumentStatus.PENDING,
        verbose_name=_("Estado de procesamiento"),
        db_index=True
    )
    error_message = models.TextField(
        blank=True,
        verbose_name=_("Mensaje de error")
    )
    
    # Referencia a TextChoices para acceso tipo Enum
    Status = DocumentStatus
    
    # Estadísticas
    num_chunks = models.IntegerField(default=0, verbose_name=_("Número de fragmentos"))
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ["-created_at"]
        unique_together = [["assistant", "title"]]
        indexes = [
            models.Index(fields=["assistant", "status"]),
            models.Index(fields=["created_at"]),
        ]
    
    def __str__(self):
        return self.title


class DocumentChunk(models.Model):
    """
    Fragmento de un documento con embedding vectorial.
    
    Almacena:
    - El texto del fragmento
    - Metadata (página, posición, etc.)
    - Embedding en Qdrant (referencia por point_id)
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name="chunks",
        verbose_name=_("Documento")
    )
    
    # Contenido
    text = models.TextField(verbose_name=_("Texto del fragmento"))
    chunk_index = models.IntegerField(verbose_name=_("Índice del fragmento"))
    
    # Referencia a Qdrant (para búsqueda vectorial)
    # BUG FIX: qdrant_point_id debe ser CharField (es un UUID string de Qdrant)
    qdrant_point_id = models.CharField(
        max_length=255,
        unique=True,
        verbose_name=_("ID de punto en Qdrant"),
        db_index=True
    )
    
    # Metadata
    page_number = models.IntegerField(
        null=True,
        blank=True,
        verbose_name=_("Número de página")
    )
    source_metadata = models.JSONField(
        default=dict,
        verbose_name=_("Metadata adicional")
    )
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ["document", "chunk_index"]
        unique_together = [["document", "chunk_index"]]
        indexes = [
            models.Index(fields=["document", "chunk_index"]),
            models.Index(fields=["qdrant_point_id"]),
        ]
    
    def __str__(self):
        return f"Chunk {self.chunk_index} de {self.document.title}"


class Conversation(models.Model):
    """
    Una sesión de chat de un usuario con un asistente específico.
    
    Propiedades:
    - Aislamiento: cada conversación está vinculada a un asistente.
    - Persistencia: el historial se mantiene en los mensajes relacionados.
    - Sesión: puede haber múltiples conversaciones por usuario/asistente.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assistant = models.ForeignKey(
        Assistant,
        on_delete=models.CASCADE,
        related_name="conversations",
        verbose_name=_("Asistente")
    )
    
    # Identificación de usuario (puede ser string, UUID, email, etc.)
    user_identifier = models.CharField(
        max_length=255,
        verbose_name=_("Identificador del usuario"),
        help_text=_("Email, UUID, o identificador único del usuario")
    )
    
    title = models.CharField(
        max_length=255,
        blank=True,
        verbose_name=_("Título de la conversación"),
        help_text=_("Autogenerado del primer mensaje si está vacío")
    )
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["assistant", "user_identifier"]),
            models.Index(fields=["created_at"]),
        ]
    
    def __str__(self):
        return f"{self.title or 'Conversación sin título'} ({self.assistant.name})"


class Message(models.Model):
    """
    Un mensaje individual en una conversación.
    
    Contiene:
    - El mensaje del usuario
    - La respuesta del asistente
    - Contexto recuperado del RAG
    - Citas/referencias usadas en la respuesta
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="messages",
        verbose_name=_("Conversación")
    )
    
    # Contenido del usuario
    user_message = models.TextField(verbose_name=_("Mensaje del usuario"))
    
    # Respuesta del asistente
    assistant_response = models.TextField(
        blank=True,
        verbose_name=_("Respuesta del asistente")
    )
    
    # Contexto recuperado (JSON)
    retrieved_context = models.JSONField(
        default=list,
        verbose_name=_("Contexto recuperado"),
        help_text=_("Lista de fragmentos recuperados del RAG")
    )
    
    # Citas/Referencias
    citations = models.JSONField(
        default=list,
        verbose_name=_("Citas"),
        help_text=_("Referencias a los documentos usados en la respuesta")
    )
    
    # Metadata
    tokens_used = models.IntegerField(
        null=True,
        blank=True,
        verbose_name=_("Tokens utilizados")
    )
    response_time_ms = models.FloatField(
        null=True,
        blank=True,
        verbose_name=_("Tiempo de respuesta (ms)")
    )
    
    # Timestamp
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["conversation", "created_at"]),
        ]
    
    def __str__(self):
        preview = self.user_message[:50]
        return f"Mensaje en {self.conversation}: {preview}..."
