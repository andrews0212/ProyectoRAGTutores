#!/usr/bin/env python
"""
Script de demostración para Tutores API.

Propósito: Ejemplo completo de uso de la API.
Requiere: OPENAI_API_KEY configurada en el entorno.

Uso:
    source venv/bin/activate
    export OPENAI_API_KEY="sk-xxx..."
    python demo.py
"""

import os
import sys
import django
from pathlib import Path

# Configurar Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'tutores_api.settings')
sys.path.insert(0, str(Path(__file__).parent))
django.setup()

from tutores.models import Assistant, Document, Conversation, Message
from tutores.qdrant_service import QdrantManager
from tutores.chat_service import RAGChatService
import uuid


def main():
    print("=" * 80)
    print("🧑‍🏫 DEMOSTRACIÓN: Tutores API con RAG")
    print("=" * 80)
    
    # 1. Crear asistente
    print("\n1️⃣ Creando asistente 'Tutor de Matemáticas'...")
    assistant, created = Assistant.objects.get_or_create(
        name="Tutor de Matemáticas",
        defaults={
            "description": "Especialista en álgebra, geometría y cálculo",
            "instructions": """Eres un profesor de matemáticas universitario.
Tu objetivo es:
1. Explicar conceptos de forma clara y didáctica
2. Proporcionar ejemplos cuando sea posible
3. Resolver problemas paso a paso
4. Si no tienes información en los documentos, di explícitamente que no puedes responder""",
        }
    )
    
    if created:
        print(f"   ✅ Asistente creado: {assistant.id}")
        print(f"   📁 Colección Qdrant: {assistant.qdrant_collection_name}")
    else:
        print(f"   ℹ️  Asistente ya existe: {assistant.id}")
    
    # 2. Crear colección en Qdrant
    print("\n2️⃣ Verificando colección en Qdrant...")
    try:
        qdrant_manager = QdrantManager()
        qdrant_manager.create_collection(assistant.qdrant_collection_name)
        print(f"   ✅ Colección lista: {assistant.qdrant_collection_name}")
    except Exception as e:
        print(f"   ⚠️  {e}")
    
    # 3. Crear documento de ejemplo (dummy)
    print("\n3️⃣ Simulando documento procesado...")
    # En una aplicación real, subirías un PDF/DOCX
    # Por ahora, creamos chunks manualmente para demostración
    
    # Este paso requeriría archivos reales
    print("   ℹ️  En producción: subir PDF/DOCX vía /api/assistants/{id}/documents/")
    
    # 4. Crear conversación
    print("\n4️⃣ Creando conversación...")
    conversation = Conversation.objects.create(
        assistant=assistant,
        user_identifier="usuario@example.com",
        title="Sesión de Cálculo",
    )
    print(f"   ✅ Conversación creada: {conversation.id}")
    
    # 5. Simular chat
    print("\n5️⃣ Simulando chat RAG...")
    print("   ℹ️  Sin documentos cargados, usaremos conocimiento base del LLM")
    
    # NOTA: Esto requerirá documentos en Qdrant para funcionar correctamente
    # Por ahora solo mostramos la estructura
    print("""
   Flujo de Chat:
   1. Usuario: "¿Cuál es la derivada de x^2?"
   2. Sistema: Busca en documentos del asistente
   3. Sistema: Construye prompt con contexto
   4. LLM: Genera respuesta
   5. Sistema: Extrae citas
   6. BD: Guarda mensaje con citas
    """)
    
    # 6. Mostrar endpoints
    print("\n" + "=" * 80)
    print("📚 ENDPOINTS DISPONIBLES")
    print("=" * 80)
    
    endpoints = """
    🤖 ASISTENTES:
        GET    /api/assistants/
        POST   /api/assistants/
        GET    /api/assistants/{id}/
        PUT    /api/assistants/{id}/
        DELETE /api/assistants/{id}/
    
    📄 DOCUMENTOS:
        GET    /api/assistants/{assistant_id}/documents/
        POST   /api/assistants/{assistant_id}/documents/
        GET    /api/assistants/{assistant_id}/documents/{id}/
        DELETE /api/assistants/{assistant_id}/documents/{id}/
    
    💬 CONVERSACIONES:
        GET    /api/conversations/
        POST   /api/conversations/
        GET    /api/conversations/{id}/
        DELETE /api/conversations/{id}/
    
    💭 MENSAJES:
        GET    /api/conversations/{conversation_id}/messages/
        POST   /api/conversations/{conversation_id}/messages/
    """
    print(endpoints)
    
    # 7. Ejemplos de curl
    print("\n" + "=" * 80)
    print("📋 EJEMPLOS DE USO (CURL)")
    print("=" * 80)
    
    examples = f"""
    1️⃣ CREAR ASISTENTE:
    curl -X POST http://localhost:8000/api/assistants/ \\
      -H "Content-Type: application/json" \\
      -d '{{
        "name": "Tutor de Física",
        "description": "Experto en mecánica, termodinámica y óptica",
        "instructions": "Eres profesor de física. Explica con ejemplos del mundo real."
      }}'
    
    2️⃣ SUBIR DOCUMENTO:
    curl -X POST http://localhost:8000/api/assistants/{assistant.id}/documents/ \\
      -F "title=Introducción al Cálculo" \\
      -F "file=@path/to/libro.pdf"
    
    3️⃣ CREAR CONVERSACIÓN:
    curl -X POST http://localhost:8000/api/conversations/ \\
      -H "Content-Type: application/json" \\
      -H "X-User-ID: usuario123" \\
      -d '{{
        "assistant_id": "{assistant.id}",
        "user_identifier": "usuario123",
        "title": "Mi sesión de estudio"
      }}'
    
    4️⃣ ENVIAR MENSAJE (CHAT):
    curl -X POST http://localhost:8000/api/conversations/{{conversation_id}}/messages/ \\
      -H "Content-Type: application/json" \\
      -d '{{
        "user_message": "¿Cuál es la integral de sin(x)?"
      }}'
    
    5️⃣ VER HISTORIAL:
    curl -X GET http://localhost:8000/api/conversations/{{conversation_id}}/
    """
    print(examples)
    
    # 8. Info de la BD
    print("\n" + "=" * 80)
    print("📊 ESTADO ACTUAL DE LA BASE DE DATOS")
    print("=" * 80)
    
    stats = f"""
    Asistentes: {Assistant.objects.count()}
    Documentos: {Document.objects.count()}
    Conversaciones: {Conversation.objects.count()}
    Mensajes: {Message.objects.count()}
    
    Asistente Actual:
    - ID: {assistant.id}
    - Nombre: {assistant.name}
    - Estado: {'🟢 Activo' if assistant.is_active else '🔴 Inactivo'}
    - Documentos: {assistant.documents.count()}
    - Conversaciones: {assistant.conversations.count()}
    - Colección Qdrant: {assistant.qdrant_collection_name}
    """
    print(stats)
    
    # 9. Admin panel
    print("\n" + "=" * 80)
    print("🔐 PANEL DE ADMINISTRACIÓN")
    print("=" * 80)
    print("""
    1. Crear superusuario (si no existe):
       python manage.py createsuperuser
    
    2. Acceder a:
       http://localhost:8000/admin/
    
    3. Gestionar desde admin:
       - Asistentes
       - Documentos
       - Conversaciones
       - Mensajes
    """)
    
    print("\n" + "=" * 80)
    print("✅ DEMOSTRACIÓN COMPLETADA")
    print("=" * 80)
    print("\n🚀 Para iniciar el servidor:")
    print("   python manage.py runserver 0.0.0.0:8000")
    print("\n📖 Documentación: Ver README.md")


if __name__ == "__main__":
    main()
