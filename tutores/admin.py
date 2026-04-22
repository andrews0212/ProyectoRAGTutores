"""
Configuración de Admin Django para Tutores API.
"""

from django.contrib import admin
from django.utils.html import format_html
from .models import Assistant, Document, DocumentChunk, Conversation, Message


@admin.register(Assistant)
class AssistantAdmin(admin.ModelAdmin):
    """Admin para asistentes."""
    list_display = (
        "name",
        "status_badge",
        "documents_count",
        "conversations_count",
        "created_at",
    )
    list_filter = ("is_active", "created_at")
    search_fields = ("name", "description")
    readonly_fields = (
        "id",
        "qdrant_collection_name",
        "created_at",
        "updated_at",
    )
    fieldsets = (
        ("Información Básica", {
            "fields": ("id", "name", "description", "is_active")
        }),
        ("Configuración", {
            "fields": ("instructions", "qdrant_collection_name")
        }),
        ("Timestamps", {
            "fields": ("created_at", "updated_at"),
            "classes": ("collapse",)
        }),
    )
    
    def status_badge(self, obj):
        color = "green" if obj.is_active else "red"
        status = "Activo" if obj.is_active else "Inactivo"
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            color,
            status
        )
    status_badge.short_description = "Estado"
    
    def documents_count(self, obj):
        return obj.documents.count()
    documents_count.short_description = "Documentos"
    
    def conversations_count(self, obj):
        return obj.conversations.count()
    conversations_count.short_description = "Conversaciones"


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    """Admin para documentos."""
    list_display = (
        "title",
        "assistant",
        "file_type",
        "status_badge",
        "num_chunks",
        "created_at",
    )
    list_filter = ("status", "file_type", "assistant", "created_at")
    search_fields = ("title", "assistant__name")
    readonly_fields = (
        "id",
        "status",
        "num_chunks",
        "error_message",
        "created_at",
        "updated_at",
    )
    fieldsets = (
        ("Información", {
            "fields": ("id", "assistant", "title", "file", "file_type")
        }),
        ("Procesamiento", {
            "fields": ("status", "error_message", "num_chunks")
        }),
        ("Timestamps", {
            "fields": ("created_at", "updated_at"),
            "classes": ("collapse",)
        }),
    )
    
    def status_badge(self, obj):
        colors = {
            "pending": "orange",
            "processing": "blue",
            "completed": "green",
            "failed": "red",
        }
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            colors.get(obj.status, "gray"),
            obj.get_status_display()
        )
    status_badge.short_description = "Estado"


@admin.register(DocumentChunk)
class DocumentChunkAdmin(admin.ModelAdmin):
    """Admin para chunks de documentos."""
    list_display = (
        "document",
        "chunk_index",
        "qdrant_point_id",
        "page_number",
    )
    list_filter = ("document__assistant", "document", "page_number")
    search_fields = ("document__title", "text")
    readonly_fields = (
        "id",
        "document",
        "chunk_index",
        "qdrant_point_id",
        "created_at",
    )
    fieldsets = (
        ("Información", {
            "fields": ("id", "document", "chunk_index", "qdrant_point_id")
        }),
        ("Contenido", {
            "fields": ("text",)
        }),
        ("Metadata", {
            "fields": ("page_number", "source_metadata"),
            "classes": ("collapse",)
        }),
    )


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    """Admin para conversaciones."""
    list_display = (
        "title_or_empty",
        "assistant",
        "user_identifier",
        "messages_count",
        "updated_at",
    )
    list_filter = ("assistant", "created_at", "updated_at")
    search_fields = ("title", "user_identifier", "assistant__name")
    readonly_fields = (
        "id",
        "created_at",
        "updated_at",
    )
    fieldsets = (
        ("Información", {
            "fields": ("id", "assistant", "user_identifier", "title")
        }),
        ("Timestamps", {
            "fields": ("created_at", "updated_at"),
            "classes": ("collapse",)
        }),
    )
    
    def title_or_empty(self, obj):
        return obj.title or "[Sin título]"
    title_or_empty.short_description = "Título"
    
    def messages_count(self, obj):
        return obj.messages.count()
    messages_count.short_description = "Mensajes"


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    """Admin para mensajes."""
    list_display = (
        "user_message_preview",
        "conversation",
        "response_time_display",
        "created_at",
    )
    list_filter = (
        "conversation__assistant",
        "created_at",
    )
    search_fields = (
        "user_message",
        "assistant_response",
        "conversation__title",
    )
    readonly_fields = (
        "id",
        "created_at",
    )
    fieldsets = (
        ("Conversación", {
            "fields": ("id", "conversation")
        }),
        ("Mensaje del Usuario", {
            "fields": ("user_message",)
        }),
        ("Respuesta del Asistente", {
            "fields": ("assistant_response",)
        }),
        ("RAG", {
            "fields": ("retrieved_context", "citations"),
            "classes": ("collapse",)
        }),
        ("Metadata", {
            "fields": ("tokens_used", "response_time_ms", "created_at"),
            "classes": ("collapse",)
        }),
    )
    
    def user_message_preview(self, obj):
        preview = obj.user_message[:50]
        if len(obj.user_message) > 50:
            preview += "..."
        return preview
    user_message_preview.short_description = "Pregunta"
    
    def response_time_display(self, obj):
        if obj.response_time_ms:
            return f"{obj.response_time_ms:.0f}ms"
        return "-"
    response_time_display.short_description = "Tiempo"
