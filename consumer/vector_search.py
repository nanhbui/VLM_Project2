"""Visual search module using CLIP embeddings and Qdrant vector database.

This module provides functionality to search for products based on image embeddings.
Currently includes a mock implementation that will be replaced with actual CLIP/Qdrant logic.
"""

import base64
import logging
from typing import Optional, List
from io import BytesIO

from PIL import Image
import numpy as np

from shared.schemas import ProductInfo
from shared.config import get_config

logger = logging.getLogger(__name__)


class VectorSearchEngine:
    """Visual search engine using CLIP embeddings and Qdrant vector database.

    This class handles the encoding of images into embeddings and searching
    for similar products in the vector database.
    """

    def __init__(self, mock_mode: bool = True):
        """Initialize the vector search engine.

        Args:
            mock_mode: If True, return mock results. If False, use actual CLIP/Qdrant.
        """
        self.mock_mode = mock_mode
        self._initialized = False
        self.clip_model = None
        self.qdrant_client = None

        if not mock_mode:
            try:
                from sentence_transformers import SentenceTransformer
                from qdrant_client import QdrantClient

                config = get_config()

                # Initialize CLIP model
                logger.info(f"Loading CLIP model: {config.model.clip_model_name}")
                self.clip_model = SentenceTransformer(
                    config.model.clip_model_name,
                    device=config.model.clip_device
                )
                logger.info(f"✓ CLIP model loaded on {config.model.clip_device}")

                # Initialize Qdrant client
                logger.info(f"Connecting to Qdrant: {config.qdrant.url}")
                self.qdrant_client = QdrantClient(url=config.qdrant.url)

                # Test connection
                collections = self.qdrant_client.get_collections()
                logger.info(f"✓ Qdrant connected ({len(collections.collections)} collections)")

                logger.info("Vector search engine initialized in PRODUCTION mode")
            except Exception as e:
                logger.error(f"Failed to initialize production mode: {e}")
                logger.warning("Falling back to MOCK mode")
                self.mock_mode = True
                self.clip_model = None
                self.qdrant_client = None
        else:
            logger.info("Vector search engine initialized in MOCK mode")

        self._initialized = True

    def _decode_base64_image(self, image_base64: str) -> Image.Image:
        """Decode base64 string to PIL Image.

        Args:
            image_base64: Base64-encoded image string

        Returns:
            PIL Image object

        Raises:
            ValueError: If image decoding fails
        """
        try:
            image_bytes = base64.b64decode(image_base64)
            image = Image.open(BytesIO(image_bytes))
            return image
        except Exception as e:
            logger.error(f"Failed to decode base64 image: {e}")
            raise ValueError(f"Invalid base64 image data: {e}")

    def _encode_image_to_embedding(self, image: Image.Image) -> np.ndarray:
        """Encode PIL Image to CLIP embedding vector.

        Args:
            image: PIL Image object

        Returns:
            Numpy array of shape (vector_size,)
        """
        if self.mock_mode or self.clip_model is None:
            # Return a mock embedding (512-dimensional random vector)
            return np.random.rand(512).astype(np.float32)

        # Production CLIP encoding
        try:
            # Convert to RGB if needed
            if image.mode != "RGB":
                image = image.convert("RGB")

            # Encode with CLIP
            embedding = self.clip_model.encode(image, convert_to_numpy=True)

            # Ensure it's a 1D array
            if len(embedding.shape) > 1:
                embedding = embedding.flatten()

            return embedding.astype(np.float32)

        except Exception as e:
            logger.error(f"CLIP encoding failed: {e}")
            # Fallback to mock
            return np.random.rand(512).astype(np.float32)

    def _search_vector_db(
        self,
        embedding: np.ndarray,
        limit: int = 5,
        score_threshold: float = 0.7
    ) -> List[ProductInfo]:
        """Search Qdrant vector database for similar products.

        Args:
            embedding: Query embedding vector
            limit: Maximum number of results to return
            score_threshold: Minimum similarity score threshold

        Returns:
            List of ProductInfo objects sorted by similarity
        """
        if self.mock_mode or self.qdrant_client is None:
            # Return mock product data
            mock_products = [
                ProductInfo(
                    sku="PROD-12345",
                    name="Premium Mineral Water",
                    description="Refreshing natural mineral water sourced from alpine springs. "
                               "Rich in minerals and perfect for hydration.",
                    price=2.99,
                    currency="USD",
                    category="Beverages",
                    brand="AquaPure",
                    tags=["water", "beverage", "healthy", "mineral"],
                    image_url="https://example.com/images/water-12345.jpg",
                    in_stock=True,
                    discount_percentage=10.0,
                    similarity_score=0.92
                ),
                ProductInfo(
                    sku="PROD-67890",
                    name="Sparkling Water - Lemon",
                    description="Crisp sparkling water with a hint of natural lemon flavor. "
                               "Zero calories, zero sugar, maximum refreshment.",
                    price=3.49,
                    currency="USD",
                    category="Beverages",
                    brand="BubbleLife",
                    tags=["water", "sparkling", "lemon", "beverage"],
                    image_url="https://example.com/images/sparkling-67890.jpg",
                    in_stock=True,
                    discount_percentage=None,
                    similarity_score=0.85
                ),
                ProductInfo(
                    sku="PROD-11111",
                    name="Coconut Water - Organic",
                    description="100% pure organic coconut water. Natural electrolytes for "
                               "optimal hydration. Straight from young green coconuts.",
                    price=4.99,
                    currency="USD",
                    category="Beverages",
                    brand="TropiCoco",
                    tags=["coconut", "organic", "water", "electrolytes"],
                    image_url="https://example.com/images/coconut-11111.jpg",
                    in_stock=True,
                    discount_percentage=15.0,
                    similarity_score=0.78
                )
            ]

            # Filter by threshold and limit
            filtered = [p for p in mock_products if p.similarity_score and p.similarity_score >= score_threshold]
            return filtered[:limit]

        # Production Qdrant search
        try:
            config = get_config()

            # Search Qdrant - updated API for newer versions
            from qdrant_client.models import SearchRequest, NamedVector

            results = self.qdrant_client.search(
                collection_name=config.qdrant.collection_name,
                query_vector=embedding.tolist(),
                limit=limit,
                score_threshold=score_threshold,
                with_payload=True,
                with_vectors=False
            )

            # Parse results into ProductInfo objects
            products = []
            for result in results:
                try:
                    product = ProductInfo(
                        sku=result.payload.get("sku", "UNKNOWN"),
                        name=result.payload.get("name", "Unknown Product"),
                        description=result.payload.get("description", ""),
                        price=result.payload.get("price", 0.0),
                        currency=result.payload.get("currency", "USD"),
                        category=result.payload.get("category"),
                        brand=result.payload.get("brand"),
                        tags=result.payload.get("tags", []),
                        image_url=result.payload.get("image_path"),
                        in_stock=result.payload.get("in_stock", True),
                        discount_percentage=result.payload.get("discount_percentage"),
                        similarity_score=float(result.score)
                    )
                    products.append(product)
                except Exception as e:
                    logger.warning(f"Failed to parse search result: {e}")
                    continue

            return products

        except AttributeError as e:
            logger.error(f"Qdrant client version mismatch: {e}")
            logger.error("Please upgrade: pip install --upgrade 'qdrant-client>=1.12.0'")
            return []
        except Exception as e:
            logger.error(f"Qdrant search failed: {e}")
            logger.debug(f"Error type: {type(e).__name__}")
            return []

    def search_product(
        self,
        image_base64: str,
        limit: int = 5,
        score_threshold: float = 0.7
    ) -> Optional[ProductInfo]:
        """Search for products similar to the given image.

        This is the main entry point for visual search. It decodes the base64 image,
        encodes it to an embedding, searches the vector database, and returns the
        best matching product.

        Args:
            image_base64: Base64-encoded image string
            limit: Maximum number of candidate results
            score_threshold: Minimum similarity score threshold

        Returns:
            Best matching ProductInfo, or None if no match found

        Raises:
            ValueError: If image decoding fails
        """
        if not self._initialized:
            raise RuntimeError("VectorSearchEngine not initialized")

        try:
            # Step 1: Decode base64 image
            logger.debug("Decoding base64 image...")
            image = self._decode_base64_image(image_base64)
            logger.debug(f"Image decoded: {image.size}, mode: {image.mode}")

            # Step 2: Encode to embedding
            logger.debug("Encoding image to embedding vector...")
            embedding = self._encode_image_to_embedding(image)
            logger.debug(f"Embedding generated: shape {embedding.shape}")

            # Step 3: Search vector database
            logger.debug(f"Searching vector database (limit={limit}, threshold={score_threshold})...")
            results = self._search_vector_db(embedding, limit=limit, score_threshold=score_threshold)

            if not results:
                logger.warning("No matching products found above threshold")
                return None

            # Return the top result
            best_match = results[0]
            logger.info(
                f"Product match found: {best_match.name} (SKU: {best_match.sku}, "
                f"similarity: {best_match.similarity_score:.2f})"
            )
            return best_match

        except ValueError as e:
            logger.error(f"Image processing error: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error during product search: {e}")
            return None

    def search_products_batch(
        self,
        images_base64: List[str],
        limit: int = 5,
        score_threshold: float = 0.7
    ) -> List[Optional[ProductInfo]]:
        """Search for products for multiple images in batch.

        Args:
            images_base64: List of base64-encoded image strings
            limit: Maximum number of candidate results per image
            score_threshold: Minimum similarity score threshold

        Returns:
            List of best matching ProductInfo (or None) for each input image
        """
        results = []
        for idx, image_base64 in enumerate(images_base64):
            logger.debug(f"Processing image {idx + 1}/{len(images_base64)}")
            result = self.search_product(image_base64, limit=limit, score_threshold=score_threshold)
            results.append(result)

        logger.info(f"Batch search completed: {len(results)} images processed")
        return results

    def close(self):
        """Clean up resources."""
        if self._initialized and not self.mock_mode:
            # TODO: Close Qdrant client connection
            # self.qdrant_client.close()
            logger.info("Vector search engine closed")
        self._initialized = False


def search_product(image_base64: str) -> Optional[ProductInfo]:
    """Convenience function for searching a single product.

    This creates a temporary VectorSearchEngine instance in mock mode.
    For production use, maintain a singleton instance instead.

    Args:
        image_base64: Base64-encoded image string

    Returns:
        Best matching ProductInfo, or None if no match found
    """
    engine = VectorSearchEngine(mock_mode=True)
    return engine.search_product(image_base64)
