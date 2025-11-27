#!/bin/bash

# Quickstart script for Consumer Service testing

set -e

echo "=========================================="
echo "  Consumer Service - Quickstart"
echo "=========================================="
echo ""

# Check if .env exists
if [ ! -f .env ]; then
    echo "⚠️  .env file not found. Creating from template..."
    cp .env.example .env
    echo "✓ Created .env file"
    echo "  Note: Using default mock mode (no API key required)"
    echo ""
fi

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "❌ Docker is not running. Please start Docker first."
    exit 1
fi

# Start infrastructure
echo "🚀 Starting Redis and Qdrant..."
docker compose up -d

echo ""
echo "⏳ Waiting for services to be ready..."
sleep 3

# Check Redis
echo -n "  Checking Redis... "
if docker compose exec -T redis redis-cli ping > /dev/null 2>&1; then
    echo "✓"
else
    echo "❌ Redis not ready"
    exit 1
fi

# Check Qdrant
echo -n "  Checking Qdrant... "
if curl -s http://localhost:6333/healthz > /dev/null 2>&1; then
    echo "✓"
else
    echo "❌ Qdrant not ready"
    exit 1
fi

echo ""
echo "✓ Infrastructure ready!"
echo ""

# Ask user what to do
echo "What would you like to do?"
echo "  1) Start Consumer Worker (in foreground)"
echo "  2) Push test messages to queue"
echo "  3) Check queue status"
echo "  4) Clear queue"
echo "  5) Exit"
echo ""

read -p "Enter choice [1-5]: " choice

case $choice in
    1)
        echo ""
        echo "🚀 Starting Consumer Worker..."
        echo "   Press Ctrl+C to stop"
        echo ""
        python -m consumer.main
        ;;
    2)
        echo ""
        read -p "How many messages? [default: 5]: " num
        num=${num:-5}
        python tests/test_consumer_integration.py push -n $num
        echo ""
        echo "✓ Messages pushed! Run option 1 to start consumer."
        ;;
    3)
        echo ""
        python tests/test_consumer_integration.py status
        ;;
    4)
        echo ""
        python tests/test_consumer_integration.py clear
        ;;
    5)
        echo "Exiting..."
        exit 0
        ;;
    *)
        echo "Invalid choice"
        exit 1
        ;;
esac

echo ""
echo "=========================================="
echo "  Done!"
echo "=========================================="
