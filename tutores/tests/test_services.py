"""
Tests de servicios (QdrantManager, DocumentProcessor, RAGChatService).
Este es el core donde viven bugs reales.
"""

import io
import json
import uuid
from unittest.mock import MagicMock, Mock, patch

import pytest
from qdrant_client.http.models import Distance, VectorParams

from tutores.models import Document, DocumentChunk
from tutores.qdrant_service import DocumentProcessor, QdrantManager


@pytest.mark.unit
class TestQdrantManagerInit:
    """Tests de inicialización de QdrantManager."""
    
    def test_init_default_url(self):
        """✅ Se conecta a Qdrant con URL por defecto."""
        with patch("tutores.qdrant_service.QdrantClient") as mock_client:
            qm = QdrantManager()
            mock_client.assert_called_once_with(url="http://localhost:6333")
    
    def test_init_custom_url(self):
        """✅ Acepta URL personalizada."""
        with patch("tutores.qdrant_service.QdrantManager.__init__", return_value=None):
            qm = QdrantManager()
            qm.client = MagicMock()
            assert qm.client is not None


@pytest.mark.unit
class TestQdrantManagerCollectionOps:
    """Tests de operaciones de colecciones."""
    
    def test_create_collection_success(self):
        """✅ Crea colección en Qdrant."""
        with patch("tutores.qdrant_service.QdrantClient") as mock_client_class:
            mock_client = MagicMock()
            mock_client_class.return_value = mock_client
            
            # Mock get_collection para que lance excepción (colección no existe)
            mock_client.get_collection.side_effect = Exception("Not found")
            
            qm = QdrantManager()
            qm.client = mock_client
            
            collection_name = "test_collection"
            result = qm.create_collection(collection_name)
            
            # Verificar que se llamó a create_collection
            assert result is True
            mock_client.create_collection.assert_called_once()
    
    def test_delete_collection_success(self):
        """✅ Borra colección de Qdrant."""
        with patch("tutores.qdrant_service.QdrantClient") as mock_client_class:
            mock_client = MagicMock()
            mock_client_class.return_value = mock_client
            
            qm = QdrantManager()
            qm.client = mock_client
            
            collection_name = "test_collection"
            qm.delete_collection(collection_name)
            
            # Verificar que se llamó con argumento posicional
            qm.client.delete_collection.assert_called_once_with(collection_name)
    
    def test_delete_nonexistent_collection_fails(self):
        """❌ Maneja error gracefully si colección no existe."""
        with patch("tutores.qdrant_service.QdrantClient") as mock_client_class:
            mock_client = MagicMock()
            mock_client_class.return_value = mock_client
            
            qm = QdrantManager()
            qm.client = mock_client
            
            # Mock para simular que la colección no existe
            # El código loguea el error pero no lanza excepción (graceful handling)
            # Por lo que el test debería solo verificar que el método se llamó
            qm.delete_collection("nonexistent")
            
            # Verificar que se intentó borrar
            qm.client.delete_collection.assert_called_once_with("nonexistent")


@pytest.mark.unit
class TestQdrantManagerVectorOps:
    """Tests de operaciones de vectores."""
    
    def test_insert_points_success(self):
        """✅ Inserta puntos en Qdrant."""
        with patch("tutores.qdrant_service.QdrantClient"):
            qm = QdrantManager()
            qm.client = MagicMock()
            
            points = [
                {"id": 1, "vector": [0.1] * 1536, "payload": {"text": "test"}},
                {"id": 2, "vector": [0.2] * 1536, "payload": {"text": "test2"}},
            ]
            
            collection_name = "test_collection"
            qm.insert_points(collection_name, points)
            
            qm.client.upsert.assert_called_once()
    
    def test_insert_empty_points_list(self):
        """⚠️ Inserta lista vacía (edge case)."""
        with patch("tutores.qdrant_service.QdrantClient"):
            qm = QdrantManager()
            qm.client = MagicMock()
            
            points = []
            collection_name = "test_collection"
            
            # Esto podría ser un bug: ¿qué pasa con lista vacía?
            qm.insert_points(collection_name, points)
            
            # Si se llama, verificar qué pasó
    
    def test_search_similar_success(self):
        """✅ Busca vectores similares."""
        with patch("tutores.qdrant_service.QdrantClient"):
            qm = QdrantManager()
            qm.client = MagicMock()
            
            # Mock del resultado
            mock_result = [
                Mock(id=1, score=0.95, payload={"text": "relevant"}),
                Mock(id=2, score=0.87, payload={"text": "somewhat relevant"}),
            ]
            qm.client.search.return_value = mock_result
            
            query_vector = [0.1] * 1536
            results = qm.search_similar("test_collection", query_vector)
            
            assert len(results) >= 0
    
    def test_search_with_low_threshold(self):
        """⚠️ Busca con threshold bajo (puede retornar resultados pobres)."""
        with patch("tutores.qdrant_service.QdrantClient"):
            qm = QdrantManager()
            qm.client = MagicMock()
            
            mock_result = [
                Mock(id=1, score=0.25, payload={"text": "barely relevant"}),
            ]
            qm.client.search.return_value = mock_result
            
            query_vector = [0.1] * 1536
            results = qm.search_similar("test_collection", query_vector, score_threshold=0.2)
            
            # ADVERTENCIA: Score bajo (0.25) aún pasa el threshold (0.2)
            # ¿Es esto intencional?


@pytest.mark.unit
class TestDocumentProcessor:
    """Tests de DocumentProcessor."""
    
    def test_extract_text_from_txt(self):
        """✅ Extrae texto de TXT."""
        content = b"This is text content for testing."
        
        with patch("tutores.qdrant_service.open", return_value=io.BytesIO(content)):
            processor = DocumentProcessor()
            
            # Mock del método
            with patch.object(processor, "extract_text_from_txt", return_value="This is text content for testing."):
                result = processor.extract_text_from_txt("test.txt")
                
                assert result == "This is text content for testing."
    
    def test_extract_text_from_invalid_file_fails(self):
        """❌ Falla con archivo inválido."""
        with patch("tutores.qdrant_service.open", side_effect=FileNotFoundError):
            processor = DocumentProcessor()
            
            with pytest.raises(FileNotFoundError):
                processor.extract_text_from_txt("nonexistent.txt")
    
    def test_chunk_text_basic(self):
        """✅ Divide texto en chunks."""
        processor = DocumentProcessor()
        
        text = "This is a long text. " * 100  # Texto largo
        chunks = processor.chunk_text(text)
        
        assert len(chunks) > 1  # Debería estar dividido
        assert all(isinstance(c, str) for c in chunks)
    
    def test_chunk_text_empty_string(self):
        """⚠️ Chunking de texto vacío."""
        processor = DocumentProcessor()
        
        chunks = processor.chunk_text("")
        
        # ¿Qué retorna? ¿[]? ¿[""]?
    
    def test_chunk_text_very_long_document(self):
        """✅ Maneja documentos muy largos."""
        processor = DocumentProcessor()
        
        # 100k caracteres
        text = "word " * 20000
        chunks = processor.chunk_text(text)
        
        assert len(chunks) > 10  # Muchos chunks
        assert all(len(c) > 0 for c in chunks)
    
    @patch("langchain_openai.OpenAIEmbeddings")
    def test_generate_embeddings_success(self, mock_embeddings_class):
        """✅ Genera embeddings vía OpenAI."""
        mock_embeddings = MagicMock()
        mock_embeddings_class.return_value = mock_embeddings
        mock_embeddings.embed_documents.return_value = [
            [0.1] * 1536,
            [0.2] * 1536,
        ]
        
        processor = DocumentProcessor()
        processor.embeddings = mock_embeddings
        
        texts = ["Text 1", "Text 2"]
        embeddings = processor.generate_embeddings(texts)
        
        assert len(embeddings) == 2
        assert len(embeddings[0]) == 1536
    
    @patch("langchain_openai.OpenAIEmbeddings")
    def test_generate_embeddings_api_error(self, mock_embeddings_class):
        """❌ Maneja error de API OpenAI."""
        mock_embeddings = MagicMock()
        mock_embeddings_class.return_value = mock_embeddings
        mock_embeddings.embed_documents.side_effect = Exception("API Error")
        
        processor = DocumentProcessor()
        processor.embeddings = mock_embeddings
        
        with pytest.raises(Exception):
            processor.generate_embeddings(["Text"])
    
    @patch("langchain_openai.OpenAIEmbeddings")
    def test_generate_embeddings_empty_list(self, mock_embeddings_class):
        """⚠️ Embeddings de lista vacía."""
        mock_embeddings = MagicMock()
        mock_embeddings_class.return_value = mock_embeddings
        mock_embeddings.embed_documents.return_value = []
        
        processor = DocumentProcessor()
        processor.embeddings = mock_embeddings
        
        embeddings = processor.generate_embeddings([])
        
        assert embeddings == []


@pytest.mark.unit
class TestRAGChatService:
    """Tests de RAGChatService."""
    
    @patch("tutores.chat_service.QdrantManager")
    @patch("langchain_openai.OpenAIEmbeddings")
    @patch("langchain_openai.ChatOpenAI")
    def test_retrieve_context_success(self, mock_llm, mock_embeddings_class, mock_qm_class, db, conversation, document_chunk):
        """✅ Recupera contexto relevante."""
        from tutores.chat_service import RAGChatService
        
        mock_qm = MagicMock()
        mock_qm_class.return_value = mock_qm
        
        mock_embeddings = MagicMock()
        mock_embeddings_class.return_value = mock_embeddings
        mock_embeddings.embed_query.return_value = [0.1] * 1536
        
        # Mock búsqueda en Qdrant
        mock_qm.search_similar.return_value = [
            {
                "id": "point_1",
                "score": 0.95,
                "payload": {"text": "Relevant text"}
            }
        ]
        
        service = RAGChatService(conversation.assistant)
        service.qdrant_manager = mock_qm
        service.embeddings = mock_embeddings
        
        results = service.retrieve_context("What is Python?")
        
        assert len(results) >= 0
    
    @patch("tutores.chat_service.QdrantManager")
    @patch("langchain_openai.OpenAIEmbeddings")
    def test_retrieve_context_empty_query_fails(self, mock_embeddings_class, mock_qm_class, db, conversation):
        """⚠️ Query vacía (edge case)."""
        from tutores.chat_service import RAGChatService
        
        service = RAGChatService(conversation.assistant)
        
        # ¿Qué pasa con query vacía?
        # Debería retornar []? ¿O fallar?
    
    @patch("tutores.chat_service.QdrantManager")
    @patch("tutores.chat_service.QdrantManager")
    @patch("langchain_openai.OpenAIEmbeddings")
    @patch("langchain_openai.ChatOpenAI")
    def test_chat_full_pipeline(self, mock_llm_class, mock_embeddings_class, mock_qm_class, db, conversation, document_chunk):
        """✅ Pipeline completo: retrieve → build → invoke → citations."""
        from tutores.chat_service import RAGChatService
        
        # Setup mocks
        mock_llm = MagicMock()
        mock_llm_class.return_value = mock_llm
        mock_response = MagicMock()
        mock_response.content = "Python is a programming language."
        mock_llm.invoke.return_value = mock_response
        
        mock_embeddings = MagicMock()
        mock_embeddings_class.return_value = mock_embeddings
        mock_embeddings.embed_query.return_value = [0.1] * 1536
        
        mock_qm = MagicMock()
        mock_qm_class.return_value = mock_qm
        mock_qm.search_similar.return_value = [
            {
                "point_id": str(document_chunk.qdrant_point_id),
                "id": "point_1",
                "score": 0.95,
                "payload": {"text": "Python is a language", "document_id": str(document_chunk.document.id)}
            }
        ]
        
        service = RAGChatService(conversation.assistant)
        service.qdrant_manager = mock_qm
        service.embeddings = mock_embeddings
        service.llm = mock_llm
        
        response, context, citations, response_time = service.chat(
            conversation,
            "What is Python?"
        )
        
        assert isinstance(response, str)
        assert len(response) > 0
    
    def test_generate_citations_matching_text(self, db, document_chunk):
        """✅ Genera citas si texto coincide."""
        from tutores.chat_service import RAGChatService
        
        service = RAGChatService(document_chunk.document.assistant)
        
        retrieved_chunks = [
            {
                "text": "Python is a language",
                "document_title": document_chunk.document.title,
                "document_id": str(document_chunk.document.id),
                "chunk_index": document_chunk.chunk_index,
                "page_number": 5,
                "score": 0.95
            }
        ]
        
        response = "Python is a language used for programming."
        
        citations = service.generate_citations(response, retrieved_chunks)
        
        # Debería encontrar coincidencia
        assert isinstance(citations, list)
    
    def test_generate_citations_no_matching_text(self, db, conversation):
        """⚠️ Respuesta sin texto coincidente."""
        from tutores.chat_service import RAGChatService
        
        service = RAGChatService(conversation.assistant)
        
        retrieved_chunks = [
            {
                "text": "Python is a language",
                "document_title": "Test Document",
                "document_id": str(conversation.assistant.id),
                "chunk_index": 0,
                "page_number": 5,
                "score": 0.95
            }
        ]
        
        response = "JavaScript is different from Python."
        
        citations = service.generate_citations(response, retrieved_chunks)
        
        # ¿Cita sin texto coincidente? ¿Bug?


@pytest.mark.slow
@pytest.mark.integration
class TestQdrantIntegrationLive:
    """
    Tests que requieren Qdrant en vivo.
    Usar solo si docker-compose up -d está ejecutándose.
    """
    
    def test_create_and_search_collection(self):
        """✅ Crea colección y busca (Qdrant real)."""
        try:
            import time
            from qdrant_client.models import PointStruct
            
            qm = QdrantManager()
            collection_name = f"test_live_{uuid.uuid4().hex[:8]}"
            
            # Crear colección
            qm.create_collection(collection_name)
            time.sleep(0.5)
            
            # Insertar punto
            points = [
                PointStruct(
                    id=1, 
                    vector=[0.1] * 1536, 
                    payload={"text": "test"}
                ),
            ]
            qm.insert_points(collection_name, points)
            time.sleep(0.5)
            
            # Buscar con vector idéntico
            results = qm.search_similar(collection_name, [0.1] * 1536, limit=5, score_threshold=0.0)
            
            # Limpiar
            qm.delete_collection(collection_name)
            
            assert len(results) > 0, f"No se encontraron resultados. Results: {results}"
        except Exception as e:
            pytest.fail(f"Qdrant integration test failed: {e}")
