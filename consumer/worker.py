import logging
import sys
import signal
from typing import Optional
from datetime import datetime

from loguru import logger as loguru_logger

from shared.schemas import DetectedObject, ProductInfo
from shared.config import get_config
from consumer.queue_subscriber import RedisSubscriber
from consumer.vector_search import VectorSearchEngine
from consumer.graph_agent import AdCopyGenerator

# Configure loguru
loguru_logger.remove()  # Remove default handler
loguru_logger.add(
    sys.stderr,
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
    level="INFO",
    colorize=True
)


class ConsumerWorker:
    """Main consumer worker for processing detection messages.

    This worker runs an infinite loop that:
    1. Consumes detection messages from Redis queue
    2. Performs visual search to find matching products
    3. Generates ad copy using LangGraph + LLM
    4. Outputs results to console
    """

    def __init__(self, llm_mock_mode: bool = True, search_mock_mode: bool = True):
        """Initialize the consumer worker.

        Args:
            llm_mock_mode: If True, use mock LLM (no API calls)
            search_mock_mode: If True, use mock visual search (no CLIP)
        """
        self.llm_mock_mode = llm_mock_mode
        self.search_mock_mode = search_mock_mode
        self.config = get_config()
        self.running = False

        # Initialize components
        loguru_logger.info("Initializing Consumer Worker...")

        self.subscriber = RedisSubscriber()
        self.search_engine = VectorSearchEngine(mock_mode=search_mock_mode)
        self.ad_generator = AdCopyGenerator(mock_mode=llm_mock_mode)

        # Statistics
        self.stats = {
            "messages_processed": 0,
            "products_found": 0,
            "products_not_found": 0,
            "errors": 0,
            "start_time": None
        }

        loguru_logger.success("✓ Consumer Worker initialized")

    def _setup_signal_handlers(self) -> None:
        """Setup signal handlers for graceful shutdown."""
        def signal_handler(signum, frame):
            loguru_logger.warning(f"Received signal {signum}, shutting down gracefully...")
            self.stop()

        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)

    def _process_detection(self, detected_obj: DetectedObject) -> None:
        """Process a single detection message.

        Args:
            detected_obj: Detected object from the queue
        """
        try:
            loguru_logger.info("=" * 80)
            loguru_logger.info(f"Processing Detection #{self.stats['messages_processed'] + 1}")
            loguru_logger.info("=" * 80)

            # Log detection details
            loguru_logger.info(
                f"📦 Detected: {detected_obj.class_name} "
                f"(Track ID: {detected_obj.track_id}, "
                f"Confidence: {detected_obj.confidence:.2%}, "
                f"Frame: {detected_obj.frame_id})"
            )

            # Step 1: Visual Search
            loguru_logger.info("🔍 Performing visual search...")
            product_info = self.search_engine.search_product(
                image_base64=detected_obj.image_base64,
                limit=self.config.qdrant.search_limit,
                score_threshold=self.config.qdrant.similarity_threshold
            )

            if not product_info:
                loguru_logger.warning("⚠️  No matching product found")
                self.stats["products_not_found"] += 1
                loguru_logger.info("=" * 80 + "\n")
                return

            self.stats["products_found"] += 1

            # Log product match
            loguru_logger.success(
                f"✓ Product Match: {product_info.name} "
                f"(SKU: {product_info.sku}, "
                f"Similarity: {product_info.similarity_score:.2%})"
            )
            loguru_logger.info(f"  Category: {product_info.category}")
            loguru_logger.info(f"  Brand: {product_info.brand}")
            loguru_logger.info(f"  Price: {product_info.format_price()}")

            # Step 2: Generate Ad Copy
            loguru_logger.info("✍️  Generating ad copy...")
            result = self.ad_generator.generate(
                product_info=product_info,
                detected_object_class=detected_obj.class_name
            )

            # Display results
            if result.get("error"):
                loguru_logger.error(f"❌ Ad generation error: {result['error']}")
                self.stats["errors"] += 1
            elif result.get("ad_copy"):
                loguru_logger.success("✓ Ad copy generated successfully!")
                loguru_logger.info("\n" + "─" * 80)
                loguru_logger.info("📢 GENERATED AD COPY:")
                loguru_logger.info("─" * 80)
                # Print ad copy with indentation
                for line in result["ad_copy"].split("\n"):
                    loguru_logger.info(f"  {line}")
                loguru_logger.info("─" * 80 + "\n")

                # Show processing history (debug)
                if self.config.debug:
                    loguru_logger.debug("Processing History:")
                    for step in result.get("history", []):
                        loguru_logger.debug(f"  {step}")

            loguru_logger.info("=" * 80 + "\n")

        except Exception as e:
            loguru_logger.error(f"❌ Error processing detection: {e}")
            loguru_logger.exception("Stack trace:")
            self.stats["errors"] += 1

        finally:
            self.stats["messages_processed"] += 1

    def _print_statistics(self) -> None:
        """Print worker statistics."""
        if not self.stats["start_time"]:
            return

        duration = (datetime.utcnow() - self.stats["start_time"]).total_seconds()

        loguru_logger.info("\n" + "=" * 80)
        loguru_logger.info("📊 WORKER STATISTICS")
        loguru_logger.info("=" * 80)
        loguru_logger.info(f"  Runtime: {duration:.1f}s")
        loguru_logger.info(f"  Messages Processed: {self.stats['messages_processed']}")
        loguru_logger.info(f"  Products Found: {self.stats['products_found']}")
        loguru_logger.info(f"  Products Not Found: {self.stats['products_not_found']}")
        loguru_logger.info(f"  Errors: {self.stats['errors']}")

        if self.stats['messages_processed'] > 0:
            success_rate = (self.stats['products_found'] / self.stats['messages_processed']) * 100
            loguru_logger.info(f"  Success Rate: {success_rate:.1f}%")

        if duration > 0:
            throughput = self.stats['messages_processed'] / duration
            loguru_logger.info(f"  Throughput: {throughput:.2f} msg/s")

        loguru_logger.info("=" * 80 + "\n")

    def start(self, blocking_timeout: int = 30) -> None:
        """Start the consumer worker event loop.

        Args:
            blocking_timeout: Redis BLPOP timeout in seconds
        """
        self.running = True
        self.stats["start_time"] = datetime.utcnow()

        # Setup signal handlers
        self._setup_signal_handlers()

        loguru_logger.info("\n" + "🚀 " * 20)
        loguru_logger.success("🚀 CONSUMER WORKER STARTING")
        loguru_logger.info("🚀 " * 20 + "\n")

        loguru_logger.info(f"Configuration:")
        loguru_logger.info(f"  Environment: {self.config.environment}")
        loguru_logger.info(f"  LLM Mock Mode: {self.llm_mock_mode}")
        loguru_logger.info(f"  Search Mock Mode: {self.search_mock_mode}")
        loguru_logger.info(f"  Redis Queue: {self.config.redis.queue_name}")
        loguru_logger.info(f"  Blocking Timeout: {blocking_timeout}s")
        loguru_logger.info(f"  Log Level: {self.config.log_level}")
        loguru_logger.info("")

        # Connect to Redis
        try:
            self.subscriber.connect()
        except Exception as e:
            loguru_logger.error(f"❌ Failed to connect to Redis: {e}")
            return

        loguru_logger.success("✓ Listening for detection messages...")
        loguru_logger.info("  Press Ctrl+C to stop\n")

        # Main event loop
        try:
            while self.running:
                try:
                    # Pop message from queue (blocking)
                    result = self.subscriber.pop_message(timeout=blocking_timeout)

                    if result:
                        queue_name, message_data = result

                        # Parse message
                        detected_obj = self.subscriber.parse_message(message_data)

                        if detected_obj:
                            # Process detection
                            self._process_detection(detected_obj)
                        else:
                            loguru_logger.warning("⚠️  Failed to parse message, skipping")
                            self.stats["errors"] += 1
                    else:
                        # Timeout, no message received
                        loguru_logger.debug(f"⏱️  No message within {blocking_timeout}s, waiting...")

                except KeyboardInterrupt:
                    loguru_logger.warning("\n⚠️  Interrupted by user")
                    break
                except Exception as e:
                    loguru_logger.error(f"❌ Error in main loop: {e}")
                    loguru_logger.exception("Stack trace:")
                    self.stats["errors"] += 1

                    # Attempt to reconnect to Redis
                    try:
                        self.subscriber.ensure_connected()
                    except Exception as reconnect_error:
                        loguru_logger.error(f"❌ Failed to reconnect: {reconnect_error}")
                        break

        finally:
            self.stop()

    def stop(self) -> None:
        """Stop the consumer worker and cleanup resources."""
        if not self.running:
            return

        self.running = False

        loguru_logger.info("\n" + "🛑 " * 20)
        loguru_logger.warning("🛑 CONSUMER WORKER STOPPING")
        loguru_logger.info("🛑 " * 20 + "\n")

        # Print statistics
        self._print_statistics()

        # Cleanup
        loguru_logger.info("Cleaning up resources...")

        try:
            self.subscriber.disconnect()
            loguru_logger.success("✓ Redis disconnected")
        except Exception as e:
            loguru_logger.warning(f"⚠️  Error disconnecting Redis: {e}")

        try:
            self.search_engine.close()
            loguru_logger.success("✓ Search engine closed")
        except Exception as e:
            loguru_logger.warning(f"⚠️  Error closing search engine: {e}")

        loguru_logger.success("\n✓ Consumer Worker stopped gracefully\n")


def main():
    """Main entry point for the consumer worker."""
    # Load configuration
    config = get_config()

    # Set log level
    loguru_logger.remove()
    loguru_logger.add(
        sys.stderr,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        level=config.log_level,
        colorize=True
    )

    # Determine mock mode (use mock if no API key configured)
    llm_mock_mode = True
    try:
        if config.llm.api_key and config.llm.api_key != "your-openai-api-key-here":
            llm_mock_mode = False
            loguru_logger.info("LLM API key detected, LLM will use PRODUCTION mode")
        else:
            loguru_logger.warning("No LLM API key configured, LLM will use MOCK mode")
    except Exception:
        loguru_logger.warning("LLM configuration incomplete, LLM will use MOCK mode")

    # Determine vector search mode
    # Check if Qdrant has products indexed
    search_mock_mode = True
    try:
        from qdrant_client import QdrantClient
        qdrant_client = QdrantClient(url=f"http://{config.qdrant.host}:{config.qdrant.port}")
        collection_info = qdrant_client.get_collection(config.qdrant.collection_name)
        if collection_info.points_count > 0:
            search_mock_mode = False
            loguru_logger.info(f"Vector search using PRODUCTION mode ({collection_info.points_count} products indexed)")
        else:
            loguru_logger.warning("Qdrant collection empty - using MOCK mode for vector search")
    except Exception as e:
        loguru_logger.warning(f"Could not connect to Qdrant or collection not found - using MOCK mode: {e}")

    # Create and start worker
    worker = ConsumerWorker(
        llm_mock_mode=llm_mock_mode,
        search_mock_mode=search_mock_mode
    )

    try:
        worker.start(blocking_timeout=5)
    except KeyboardInterrupt:
        loguru_logger.info("Interrupted by user")
    except Exception as e:
        loguru_logger.error(f"Fatal error: {e}")
        loguru_logger.exception("Stack trace:")
        sys.exit(1)


if __name__ == "__main__":
    main()
