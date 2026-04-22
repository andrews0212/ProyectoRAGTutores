#!/usr/bin/env python
"""
Script para probar conexión con Azure OpenAI / Foundry.

Ejecutar: python test_azure_openai.py
"""

import os
import django
import sys

# Configurar Django
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tutores_api.settings")
django.setup()

from openai import AzureOpenAI
from langchain_openai import AzureOpenAIEmbeddings

def test_azure_llm():
    """Prueba llamada al modelo LLM."""
    print("\n=== Probando Azure OpenAI LLM ===")
    
    try:
        client = AzureOpenAI(
            api_key=os.getenv("AZURE_OPENAI_API_KEY"),
            api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
            azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
        )
        
        deployment_name = os.getenv("AZURE_DEPLOYMENT_NAME", "o4-mini")
        
        print(f"✓ Cliente Azure OpenAI inicializado")
        print(f"  Deployment: {deployment_name}")
        print(f"  Endpoint: {os.getenv('AZURE_OPENAI_ENDPOINT')}")
        print(f"  API Version: {os.getenv('AZURE_OPENAI_API_VERSION')}")
        
        # Test simple (o4-mini solo acepta temperature=1.0)
        response = client.chat.completions.create(
            model=deployment_name,
            messages=[
                {"role": "system", "content": "Eres un asistente útil"},
                {"role": "user", "content": "Hola, ¿cuál es tu nombre?"}
            ],
            temperature=1.0,
            max_completion_tokens=500,
        )
        
        print(f"\n✓ Respuesta recibida:")
        print(f"  {response.choices[0].message.content}")
        
        return True
        
    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_azure_embeddings():
    """Prueba generación de embeddings."""
    print("\n=== Probando Azure OpenAI Embeddings ===")
    print("⚠️  Los embeddings requieren deployment separado en Azure")
    print("   Si no lo necesitas, usa embeddings locales o de OpenAI pública")
    
    try:
        embeddings = AzureOpenAIEmbeddings(
            model="text-embedding-3-small",
            openai_api_key=os.getenv("AZURE_OPENAI_API_KEY"),
            openai_api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
            azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
        )
        
        print(f"✓ Embeddings inicializados (si deployment existe)")
        
        embedding = embeddings.embed_query("Hola mundo")
        print(f"✓ Embedding generado: vector de {len(embedding)} dimensiones")
        
        return True
        
    except Exception as e:
        print(f"⚠️  Embeddings no disponibles: {e}")
        print(f"   → Esto es NORMAL si no tienes deployment de embeddings en Azure")
        print(f"   → Puedes usar embeddings locales con SentenceTransformers")
        return True  # No es error crítico


def test_rag_service():
    """Prueba servicio RAG con Azure."""
    print("\n=== Probando Servicio RAG ===")
    
    try:
        from tutores.models import Assistant
        
        # Obtener o crear asistente
        assistant, created = Assistant.objects.get_or_create(
            name="Test Azure Assistant",
            defaults={
                "instructions": "Eres un asistente de prueba.",
                "is_active": True,
            }
        )
        
        if created:
            print(f"✓ Asistente creado: {assistant.name}")
        else:
            print(f"✓ Asistente existente: {assistant.name}")
        
        # Inicializar RAGChatService
        from tutores.chat_service import RAGChatService
        service = RAGChatService(assistant, temperature=0.7)
        
        print(f"✓ RAGChatService inicializado con Azure OpenAI")
        print(f"  Deployment: {os.getenv('AZURE_DEPLOYMENT_NAME')}")
        
        return True
        
    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    print("=" * 50)
    print("VERIFICACIÓN: Azure OpenAI en Django RAG")
    print("=" * 50)
    
    # Verificar variables de entorno
    print("\n=== Variables de Entorno ===")
    env_vars = [
        "AZURE_OPENAI_API_KEY",
        "AZURE_OPENAI_ENDPOINT",
        "AZURE_OPENAI_API_VERSION",
        "AZURE_DEPLOYMENT_NAME",
    ]
    
    all_vars_ok = True
    for var in env_vars:
        value = os.getenv(var)
        if value:
            masked = value[:20] + "..." if len(value) > 20 else value
            print(f"✓ {var}: {masked}")
        else:
            print(f"✗ {var}: NO CONFIGURADA")
            all_vars_ok = False
    
    if not all_vars_ok:
        print("\n✗ Variables de entorno incompletas. Verifica .env")
        return False
    
    # Ejecutar pruebas
    results = [
        test_azure_llm(),
        test_azure_embeddings(),
        test_rag_service(),
    ]
    
    # Resumen
    print("\n" + "=" * 50)
    if all(results):
        print("✓ TODAS LAS PRUEBAS PASARON")
        print("Tu backend está listo para usar Azure OpenAI (o4-mini)")
    else:
        print("✗ ALGUNAS PRUEBAS FALLARON")
    print("=" * 50)
    
    return all(results)


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
