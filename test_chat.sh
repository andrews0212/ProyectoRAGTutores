#!/bin/bash
# Script para probar el chat con o4-mini

set -e

echo "=========================================="
echo "PRUEBA: Chat con o4-mini en Azure"
echo "=========================================="
echo ""

# Colores
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuración
API_URL="http://localhost:8000"
ASSISTANT_ID="7f47b5c3-8415-4156-b80d-fa329dd9e4bd"

echo -e "${BLUE}1. Creando conversación...${NC}"
CONV_RESPONSE=$(curl -s -X POST "$API_URL/api/conversations/" \
  -H "Content-Type: application/json" \
  -d "{\"assistant\": \"$ASSISTANT_ID\", \"title\": \"Test o4-mini\"}")

CONV_ID=$(echo "$CONV_RESPONSE" | python3 -c "import sys, json; print(json.load(sys.stdin)['id'])")
echo -e "${GREEN}✓ Conversación creada: $CONV_ID${NC}"
echo ""

# Array de mensajes de prueba
MESSAGES=(
  "Hola, ¿cómo estás?"
  "¿Cuál es tu nombre?"
  "¿Qué puedes hacer?"
)

# Enviar mensajes
for i in "${!MESSAGES[@]}"; do
  MSG="${MESSAGES[$i]}"
  echo -e "${BLUE}$(($i + 2)). Enviando: \"$MSG\"${NC}"
  
  RESPONSE=$(curl -s -X POST "$API_URL/api/conversations/$CONV_ID/messages/" \
    -H "Content-Type: application/json" \
    -d "{\"user_message\": \"$MSG\"}")
  
  # Extraer datos
  ASSISTANT_RESP=$(echo "$RESPONSE" | python3 -c "import sys, json; data=json.load(sys.stdin); print(data.get('assistant_response', 'ERROR'))" 2>/dev/null || echo "ERROR")
  TIME_MS=$(echo "$RESPONSE" | python3 -c "import sys, json; data=json.load(sys.stdin); print(int(data.get('response_time_ms', 0)))" 2>/dev/null || echo "0")
  
  echo -e "${GREEN}✓ Respuesta (${TIME_MS}ms):${NC}"
  echo "$ASSISTANT_RESP" | head -c 200
  echo "..."
  echo ""
done

echo -e "${GREEN}=========================================="
echo "✓ TODAS LAS PRUEBAS COMPLETADAS"
echo "==========================================${NC}"
