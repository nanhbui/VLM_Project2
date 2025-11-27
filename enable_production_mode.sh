#!/bin/bash

echo "=========================================="
echo "  Enabling Production Mode"
echo "=========================================="
echo ""

# Check if virtual environment is activated
if [ -z "$VIRTUAL_ENV" ]; then
    echo "⚠️  Virtual environment not activated"
    echo "   Please run: source venv/bin/activate"
    echo ""
    read -p "Continue anyway? [y/N]: " continue
    if [ "$continue" != "y" ]; then
        exit 1
    fi
fi

# Step 1: Generate sample products
echo "Step 1: Generating sample product catalog..."
python scripts/generate_sample_products.py

if [ $? -ne 0 ]; then
    echo "❌ Failed to generate products"
    exit 1
fi

echo ""

# Step 2: Check if Qdrant is running
echo "Step 2: Checking if Qdrant is running..."
if ! curl -s http://localhost:6333/healthz > /dev/null 2>&1; then
    echo "❌ Qdrant is not running"
    echo "   Please run: docker compose up -d qdrant"
    exit 1
fi
echo "✓ Qdrant is running"
echo ""

# Step 3: Index products to Qdrant
echo "Step 3: Indexing products to Qdrant with CLIP embeddings..."
echo "   (This will download CLIP model on first run - may take a few minutes)"
python scripts/index_products_to_qdrant.py

if [ $? -ne 0 ]; then
    echo "❌ Failed to index products"
    exit 1
fi

echo ""

# Step 4: Enable production mode in worker
echo "Step 4: Enabling production mode in consumer worker..."

# Check if LLM API key is set
if grep -q "LLM_API_KEY=$" .env 2>/dev/null || ! grep -q "LLM_API_KEY=" .env 2>/dev/null; then
    echo ""
    echo "⚠️  LLM API key not found in .env"
    echo ""
    echo "To use real LLM (GPT-4), add your OpenAI API key to .env:"
    echo "  LLM_API_KEY=sk-your-key-here"
    echo ""
    echo "Or continue with mock LLM (template-based ad copy)"
    read -p "Continue with mock LLM? [y/N]: " continue_mock
    if [ "$continue_mock" != "y" ]; then
        echo ""
        echo "Please add your API key to .env and run this script again"
        exit 1
    fi
    LLM_MODE="mock"
else
    LLM_MODE="production"
    echo "✓ LLM API key found - will use production mode"
fi

echo ""
echo "=========================================="
echo "✅ Production Mode Setup Complete!"
echo "=========================================="
echo ""
echo "Configuration:"
echo "  • Vector Search: PRODUCTION (real CLIP embeddings)"
echo "  • LLM: $LLM_MODE"
echo "  • Products indexed: Check output above"
echo ""
echo "To start the consumer in production mode:"
echo "  python -m consumer.main"
echo ""
echo "To test:"
echo "  python tests/test_consumer_integration.py push -n 3"
echo ""
