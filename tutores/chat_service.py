"""
Servicio de Chat RAG.

Pipeline:
1. Recuperar contexto del Qdrant (solo documentos del asistente)
2. Construir prompt con historial + instrucciones + contexto
3. Generar respuesta con LLM
4. Extraer citas del contexto usado
5. Guardar mensaje con contexto y citas
"""

import logging
import time
import os
import hashlib
import numpy as np
import math
from typing import List, Dict, Any, Tuple

from openai import AzureOpenAI
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

from .qdrant_service import QdrantManager
from .models import Message, Conversation, DocumentChunk

logger = logging.getLogger(__name__)


class RAGChatService:
    """
    Servicio de chat con RAG (Retrieval-Augmented Generation).
    
    Características:
    - Recuperación de contexto aislado por asistente
    - Construcción inteligente de prompts
    - Generación con LLM
    - Generación automática de citas
    """
    
    def __init__(self, assistant, llm_model: str = None, temperature: float = 0.7):
        """
        Inicializar servicio con Azure OpenAI.
        
        Args:
            assistant: Asistente del servicio (guardado en self.assistant)
            llm_model: Modelo LLM a usar (default: de variable de entorno)
            temperature: Parámetro de creatividad (0-1) - o4-mini ignora esto y usa 1.0
        """
        self.assistant = assistant
        self.qdrant_manager = QdrantManager()
        # o4-mini solo acepta temperature=1.0
        self.temperature = 1.0
        self.deployment_name = os.getenv("AZURE_DEPLOYMENT_NAME", "o4-mini")
        
        # Cliente Azure OpenAI nativo (no LangChain ChatOpenAI)
        self.client = AzureOpenAI(
            api_key=os.getenv("AZURE_OPENAI_API_KEY"),
            api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-12-01-preview"),
            azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
        )
        
        logger.info(
            f"RAGChatService inicializado con Azure OpenAI ({self.deployment_name})"
        )
    
    def _generate_embedding(self, text: str) -> List[float]:
        """
        Generar embedding usando Azure OpenAI (text-embedding-3-small).
        
        Args:
            text: Texto a vectorizar
        
        Returns:
            Vector normalizado de 1536 dimensiones (norma L2 = 1.0)
        """
        try:
            embedding = self.client.embeddings.create(
                model="text-embedding-3-small",
                input=text
            )
            vec = embedding.data[0].embedding
            # Normalizar: dividir por norma L2 para mejorar similitud coseno
            norm = (sum(v**2 for v in vec))**0.5
            normalized = [v / norm for v in vec] if norm > 0 else vec
            logger.info(f"✓ Embedding: {len(normalized)} dims, norma L2: {norm:.6f}")
            return normalized
        except Exception as e:
            logger.warning(f"Error generando embedding: {e}")
            logger.warning(f"⚠️  Retornando vector cero de 1536 dimensiones")
            return [0.0] * 1536
    
    def retrieve_context(
        self,
        query: str,
        limit: int = 5,
        score_threshold: float = 0.2,
    ) -> List[Dict[str, Any]]:
        """
        Recuperar contexto relevante del asistente.
        
        Args:
            query: Pregunta del usuario
            limit: Número máximo de documentos
            score_threshold: Umbral de similitud (0.2 es bajo, permite más resultados)
        
        Returns:
            Lista de fragmentos relevantes con metadata
        """
        try:
            # Generar embedding de la query
            query_embedding = self._generate_embedding(query)
            
            # Buscar en la colección del asistente
            results = self.qdrant_manager.search_similar(
                collection_name=self.assistant.qdrant_collection_name,
                query_vector=query_embedding,
                limit=limit,
                score_threshold=score_threshold,
            )
            
            logger.info(f"Búsqueda Qdrant: {len(results)} resultados encontrados")
            
            # Recuperar chunks desde DB para tener toda la metadata
            retrieved_chunks = []
            for result in results:
                try:
                    chunk = DocumentChunk.objects.get(
                        qdrant_point_id=result["point_id"]
                    )
                    retrieved_chunks.append({
                        "id": str(chunk.id),
                        "document_title": chunk.document.title,
                        "text": chunk.text,
                        "chunk_index": chunk.chunk_index,
                        "page_number": chunk.page_number,
                        "score": result["score"],
                    })
                    logger.info(f"Chunk recuperado con score: {result['score']:.4f}")
                except DocumentChunk.DoesNotExist:
                    logger.warning(
                        f"Chunk con qdrant_point_id {result['point_id']} no encontrado"
                    )
            
            return retrieved_chunks
        
        except Exception as e:
            logger.error(f"Error recuperando contexto: {e}")
            return []
    
    def build_messages(
        self,
        conversation: Conversation,
        user_message: str,
        retrieved_context: List[Dict[str, Any]],
        context_window: int = 5,
    ) -> List[Dict[str, str]]:
        """
        Construir lista de mensajes para el LLM.
        
        Estructura:
        1. System message: instrucciones del asistente
        2. Historial previo (últimos context_window mensajes)
        3. Contexto recuperado
        4. Nuevo mensaje del usuario
        
        Args:
            conversation: Conversación actual
            user_message: Mensaje actual del usuario
            retrieved_context: Fragmentos recuperados
            context_window: Cuántos mensajes previos incluir
        
        Returns:
            Lista de mensajes en formato LangChain
        """
        messages = []
        
        # 1. System message con instrucciones
        system_prompt = f"""Eres {self.assistant.name}.

Instrucciones:
{self.assistant.instructions}

Limitaciones:
- SOLO debes responder basado en los documentos proporcionados.
- Si no tienes información suficiente en los documentos, responde explícitamente: "No tengo información disponible en los documentos proporcionados para responder esta pregunta."
- SIEMPRE incluye citas de los documentos usados en tu respuesta.
- Sé conciso, preciso y educado."""
        
        messages.append(SystemMessage(content=system_prompt))
        
        # 2. Historial conversacional (últimos mensajes)
        recent_messages = conversation.messages.order_by("-created_at")[
            :context_window
        ][::-1]  # Invertir para orden cronológico
        
        for msg in recent_messages:
            messages.append(HumanMessage(content=msg.user_message))
            if msg.assistant_response:
                messages.append(AIMessage(content=msg.assistant_response))
        
        # 3. Contexto recuperado
        if retrieved_context:
            context_text = "Documentos de referencia:\n"
            for i, chunk in enumerate(retrieved_context, 1):
                context_text += f"\n[{i}] {chunk['document_title']} (similitud: {chunk['score']:.2%})\n"
                context_text += f"{chunk['text'][:500]}...\n"
            
            messages.append(SystemMessage(content=context_text))
        else:
            messages.append(
                SystemMessage(
                    content="No se encontraron documentos relevantes para esta consulta."
                )
            )
        
        # 4. Nuevo mensaje del usuario
        messages.append(HumanMessage(content=user_message))
        
        return messages
    
    def generate_citations(
        self,
        assistant_response: str,
        retrieved_context: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Generar citas/referencias basadas en el contexto usado.
        
        Busca referencias explícitas en la respuesta o menciona
        todos los documentos consultados.
        
        Args:
            assistant_response: Respuesta generada
            retrieved_context: Fragmentos recuperados
        
        Returns:
            Lista de citas estructuradas
        """
        citations = []
        
        for chunk in retrieved_context:
            # Buscar si el fragmento es mencionado en la respuesta
            mentioned = chunk["text"][:100].lower() in assistant_response.lower()
            
            citations.append({
                "document": chunk["document_title"],
                "chunk_index": chunk["chunk_index"],
                "page": chunk.get("page_number", "N/A"),
                "snippet": chunk["text"][:200],
                "similarity_score": chunk["score"],
                "explicitly_mentioned": mentioned,
            })
        
        return citations
    
    def chat(
        self,
        conversation: Conversation,
        user_message: str,
    ) -> Tuple[str, List[Dict[str, Any]], List[Dict[str, Any]], float]:
        """
        Flujo completo de chat.
        
        Args:
            conversation: Conversación actual
            user_message: Mensaje del usuario
        
        Returns:
            Tupla (respuesta, contexto_recuperado, citas, tiempo_respuesta_ms)
        """
        start_time = time.time()
        
        try:
            # 1. Recuperar contexto
            retrieved_context = self.retrieve_context(
                user_message,
                limit=5,
                score_threshold=0.2,
            )
            
            # 2. Construir messages para LLM
            messages = self.build_messages(
                conversation,
                user_message,
                retrieved_context,
                context_window=5,
            )
            
            # 3. Generar respuesta con cliente Azure nativo
            logger.info("Generando respuesta con o4-mini en Azure...")
            
            # Convertir mensajes de LangChain a formato OpenAI
            messages_for_api = []
            for msg in messages:
                if isinstance(msg, SystemMessage):
                    messages_for_api.append({"role": "system", "content": msg.content})
                elif isinstance(msg, HumanMessage):
                    messages_for_api.append({"role": "user", "content": msg.content})
                elif isinstance(msg, AIMessage):
                    messages_for_api.append({"role": "assistant", "content": msg.content})
            
            response = self.client.chat.completions.create(
                model=self.deployment_name,
                messages=messages_for_api,
                temperature=self.temperature,
                max_completion_tokens=2000,
            )
            
            assistant_response = response.choices[0].message.content
            
            # 4. Generar citas
            citations = self.generate_citations(
                assistant_response,
                retrieved_context,
            )
            
            # 5. Calcular tiempo
            response_time_ms = (time.time() - start_time) * 1000
            
            logger.info(
                f"Chat completado en {response_time_ms:.0f}ms. "
                f"Contexto: {len(retrieved_context)}, "
                f"Citas: {len(citations)}"
            )
            
            return assistant_response, retrieved_context, citations, response_time_ms
        
        except Exception as e:
            error_msg = f"Error en chat: {str(e)}"
            logger.error(error_msg)
            raise
