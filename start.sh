#!/bin/bash
# =============================================================================
# ULVS Startup Script
# =============================================================================
# Quick start script for ULVS - Universal Local Verification Station

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "🚀 Starting ULVS - Universal Local Verification Station"
echo "======================================================="

# Check for .env file
if [ ! -f .env ]; then
    echo "📝 Creating .env from .env.example..."
    cp .env.example .env
fi

# Start services
echo "🐳 Starting Docker services..."
docker-compose up -d

# Wait for services to be healthy
echo "⏳ Waiting for services to start..."
sleep 10

# Check Ollama
echo "🔍 Checking Ollama status..."
if docker exec ulvs-ollama curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "✅ Ollama is running"
    
    # Check if model exists
    if ! docker exec ulvs-ollama ollama list | grep -q "prometheus2"; then
        echo "📦 Creating prometheus2 model (this may take a while)..."
        docker exec ulvs-ollama ollama create prometheus2 -f /modelfiles/Prometheus2.modelfile 2>/dev/null || \
        docker exec ulvs-ollama ollama pull llama2:7b && \
        echo "⚠️  Using llama2:7b as fallback. Update OLLAMA_MODEL in .env"
    fi
else
    echo "⚠️  Ollama not ready yet. Check: docker logs ulvs-ollama"
fi

# Check ULVS API
echo "🔍 Checking ULVS API..."
sleep 5
if curl -s http://localhost:8000/health > /dev/null 2>&1; then
    echo "✅ ULVS API is running"
else
    echo "⚠️  ULVS API not ready yet. Check: docker logs ulvs-api"
fi

echo ""
echo "======================================================="
echo "🎉 ULVS is starting up!"
echo ""
echo "📡 API:        http://localhost:8000"
echo "📖 API Docs:   http://localhost:8000/docs"
echo "📊 Grafana:    http://localhost:3001 (admin/ulvs_admin)"
echo "🔍 Opik:       http://localhost:3000"
echo "📈 Prometheus: http://localhost:9090"
echo "📋 Kibana:     http://localhost:5601"
echo ""
echo "Test with:"
echo "  curl http://localhost:8000/health"
echo ""
echo "Verify an output:"
echo '  curl -X POST http://localhost:8000/v1/verify \'
echo '    -H "Content-Type: application/json" \'
echo '    -d '"'"'{"input": "test", "actual_output": "response"}'"'"
echo ""
