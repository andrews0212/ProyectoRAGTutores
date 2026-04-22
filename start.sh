#!/bin/bash

# Script de inicio rápido para Tutores API

set -e

echo "=========================================="
echo "🚀 INICIANDO TUTORES API"
echo "=========================================="
echo ""

# Colores
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 1. Verificar dependencias
echo -e "${BLUE}1️⃣ Verificando dependencias...${NC}"
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 no encontrado"
    exit 1
fi
if ! command -v docker &> /dev/null; then
    echo "⚠️  Docker no encontrado (necesario para Qdrant)"
fi

# 2. Crear entorno virtual si no existe
echo -e "${BLUE}2️⃣ Configurando entorno virtual...${NC}"
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "✅ Entorno virtual creado"
else
    echo "ℹ️  Entorno virtual ya existe"
fi

# Activar entorno virtual
source venv/bin/activate

# 3. Instalar/actualizar dependencias
echo -e "${BLUE}3️⃣ Instalando dependencias...${NC}"
pip install -q --upgrade pip setuptools wheel
pip install -q -r requirements.txt
echo "✅ Dependencias instaladas"

# 4. Crear archivo .env si no existe
echo -e "${BLUE}4️⃣ Configurando variables de entorno...${NC}"
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo -e "${YELLOW}⚠️  Archivo .env creado. EDITA Y AGREGA TU OPENAI_API_KEY:${NC}"
    echo "   nano .env"
fi

# 5. Verificar Qdrant
echo -e "${BLUE}5️⃣ Iniciando Qdrant...${NC}"
if command -v docker &> /dev/null; then
    if ! docker ps | grep -q qdrant_vector_db; then
        docker compose up -d qdrant
        echo "✅ Qdrant iniciado en background"
        sleep 3
    else
        echo "ℹ️  Qdrant ya está ejecutándose"
    fi
fi

# 6. Migraciones
echo -e "${BLUE}6️⃣ Aplicando migraciones...${NC}"
python manage.py migrate --noinput
echo "✅ Migraciones aplicadas"

# 7. Crear superusuario (opcional)
echo -e "${BLUE}7️⃣ Creando superusuario...${NC}"
if [ "${CREATE_SUPERUSER}" = "true" ]; then
    python manage.py shell << END
from django.contrib.auth.models import User
if not User.objects.filter(username='admin').exists():
    User.objects.create_superuser('admin', 'admin@example.com', 'admin')
    print("✅ Superusuario 'admin' creado (contraseña: admin)")
else:
    print("ℹ️  Superusuario ya existe")
END
fi

# 8. Mostrar información
echo ""
echo -e "${GREEN}=========================================="
echo "✅ TUTORES API LISTO"
echo "==========================================${NC}"
echo ""
echo -e "🌐 API REST: ${BLUE}http://localhost:8000/api/${NC}"
echo -e "🔐 Admin:    ${BLUE}http://localhost:8000/admin/${NC}"
echo -e "📚 Qdrant:   ${BLUE}http://localhost:6333/dashboard/${NC}"
echo ""
echo -e "Iniciar servidor:"
echo -e "  ${YELLOW}python manage.py runserver 0.0.0.0:8000${NC}"
echo ""
echo -e "Ejecutar demo:"
echo -e "  ${YELLOW}python demo.py${NC}"
echo ""
