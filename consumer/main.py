"""Main entry point for the Consumer service.

This module provides the entry point for running the consumer worker
that processes detection messages from the Redis queue.
"""

import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from consumer.worker import main

if __name__ == "__main__":
    main()
