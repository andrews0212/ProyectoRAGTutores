"""
Servicio de Chat RAG - Modo Mock para desarrollo local.

Cuando no hay conexión a Azure, este modo permite probar la lógica
sin depender de internet.
"""

import logging
import os
from typing import List, Dict, Any, Tuple
from .models import Message, Conversation, DocumentChunk

logger = logging.getLogger(__name__)


class MockRAGChatService:
    """
    Versión mock del RAGChatService para desarrollo sin conexión.
    """
    
    def __init__(self, assistant, llm_model: str = None, temperature: float = 0.7):
        """
        Inicializar en modo mock.
        
        Args:
            assistant: Asistente
            llm_model: Ignorado en mock
            temperature: Ignorado en mock
        """
        self.assistant = assistant
        logger.warning(f"[MODO MOCK] RAGChatService iniciado sin conexión a Azure")
    
    def retrieve_context(
        self,
        query: str,
        limit: int = 5,
        score_threshold: float = 0.5,
    ) -> List[Dict[str, Any]]:
        """
        Mock: Devuelve contexto ficticio.
        """
        return [
            {
                "id": "mock-1",
                "document_title": "Documento de Prueba",
                "text": f"Información relevante sobre: {query}",
                "chunk_index": 0,
                "page_number": 1,
                "score": 0.95,
            }
        ]
    
    def build_messages(
        self,
        conversation: Conversation,
        user_message: str,
        retrieved_context: List[Dict[str, Any]],
        context_window: int = 5,
    ) -> List[Dict[str, str]]:
        """
        Mock: Construye lista de mensajes.
        """
        return [
            {"role": "system", "content": f"Eres {self.assistant.name}"},
            {"role": "user", "content": user_message},
        ]
    
    def generate_citations(
        self,
        assistant_response: str,
        retrieved_context: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Mock: Genera citas ficticias.
        """
        return [
            {
                "document": chunk["document_title"],
                "chunk_index": chunk["chunk_index"],
                "page": chunk.get("page_number", "N/A"),
                "snippet": chunk["text"][:200],
                "similarity_score": chunk["score"],
                "explicitly_mentioned": True,
            }
            for chunk in retrieved_context
        ]
    
    def chat(
        self,
        conversation: Conversation,
        user_message: str,
    ) -> Tuple[str, List[Dict[str, Any]], List[Dict[str, Any]], float]:
        """
        Mock: Flujo completo de chat con respuesta simulada.
        """
        import time
        start_time = time.time()
        
        try:
            # Recuperar contexto
            retrieved_context = self.retrieve_context(user_message)
            
            # Construir mensajes
            messages = self.build_messages(
                conversation,
                user_message,
                retrieved_context,
                context_window=5,
            )
            
            # Generar respuesta simulada
            assistant_response = (
                f"[MODO MOCK] Respondiendo a: '{user_message}'\n\n"
                f"Este es un servidor de prueba sin conexión a Azure OpenAI.\n"
                f"En producción, aquí recibirías una respuesta real del modelo o4-mini.\n\n"
                f"Contexto recuperado: {retrieved_context[0]['document_title']}"
            )
            
            # Generar citas
            citations = self.generate_citations(
                assistant_response,
                retrieved_context,
            )
            
            # Calcular tiempo
            response_time_ms = (time.time() - start_time) * 1000
            
            logger.warning(
                f"[MODO MOCK] Chat completado en {response_time_ms:.0f}ms"
            )
            
            return assistant_response, retrieved_context, citations, response_time_ms
        
        except Exception as e:
            error_msg = f"Error en chat mock: {str(e)}"
            logger.error(error_msg)
            raise


def get_chat_service(assistant, **kwargs):
    """
    Factory function que devuelve RAGChatService o MockRAGChatService
    según disponibilidad de conexión.
    
    Uso en vistas:
        service = get_chat_service(assistant)
        response, context, citations, time = service.chat(conversation, message)
    """
    # Detectar modo mock
    use_mock = os.getenv("USE_MOCK_RAG_SERVICE", "false").lower() == "true"
    
    if use_mock:
        logger.warning("⚠️  Usando MockRAGChatService (desarrollo sin Azure)")
        return MockRAGChatService(assistant, **kwargs)
    
    try:
        # Intentar importar el servicio real
        from .chat_service import RAGChatService
        logger.info("✓ RAGChatService inicializado (conexión a Azure)")
        return RAGChatService(assistant, **kwargs)
    
    except Exception as e:
        logger.warning(
            f"⚠️  No se pudo inicializar RAGChatService: {e}\n"
            f"Fallback a MockRAGChatService"
        )
        return MockRAGChatService(assistant, **kwargs)
