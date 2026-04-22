#!/usr/bin/env python
import os
import django
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tutores_api.settings")
django.setup()

from tutores.chat_service import RAGChatService
from tutores.models import Assistant, Conversation

print('='*50)
print('TEST FINAL: Sistema RAG con o4-mini')
print('='*50)
print()

try:
    # 1. Obtener asistente
    assistant = Assistant.objects.first()
    print(f'✓ Asistente: {assistant.name}')
    
    # 2. Inicializar servicio
    service = RAGChatService(assistant)
    print(f'✓ RAGChatService inicializado')
    
    # 3. Crear conversación
    conv = Conversation.objects.create(
        assistant=assistant,
        title='Final Test'
    )
    print(f'✓ Conversación: {conv.id}')
    
    # 4. Chat
    start = time.time()
    response, context, citations, time_ms = service.chat(
        conv,
        'En una frase, ¿cuál es tu nombre?'
    )
    total_time = time.time() - start
    
    print(f'✓ Respuesta recibida en {total_time:.2f}s')
    print()
    print(f'Modelo: o4-mini')
    print(f'Respuesta: {response[:150]}...')
    print(f'Contexto: {len(context)} docs')
    print(f'Citas: {len(citations)}')
    print()
    print('='*50)
    print('✅ TODO FUNCIONA CORRECTAMENTE')
    print('='*50)
    
except Exception as e:
    print(f'❌ Error: {e}')
    import traceback
    traceback.print_exc()
