"""Redis queue subscriber for consuming detection messages.

This module provides a robust Redis client for consuming messages from the queue,
with connection pooling, error handling, and automatic retries.
"""

import json
import logging
from typing import Optional, Callable, Any
from datetime import datetime

import redis
from redis.connection import ConnectionPool
from redis.exceptions import RedisError, ConnectionError, TimeoutError
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from shared.schemas import QueueMessage, DetectedObject
from shared.config import get_config

logger = logging.getLogger(__name__)


class RedisSubscriber:
    """Redis queue subscriber with connection pooling and error handling.

    This class manages the connection to Redis and provides methods to
    consume messages from the detection queue with blocking and non-blocking modes.
    """

    def __init__(self, config: Optional[Any] = None):
        """Initialize the Redis subscriber.

        Args:
            config: Configuration object (defaults to global config)
        """
        self.config = config or get_config()
        self.redis_config = self.config.redis

        # Create connection pool
        self.pool = ConnectionPool(
            host=self.redis_config.host,
            port=self.redis_config.port,
            db=self.redis_config.db,
            password=self.redis_config.password,
            max_connections=self.redis_config.max_connections,
            socket_timeout=35,
            socket_connect_timeout=self.redis_config.socket_connect_timeout,
            decode_responses=True,  # Automatically decode bytes to str
        )

        self.client: Optional[redis.Redis] = None
        self.queue_name = self.redis_config.queue_name
        self._connected = False

        logger.info(f"Redis subscriber initialized for queue: {self.queue_name}")

    @retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type((ConnectionError, TimeoutError)),
        reraise=True
    )
    def connect(self) -> None:
        """Connect to Redis with automatic retry on connection failures.

        Raises:
            ConnectionError: If connection fails after retries
        """
        try:
            self.client = redis.Redis(connection_pool=self.pool)
            # Test connection
            self.client.ping()
            self._connected = True
            logger.info(f"✓ Connected to Redis at {self.redis_config.host}:{self.redis_config.port}")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            self._connected = False
            raise ConnectionError(f"Redis connection failed: {e}")

    def disconnect(self) -> None:
        """Disconnect from Redis and clean up resources."""
        if self.client:
            try:
                self.client.close()
                logger.info("Redis connection closed")
            except Exception as e:
                logger.warning(f"Error closing Redis connection: {e}")
            finally:
                self._connected = False
                self.client = None

    def is_connected(self) -> bool:
        """Check if connected to Redis.

        Returns:
            True if connected, False otherwise
        """
        if not self._connected or not self.client:
            return False

        try:
            self.client.ping()
            return True
        except RedisError:
            self._connected = False
            return False

    def ensure_connected(self) -> None:
        """Ensure Redis connection is active, reconnect if necessary.

        Raises:
            ConnectionError: If reconnection fails
        """
        if not self.is_connected():
            logger.warning("Redis connection lost, attempting to reconnect...")
            self.connect()

    def pop_message(self, timeout: int = 0) -> Optional[tuple[str, str]]:
        """Pop a message from the queue (blocking or non-blocking).

        Args:
            timeout: Timeout in seconds. 0 = non-blocking, >0 = blocking with timeout

        Returns:
            Tuple of (queue_name, message_data) or None if queue is empty

        Raises:
            RedisError: If Redis operation fails
        """
        self.ensure_connected()

        try:
            if timeout > 0:
                # Blocking pop with timeout
                result = self.client.blpop(self.queue_name, timeout=timeout)
            else:
                # Non-blocking pop
                message = self.client.lpop(self.queue_name)
                if message:
                    result = (self.queue_name, message)
                else:
                    result = None

            if result:
                queue_name, message_data = result
                logger.debug(f"Message popped from {queue_name}: {len(message_data)} bytes")
                return result

            return None

        except RedisError as e:
            logger.error(f"Redis pop operation failed: {e}")
            raise

    def parse_message(self, message_data: str) -> Optional[DetectedObject]:
        """Parse raw message data into DetectedObject.

        Args:
            message_data: Raw JSON message string

        Returns:
            DetectedObject instance or None if parsing fails
        """
        try:
            # Parse JSON
            data = json.loads(message_data)

            # Check if it's a QueueMessage envelope
            if "payload" in data and "message_type" in data:
                # Extract payload from QueueMessage
                queue_msg = QueueMessage(**data)
                logger.debug(f"QueueMessage parsed: type={queue_msg.message_type}, id={queue_msg.message_id}")
                payload = queue_msg.payload
            else:
                # Direct DetectedObject
                payload = data

            # Parse DetectedObject
            detected_obj = DetectedObject(**payload)
            logger.debug(f"DetectedObject parsed: track_id={detected_obj.track_id}, class={detected_obj.class_name}")
            return detected_obj

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON message: {e}")
            logger.debug(f"Raw message: {message_data[:200]}...")
            return None
        except Exception as e:
            logger.error(f"Failed to parse message into DetectedObject: {e}")
            logger.debug(f"Message data: {message_data[:200]}...")
            return None

    def consume_blocking(
        self,
        callback: Callable[[DetectedObject], None],
        timeout: int = 30
    ) -> None:
        """Consume messages in blocking mode with callback.

        This method blocks and waits for messages, invoking the callback
        for each received message. Runs indefinitely until interrupted.

        Args:
            callback: Function to call with each DetectedObject
            timeout: Blocking timeout in seconds per iteration

        Raises:
            KeyboardInterrupt: When user interrupts (Ctrl+C)
        """
        logger.info(f"Starting blocking consumer (timeout={timeout}s)...")
        self.ensure_connected()

        try:
            while True:
                try:
                    # Pop message with blocking
                    result = self.pop_message(timeout=timeout)

                    if result:
                        queue_name, message_data = result

                        # Parse message
                        detected_obj = self.parse_message(message_data)

                        if detected_obj:
                            # Invoke callback
                            try:
                                callback(detected_obj)
                            except Exception as e:
                                logger.error(f"Callback failed for message: {e}")
                        else:
                            logger.warning("Skipping unparseable message")
                    else:
                        # Timeout, no message received
                        logger.debug(f"No message received within {timeout}s timeout")

                except RedisError as e:
                    logger.error(f"Redis error during consume: {e}")
                    # Attempt to reconnect
                    self.connect()

        except KeyboardInterrupt:
            logger.info("Consumer interrupted by user")
            raise

    def consume_batch(self, batch_size: int = 10, timeout: int = 1) -> list[DetectedObject]:
        """Consume multiple messages in a batch.

        Args:
            batch_size: Maximum number of messages to consume
            timeout: Timeout for the first message (subsequent are non-blocking)

        Returns:
            List of DetectedObject instances
        """
        self.ensure_connected()
        messages = []

        try:
            # First message with blocking
            result = self.pop_message(timeout=timeout)
            if result:
                _, message_data = result
                detected_obj = self.parse_message(message_data)
                if detected_obj:
                    messages.append(detected_obj)

            # Remaining messages non-blocking
            for _ in range(batch_size - 1):
                result = self.pop_message(timeout=0)
                if not result:
                    break

                _, message_data = result
                detected_obj = self.parse_message(message_data)
                if detected_obj:
                    messages.append(detected_obj)

            logger.info(f"Batch consumed: {len(messages)} messages")
            return messages

        except RedisError as e:
            logger.error(f"Redis error during batch consume: {e}")
            return messages

    def get_queue_length(self) -> int:
        """Get the current length of the queue.

        Returns:
            Number of messages in queue

        Raises:
            RedisError: If Redis operation fails
        """
        self.ensure_connected()
        try:
            length = self.client.llen(self.queue_name)
            return length
        except RedisError as e:
            logger.error(f"Failed to get queue length: {e}")
            raise

    def peek_message(self) -> Optional[str]:
        """Peek at the next message without removing it.

        Returns:
            Message data or None if queue is empty
        """
        self.ensure_connected()
        try:
            message = self.client.lindex(self.queue_name, 0)
            if message:
                logger.debug(f"Peeked message: {len(message)} bytes")
            return message
        except RedisError as e:
            logger.error(f"Failed to peek message: {e}")
            return None

    def __enter__(self):
        """Context manager entry."""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.disconnect()
        return False
