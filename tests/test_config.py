"""Test configuration loading from .env file."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from shared.config import get_config


def test_config_loading():
    """Test that configuration loads successfully from .env file."""
    print("Testing configuration loading...\n")

    try:
        config = get_config()

        print("✓ Configuration loaded successfully!\n")

        # Display key settings
        print("=" * 60)
        print("CONFIGURATION SUMMARY")
        print("=" * 60)

        print(f"\n📋 Application:")
        print(f"   Name: {config.app_name}")
        print(f"   Environment: {config.environment}")
        print(f"   Debug: {config.debug}")
        print(f"   Log Level: {config.log_level}")

        print(f"\n🔴 Redis:")
        print(f"   Host: {config.redis.host}")
        print(f"   Port: {config.redis.port}")
        print(f"   Queue: {config.redis.queue_name}")
        print(f"   URL: {config.redis.url}")

        print(f"\n🔵 Qdrant:")
        print(f"   Host: {config.qdrant.host}")
        print(f"   Port: {config.qdrant.port}")
        print(f"   Collection: {config.qdrant.collection_name}")
        print(f"   URL: {config.qdrant.url}")

        print(f"\n🤖 Models:")
        print(f"   YOLO Path: {config.model.yolo_model_path}")
        print(f"   YOLO Device: {config.model.yolo_device}")
        print(f"   CLIP Model: {config.model.clip_model_name}")
        print(f"   CLIP Device: {config.model.clip_device}")

        print(f"\n📹 Video:")
        print(f"   Source Type: {config.video.source_type}")
        print(f"   Source URI: {config.video.source_uri}")
        print(f"   Resolution: {config.video.frame_width}x{config.video.frame_height}")
        print(f"   FPS: {config.video.fps}")

        print(f"\n🧠 LLM:")
        print(f"   Provider: {config.llm.provider}")
        print(f"   Model: {config.llm.model_name}")
        print(f"   API Key: {'✓ Set' if config.llm.api_key and config.llm.api_key != 'your-openai-api-key-here' else '✗ Not set (mock mode)'}")
        print(f"   Temperature: {config.llm.temperature}")
        print(f"   Max Tokens: {config.llm.max_tokens}")

        print(f"\n📂 Paths:")
        print(f"   Data Dir: {config.data_dir}")
        print(f"   Product Catalog: {config.product_catalog_dir}")
        print(f"   Output Dir: {config.output_dir}")

        print("\n" + "=" * 60)
        print("✓ All settings loaded successfully!")
        print("=" * 60 + "\n")

        return True

    except Exception as e:
        print(f"\n❌ Configuration loading failed!")
        print(f"   Error: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = test_config_loading()
    sys.exit(0 if success else 1)
