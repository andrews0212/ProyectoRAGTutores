"""
Servicios para integración con Qdrant y procesamiento de documentos.

Responsabilidades:
- Gestión de colecciones en Qdrant
- Ingesta y vectorización de documentos
- Recuperación de contexto (RAG)
"""

import os
import logging
import time
from typing import List, Dict, Any, Tuple
from pathlib import Path
import hashlib
import numpy as np
import math
from collections import Counter

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import (
    PyPDFLoader,
    Docx2txtLoader,
    TextLoader,
)

logger = logging.getLogger(__name__)


class QdrantManager:
    """
    Gestor centralizado de operaciones en Qdrant.
    
    Responsabilidades:
    - Crear/eliminar colecciones por asistente
    - Insertar/eliminar vectores
    - Buscar vectores similares con filtros
    """
    
    def __init__(self, qdrant_url: str = "http://localhost:6333"):
        """
        Inicializar cliente de Qdrant.
        
        Args:
            qdrant_url: URL del servicio Qdrant
        """
        self.client = QdrantClient(url=qdrant_url)
        self.vector_size = 1536  # text-embedding-3-small
    
    def create_collection(self, collection_name: str) -> bool:
        """
        Crear colección en Qdrant para un asistente.
        
        Args:
            collection_name: Nombre único de la colección
        
        Returns:
            True si se creó, False si ya existe
        """
        try:
            # Verificar si ya existe
            try:
                self.client.get_collection(collection_name)
                logger.info(f"Colección '{collection_name}' ya existe")
                return False
            except Exception:
                pass
            
            # Crear colección
            self.client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(
                    size=self.vector_size,
                    distance=Distance.COSINE,
                ),
            )
            logger.info(f"Colección '{collection_name}' creada")
            return True
        
        except Exception as e:
            logger.error(f"Error creando colección: {e}")
            raise
    
    def delete_collection(self, collection_name: str) -> bool:
        """Eliminar colección."""
        try:
            self.client.delete_collection(collection_name)
            logger.info(f"Colección '{collection_name}' eliminada")
            return True
        except Exception as e:
            logger.error(f"Error eliminando colección: {e}")
            return False
    
    def insert_points(
        self,
        collection_name: str,
        points: List[PointStruct],
    ) -> bool:
        """
        Insertar puntos (vectores) en una colección.
        
        Args:
            collection_name: Nombre de colección
            points: Lista de puntos con embeddings
        
        Returns:
            True si se insertó exitosamente
        """
        try:
            if points:
                first_point = points[0]
                vec_dims = len(first_point.vector) if hasattr(first_point, 'vector') else len(first_point.vectors.default)
                logger.info(f"📌 Primer punto: {vec_dims} dimensiones, primeros 5 valores: {first_point.vector[:5] if hasattr(first_point, 'vector') else first_point.vectors.default[:5]}")
            
            self.client.upsert(
                collection_name=collection_name,
                points=points,
            )
            logger.info(f"Insertados {len(points)} puntos en '{collection_name}'")
            return True
        except Exception as e:
            logger.error(f"Error insertando puntos: {e}")
            raise
    
    def search_similar(
        self,
        collection_name: str,
        query_vector: List[float],
        limit: int = 5,
        score_threshold: float = 0.2,
    ) -> List[Dict[str, Any]]:
        """
        Buscar vectores similares en una colección.
        
        Args:
            collection_name: Nombre de colección
            query_vector: Vector de consulta (embedding)
            limit: Número máximo de resultados
            score_threshold: Umbral mínimo de similitud (0-1)
        
        Returns:
            Lista de resultados con score y payload (vacía si colección no existe)
        """
        try:
            # Verificar si la colección existe
            try:
                self.client.get_collection(collection_name)
            except Exception:
                logger.warning(f"Colección '{collection_name}' no existe")
                return []
            
            logger.info(f"📊 Query vector: {len(query_vector)} dims, primeros 5: {query_vector[:5]}")
            logger.info(f"🔍 Buscando en '{collection_name}' con threshold={score_threshold}")
            
            results = self.client.query_points(
                collection_name=collection_name,
                query=query_vector,
                limit=limit,
                score_threshold=score_threshold,
            )

            if not results.points and score_threshold > 0:
                logger.info(
                    f"⚠️ Sin resultados con threshold={score_threshold}. "
                    f"Reintentando sin threshold para obtener mejores matches."
                )
                results = self.client.query_points(
                    collection_name=collection_name,
                    query=query_vector,
                    limit=limit,
                    score_threshold=0.0,
                )
            
            logger.info(f"📈 Query devolvió {len(results.points)} puntos")
            for i, hit in enumerate(results.points):
                logger.info(f"  [{i}] Score: {hit.score:.6f}, ID: {hit.id}")
            
            return [
                {
                    "point_id": hit.id,
                    "score": hit.score,
                    "payload": hit.payload,

                }
                for hit in results.points
            ]
        
        except Exception as e:
            logger.error(f"Error buscando similares: {e}")
            return []
    
    def delete_points(
        self,
        collection_name: str,
        point_ids: List[int],
    ) -> bool:
        """Eliminar puntos específicos."""
        try:
            self.client.delete(
                collection_name=collection_name,
                points_selector=point_ids,
            )
            logger.info(f"Eliminados {len(point_ids)} puntos de '{collection_name}'")
            return True
        except Exception as e:
            logger.error(f"Error eliminando puntos: {e}")
            return False


class DocumentProcessor:
    """
    Procesamiento de documentos: extracción, chunking, vectorización.
    
    Pipeline:
    1. Cargar documento (PDF, DOCX, TXT, etc.)
    2. Extraer texto
    3. Dividir en chunks
    4. Generar embeddings (local con SentenceTransformers)
    5. Almacenar en Qdrant
    """
    
    def __init__(self, embeddings_model: str = "azure"):
        """
        Inicializar procesador con Azure OpenAI embeddings.
        
        Args:
            embeddings_model: Tipo de embedding ("azure" para Azure embeddings)
        """
        self.embeddings_type = embeddings_model
        self.vector_size = 1536  # text-embedding-3-small output
        
        # Cliente Azure OpenAI para embeddings
        from openai import AzureOpenAI
        self.embedding_client = AzureOpenAI(
            api_key=os.getenv("AZURE_OPENAI_API_KEY"),
            api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-12-01-preview"),
            azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
        )
        
        logger.info("✓ Usando Azure OpenAI (text-embedding-3-small) para embeddings")
        
        # Text splitter
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=3000,
            chunk_overlap=300,
            separators=["\n\n", "\n", " ", ""],
        )
    
    def extract_text_from_pdf(self, file_path: str) -> str:
        """Extraer texto de PDF."""
        try:
            loader = PyPDFLoader(file_path)
            docs = loader.load()
            # Combinar con metadata de página
            text = "\n".join(
                f"[Página {doc.metadata.get('page', 0)}]\n{doc.page_content}"
                for doc in docs
            )
            return text
        except Exception as e:
            logger.error(f"Error extrayendo PDF: {e}")
            raise
    
    def extract_text_from_docx(self, file_path: str) -> str:
        """Extraer texto de DOCX."""
        try:
            loader = Docx2txtLoader(file_path)
            docs = loader.load()
            return "\n".join(doc.page_content for doc in docs)
        except Exception as e:
            logger.error(f"Error extrayendo DOCX: {e}")
            raise
    
    def extract_text_from_txt(self, file_path: str) -> str:
        """Extraer texto de TXT."""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                return f.read()
        except Exception as e:
            logger.error(f"Error extrayendo TXT: {e}")
            raise
    
    def extract_text_from_md(self, file_path: str) -> str:
        """Extraer texto de Markdown."""
        return self.extract_text_from_txt(file_path)
    
    def extract_text_from_pptx(self, file_path: str) -> str:
        """Extraer texto de PPTX (requiere python-pptx)."""
        try:
            from pptx import Presentation
            
            prs = Presentation(file_path)
            text_parts = []
            
            for slide_idx, slide in enumerate(prs.slides, 1):
                text_parts.append(f"\n[Diapositiva {slide_idx}]\n")
                for shape in slide.shapes:
                    if hasattr(shape, "text"):
                        if shape.text.strip():
                            text_parts.append(shape.text)
            
            return "".join(text_parts)
        except Exception as e:
            logger.error(f"Error extrayendo PPTX: {e}")
            raise
    
    def extract_text(self, file_path: str, file_type: str) -> str:
        """
        Extraer texto según tipo de archivo.
        
        Args:
            file_path: Ruta al archivo
            file_type: Extensión del archivo (pdf, docx, txt, md, pptx)
        
        Returns:
            Texto extraído
        """
        file_type = file_type.lower()
        
        if file_type == "pdf":
            return self.extract_text_from_pdf(file_path)
        elif file_type == "docx":
            return self.extract_text_from_docx(file_path)
        elif file_type == "txt":
            return self.extract_text_from_txt(file_path)
        elif file_type == "md":
            return self.extract_text_from_md(file_path)
        elif file_type == "pptx":
            return self.extract_text_from_pptx(file_path)
        else:
            raise ValueError(f"Tipo de archivo no soportado: {file_type}")
    
    def chunk_text(self, text: str) -> List[str]:
        """
        Dividir texto en chunks.
        
        Args:
            text: Texto a dividir
        
        Returns:
            Lista de chunks
        """
        docs = self.splitter.create_documents([text])
        return [doc.page_content for doc in docs]
    
    def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        Generar embeddings usando Azure OpenAI (text-embedding-3-small).
        Retorna vectores NORMALIZADOS (norma L2 = 1.0) para mejor similitud coseno.
        
        Args:
            texts: Lista de textos
        
        Returns:
            Lista de vectores normalizados (1536 dimensiones)
        """
        try:
            normalized_embeddings = []
            batch_size = 32
            max_retries = 3

            for start in range(0, len(texts), batch_size):
                batch = texts[start:start + batch_size]
                batch_embeddings = None

                for attempt in range(1, max_retries + 1):
                    try:
                        response = self.embedding_client.embeddings.create(
                            model="text-embedding-3-small",
                            input=batch,
                        )
                        batch_embeddings = response.data
                        break
                    except Exception as e:
                        message = str(e)
                        if "RateLimitReached" in message or "429" in message:
                            wait_seconds = min(60, 5 * attempt)
                            logger.warning(
                                f"Rate limit en embeddings (lote {start // batch_size + 1}, "
                                f"intento {attempt}/{max_retries}). Reintentando en {wait_seconds}s..."
                            )
                            time.sleep(wait_seconds)
                            continue
                        raise

                if batch_embeddings is None:
                    raise RuntimeError("No se pudieron generar embeddings después de reintentos")

                for item in batch_embeddings:
                    vec = item.embedding
                    norm = (sum(v**2 for v in vec))**0.5
                    normalized = [v / norm for v in vec] if norm > 0 else vec
                    normalized_embeddings.append(normalized)

            logger.info(f"✓ Generados {len(normalized_embeddings)} embeddings normalizados")
            return normalized_embeddings
        except Exception as e:
            logger.error(f"Error generando embeddings con Azure: {e}")
            raise
    
    def process_document(
        self,
        file_path: str,
        file_type: str,
        document_title: str,
        assistant_id: str,
    ) -> Tuple[List[Dict[str, Any]], str]:
        """
        Procesamiento completo: extracción → chunking → embeddings.
        
        Args:
            file_path: Ruta del archivo
            file_type: Tipo de archivo
            document_title: Título del documento
            assistant_id: ID del asistente (para namespace)
        
        Returns:
            Tupla (lista_chunks, error_message o "")
        """
        try:
            # 1. Extraer texto
            logger.info(f"Extrayendo texto de {document_title}...")
            text = self.extract_text(file_path, file_type)
            
            if not text.strip():
                raise ValueError("No se pudo extraer texto del documento")
            
            # 2. Dividir en chunks
            logger.info(f"Dividiendo {document_title} en chunks...")
            chunks = self.chunk_text(text)
            
            if not chunks:
                raise ValueError("No se generaron chunks válidos")
            
            # 3. Generar embeddings
            logger.info(f"Generando embeddings para {len(chunks)} chunks...")
            embeddings = self.generate_embeddings(chunks)
            
            # 4. Construir lista de chunks con metadata
            result_chunks = []
            for idx, (chunk_text, embedding) in enumerate(
                zip(chunks, embeddings)
            ):
                chunk_data = {
                    "index": idx,
                    "text": chunk_text,
                    "embedding": embedding,
                    "metadata": {
                        "document_title": document_title,
                        "assistant_id": str(assistant_id),
                        "chunk_index": idx,
                        "total_chunks": len(chunks),
                    },
                }
                result_chunks.append(chunk_data)
            
            logger.info(f"Procesamiento completado: {len(result_chunks)} chunks")
            return result_chunks, ""
        
        except Exception as e:
            error_msg = f"Error procesando documento: {str(e)}"
            logger.error(error_msg)
            return [], error_msg
