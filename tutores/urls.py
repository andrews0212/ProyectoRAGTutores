"""
Configuración de rutas REST API.
"""

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    AssistantViewSet,
    DocumentViewSet,
    ConversationViewSet,
    MessageViewSet,
)

router = DefaultRouter()

# Asistentes
router.register(r"assistants", AssistantViewSet)

# URLs anidadas
urlpatterns = [
    path("", include(router.urls)),
    
    # Documentos por asistente
    path(
        "assistants/<uuid:assistant_id>/documents/",
        DocumentViewSet.as_view({
            "get": "list",
            "post": "create",
        }),
        name="assistant-documents-list",
    ),
    path(
        "assistants/<uuid:assistant_id>/documents/<uuid:pk>/",
        DocumentViewSet.as_view({
            "get": "retrieve",
            "delete": "destroy",
        }),
        name="assistant-document-detail",
    ),
    
    # Conversaciones
    path(
        "conversations/",
        ConversationViewSet.as_view({
            "get": "list",
            "post": "create",
        }),
        name="conversation-list",
    ),
    path(
        "conversations/<uuid:pk>/",
        ConversationViewSet.as_view({
            "get": "retrieve",
            "delete": "destroy",
        }),
        name="conversation-detail",
    ),
    
    # Mensajes por conversación
    path(
        "conversations/<uuid:conversation_id>/messages/",
        MessageViewSet.as_view({
            "get": "list",
            "post": "create",
        }),
        name="message-list",
    ),
    path(
        "conversations/<uuid:conversation_id>/messages/<uuid:pk>/",
        MessageViewSet.as_view({
            "get": "retrieve",
        }),
        name="message-detail",
    ),
]
