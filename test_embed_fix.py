#!/usr/bin/env python
"""Test rápido del procesamiento de documentos con embeddings rápidos."""

import os
import sys
import django

# Setup Django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tutores_api.settings")
django.setup()

from tutores.qdrant_service import DocumentProcessor

# Test
processor = DocumentProcessor(embeddings_model="fast")
print("✓ DocumentProcessor inicializado")

# Test embeddings
texts = [
    "Hola, este es un documento de prueba.",
    "Este es otro chunk del mismo documento.",
]

embeddings = processor.generate_embeddings(texts)
print(f"✓ Generados {len(embeddings)} embeddings")
print(f"  Tamaño de cada vector: {len(embeddings[0])} dimensiones")
print(f"  Primer valor: {embeddings[0][0]:.4f}")

# Test chunking
text = "Lorem ipsum dolor sit amet. " * 50
chunks = processor.chunk_text(text)
print(f"✓ Texto dividido en {len(chunks)} chunks")

print("\n✅ Todo funciona correctamente!")
