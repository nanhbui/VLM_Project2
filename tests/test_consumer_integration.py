"""Integration test for the consumer service.

This script pushes mock detection messages to Redis queue to test the consumer.
"""

import base64
import json
import sys
from pathlib import Path
from datetime import datetime
from io import BytesIO
import time

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import redis
from PIL import Image

from shared.schemas import DetectedObject, QueueMessage, BoundingBox
from shared.config import get_config


def create_mock_image_base64() -> str:
    """Create a simple mock image and encode to base64.

    Returns:
        Base64-encoded image string
    """
    # Create a simple colored rectangle
    img = Image.new("RGB", (200, 300), color=(73, 109, 137))

    # Convert to base64
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    img_bytes = buffer.getvalue()
    img_base64 = base64.b64encode(img_bytes).decode("utf-8")

    return img_base64


def create_mock_detection(track_id: int, class_name: str = "bottle") -> DetectedObject:
    """Create a mock DetectedObject.

    Args:
        track_id: Tracking ID
        class_name: Object class name

    Returns:
        DetectedObject instance
    """
    return DetectedObject(
        track_id=track_id,
        class_name=class_name,
        confidence=0.85 + (track_id % 10) * 0.01,  # Vary confidence slightly
        bbox=BoundingBox(
            x1=0.2 + (track_id % 5) * 0.05,
            y1=0.3,
            x2=0.4 + (track_id % 5) * 0.05,
            y2=0.7
        ),
        timestamp=datetime.utcnow(),
        image_base64=create_mock_image_base64(),
        frame_id=1000 + track_id * 10,
        velocity=(0.01, -0.005) if track_id % 2 == 0 else None,
        dwell_time=2.5 + (track_id % 5) * 0.5
    )


def push_mock_messages(num_messages: int = 5, delay: float = 0) -> None:
    """Push mock detection messages to Redis queue.

    Args:
        num_messages: Number of messages to push
        delay: Delay between messages in seconds
    """
    config = get_config()

    # Connect to Redis
    client = redis.Redis(
        host=config.redis.host,
        port=config.redis.port,
        db=config.redis.db,
        password=config.redis.password,
        decode_responses=True
    )

    print(f"Connected to Redis at {config.redis.host}:{config.redis.port}")
    print(f"Pushing {num_messages} mock messages to queue: {config.redis.queue_name}\n")

    object_classes = ["bottle", "can", "box", "cup", "bag"]

    for i in range(num_messages):
        # Create mock detection
        class_name = object_classes[i % len(object_classes)]
        detection = create_mock_detection(track_id=100 + i, class_name=class_name)

        # Wrap in QueueMessage
        queue_msg = QueueMessage(
            message_id=f"test-msg-{i+1}",
            message_type="detection",
            timestamp=datetime.utcnow(),
            payload=detection.model_dump(),
            priority=5
        )

        # Push to Redis
        message_json = queue_msg.model_dump_json()
        client.rpush(config.redis.queue_name, message_json)

        print(f"✓ Pushed message {i+1}/{num_messages}: {class_name} (track_id={detection.track_id})")

        if delay > 0 and i < num_messages - 1:
            time.sleep(delay)

    # Show queue length
    queue_len = client.llen(config.redis.queue_name)
    print(f"\n✓ Queue length: {queue_len} messages")
    print(f"✓ Ready for consumer to process!\n")

    client.close()


def clear_queue() -> None:
    """Clear all messages from the Redis queue."""
    config = get_config()

    client = redis.Redis(
        host=config.redis.host,
        port=config.redis.port,
        db=config.redis.db,
        password=config.redis.password
    )

    queue_name = config.redis.queue_name
    length = client.llen(queue_name)

    if length > 0:
        client.delete(queue_name)
        print(f"✓ Cleared {length} messages from queue: {queue_name}")
    else:
        print(f"Queue is already empty: {queue_name}")

    client.close()


def show_queue_status() -> None:
    """Show current queue status."""
    config = get_config()

    client = redis.Redis(
        host=config.redis.host,
        port=config.redis.port,
        db=config.redis.db,
        password=config.redis.password
    )

    queue_name = config.redis.queue_name
    length = client.llen(queue_name)

    print(f"Queue: {queue_name}")
    print(f"Length: {length} messages")

    if length > 0:
        # Peek at first message
        first_msg = client.lindex(queue_name, 0)
        print(f"\nFirst message preview:")
        print(f"  {first_msg[:200]}...")

    client.close()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Test utility for Consumer service")
    parser.add_argument(
        "command",
        choices=["push", "clear", "status"],
        help="Command to execute"
    )
    parser.add_argument(
        "-n", "--num",
        type=int,
        default=5,
        help="Number of messages to push (for 'push' command)"
    )
    parser.add_argument(
        "-d", "--delay",
        type=float,
        default=0,
        help="Delay between messages in seconds (for 'push' command)"
    )

    args = parser.parse_args()

    if args.command == "push":
        push_mock_messages(num_messages=args.num, delay=args.delay)
    elif args.command == "clear":
        clear_queue()
    elif args.command == "status":
        show_queue_status()
