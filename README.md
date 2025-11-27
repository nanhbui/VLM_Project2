# Real-time Video Analytics & RAG for Retail

A production-ready system for real-time video analytics, object detection, visual search, and AI-powered ad copy generation for retail environments.

## System Architecture

The system follows a **Producer-Consumer** pattern decoupled via Redis:

```
┌─────────────────────────────────────────────────────────────────┐
│                      PRODUCER (The Watcher)                      │
│  GStreamer → YOLOv8 Detection → Object Tracking → Redis Queue   │
└─────────────────────────────────────────────────────────────────┘
                                ↓
                          [Redis Queue]
                                ↓
┌─────────────────────────────────────────────────────────────────┐
│                      CONSUMER (The Worker)                       │
│  Redis Queue → CLIP Embeddings → Qdrant Search → LangGraph+LLM  │
└─────────────────────────────────────────────────────────────────┘
```

### Components

- **Producer (Watcher)**: Captures video via GStreamer, detects and tracks objects using YOLOv8, crops detected objects, and pushes metadata with base64-encoded images to Redis.
- **Consumer (Worker)**: Listens to Redis queue, performs visual search using CLIP embeddings and Qdrant vector DB, orchestrates information synthesis via LangGraph, and generates ad copy using LLM.

## Tech Stack

- **Language**: Python 3.10+
- **Vision**: Ultralytics (YOLOv8), Sentence-Transformers (CLIP), OpenCV (headless)
- **Orchestration**: LangChain, LangGraph
- **Infrastructure**: Docker Compose, Redis (queue & caching), Qdrant (vector DB)
- **Validation**: Pydantic (data schemas)

## Project Structure

```
retail-video-analytics/
├── docker-compose.yml          # Redis & Qdrant services
├── .env.example                # Environment variables template
├── requirements.txt            # Python dependencies
│
├── shared/                     # Shared modules
│   ├── config.py              # Configuration management
│   ├── schemas.py             # Pydantic data models
│   └── utils.py               # Shared utilities
│
├── producer/                   # Producer service
│   ├── main.py                # Entry point
│   ├── video_capture.py       # GStreamer video capture
│   ├── detector.py            # YOLOv8 detection
│   ├── tracker.py             # Object tracking
│   └── queue_publisher.py     # Redis publisher
│
├── consumer/                   # Consumer service
│   ├── main.py                # Entry point
│   ├── queue_subscriber.py    # Redis subscriber
│   ├── visual_search.py       # CLIP + Qdrant search
│   ├── embeddings.py          # CLIP embeddings
│   └── langgraph_agent.py     # LangGraph orchestration
│
├── models/                     # Model weights
├── data/
│   ├── product_catalog/       # Product images
│   └── outputs/               # Generated outputs
│
└── tests/                      # Unit tests
```

## Setup

### 1. System Dependencies

Install GStreamer (required for video capture):

**Ubuntu/Debian:**
```bash
sudo apt-get update
sudo apt-get install -y \
    python3-gst-1.0 \
    gstreamer1.0-tools \
    gstreamer1.0-plugins-base \
    gstreamer1.0-plugins-good \
    gstreamer1.0-plugins-bad \
    gstreamer1.0-libav
```

**macOS:**
```bash
brew install gstreamer gst-plugins-base gst-plugins-good gst-plugins-bad gst-python
```

### 2. Python Environment

```bash
# Create virtual environment
python3.10 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Configuration

```bash
# Copy environment template
cp .env.example .env

# Edit .env with your settings
# IMPORTANT: Set your LLM_API_KEY
nano .env
```

### 4. Start Infrastructure

```bash
# Start Redis and Qdrant
docker-compose up -d

# Verify services are running
docker-compose ps
```

### 5. Download Models

```bash
# YOLOv8 will auto-download on first run
# To pre-download:
python -c "from ultralytics import YOLO; YOLO('yolov8n.pt')"

# CLIP model will auto-download on first run
```

## Usage

### Running the Producer

```bash
# Start the producer (video capture + detection)
python -m producer.main
```

**Note**: Producer implementation is pending. See planned architecture in [producer/](producer/) directory.

### Running the Consumer

```bash
# Start the consumer (visual search + LLM)
python -m consumer.main
```

**See detailed consumer documentation**: [CONSUMER_GUIDE.md](CONSUMER_GUIDE.md)

### Testing the Consumer

```bash
# Terminal 1: Start consumer
python -m consumer.main

# Terminal 2: Push test messages
python tests/test_consumer_integration.py push -n 5
```

### Configuration Options

Key environment variables:

- `VIDEO_SOURCE_TYPE`: `camera`, `file`, or `rtsp`
- `VIDEO_SOURCE_URI`: Camera index (0), file path, or RTSP URL
- `MODEL_YOLO_DEVICE`: `cpu`, `cuda`, or `mps`
- `LLM_API_KEY`: Your OpenAI/Anthropic API key
- `REDIS_QUEUE_NAME`: Queue name for detection messages
- `QDRANT_COLLECTION_NAME`: Vector collection name

## Development

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=. --cov-report=html
```

### Code Quality

```bash
# Format code
black .

# Lint
ruff check .

# Type checking
mypy shared/ producer/ consumer/
```

## Data Schemas

### DetectedObject

```python
{
    "track_id": 42,
    "class_name": "bottle",
    "confidence": 0.92,
    "bbox": {"x1": 0.25, "y1": 0.30, "x2": 0.35, "y2": 0.65},
    "timestamp": "2025-01-15T10:30:45.123456",
    "image_base64": "iVBORw0KGgoAAAANSUhEUgAAAAUA...",
    "frame_id": 1234
}
```

### ProductInfo

```python
{
    "sku": "PROD-12345",
    "name": "Premium Mineral Water",
    "description": "Refreshing natural mineral water...",
    "price": 2.99,
    "currency": "USD",
    "category": "Beverages",
    "similarity_score": 0.87
}
```

## Architecture Decisions

### Why Redis?

- Fast, in-memory queue for real-time processing
- Pub/Sub capabilities for multiple consumers
- Built-in TTL for message expiration
- Persistence options for reliability

### Why Qdrant?

- Purpose-built for vector similarity search
- Efficient filtering and metadata storage
- REST and gRPC APIs
- Easy Docker deployment

### Why Pydantic?

- Runtime validation of data schemas
- Type safety across service boundaries
- Auto-generated JSON schemas
- Settings management from environment variables

## License

MIT

## Contributing

Contributions welcome! Please ensure:
- All code is fully typed
- Tests pass and coverage is maintained
- Code is formatted with Black
- Pydantic models are used for all data exchange
