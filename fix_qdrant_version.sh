#!/bin/bash

echo "=========================================="
echo "  Fixing Qdrant Version Compatibility"
echo "=========================================="
echo ""

# Step 1: Restart Qdrant with latest version
echo "Step 1: Restarting Qdrant..."
docker compose down qdrant
docker compose up -d qdrant

echo ""
echo "Waiting for Qdrant to start..."
sleep 3

# Check if running
if curl -s http://localhost:6333/healthz > /dev/null 2>&1; then
    VERSION=$(curl -s http://localhost:6333/ | grep -oP '"version":"\K[^"]+')
    echo "✓ Qdrant running (version: $VERSION)"
else
    echo "❌ Qdrant failed to start"
    exit 1
fi

echo ""

# Step 2: Upgrade qdrant-client
echo "Step 2: Upgrading qdrant-client to match..."
pip install --upgrade 'qdrant-client>=1.12.0,<2.0.0'

if [ $? -eq 0 ]; then
    echo "✓ qdrant-client upgraded"
else
    echo "❌ Failed to upgrade qdrant-client"
    exit 1
fi

echo ""
echo "=========================================="
echo "✅ Qdrant version compatibility fixed!"
echo "=========================================="
echo ""
echo "You can now run:"
echo "  python scripts/index_products_to_qdrant.py"
echo ""
