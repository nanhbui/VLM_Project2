import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import json
from typing import List, Dict
from PIL import Image
import numpy as np

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from sentence_transformers import SentenceTransformer

from shared.config import get_config


def load_catalog(catalog_path: Path) -> List[Dict]:
    """Load product catalog from JSON file.

    Args:
        catalog_path: Path to catalog.json

    Returns:
        List of product dictionaries
    """
    with open(catalog_path, "r") as f:
        catalog = json.load(f)
    return catalog


def encode_images(
    image_paths: List[Path],
    model: SentenceTransformer,
    batch_size: int = 8
) -> np.ndarray:
    """Encode images to CLIP embeddings.

    Args:
        image_paths: List of image paths
        model: CLIP model
        batch_size: Batch size for encoding

    Returns:
        Numpy array of embeddings (n_images, vector_size)
    """
    images = []
    for img_path in image_paths:
        try:
            img = Image.open(img_path).convert("RGB")
            images.append(img)
        except Exception as e:
            print(f"  ⚠️  Failed to load {img_path}: {e}")
            # Add None placeholder
            images.append(None)

    # Encode in batches
    embeddings = []
    for i in range(0, len(images), batch_size):
        batch = images[i:i + batch_size]
        # Filter out None values
        valid_images = [img for img in batch if img is not None]
        if valid_images:
            batch_embeddings = model.encode(valid_images, convert_to_numpy=True)
            embeddings.append(batch_embeddings)

    if embeddings:
        return np.vstack(embeddings)
    else:
        return np.array([])


def index_to_qdrant(
    products: List[Dict],
    embeddings: np.ndarray,
    client: QdrantClient,
    collection_name: str
) -> None:
    """Index products and embeddings to Qdrant.

    Args:
        products: List of product dictionaries
        embeddings: Product embeddings
        client: Qdrant client
        collection_name: Collection name
    """
    points = []

    for idx, (product, embedding) in enumerate(zip(products, embeddings)):
        point = PointStruct(
            id=idx,
            vector=embedding.tolist(),
            payload={
                "sku": product["sku"],
                "name": product["name"],
                "description": product["description"],
                "price": product["price"],
                "currency": product["currency"],
                "category": product["category"],
                "image_path": product["image_path"],
                "in_stock": product["in_stock"],
                "tags": product["tags"]
            }
        )
        points.append(point)

    # Upload points
    client.upsert(
        collection_name=collection_name,
        points=points
    )

    print(f"  ✓ Indexed {len(points)} products to Qdrant")


def main():
    """Index product catalog to Qdrant."""
    print("=" * 70)
    print("  Indexing Product Catalog to Qdrant")
    print("=" * 70)
    print()

    config = get_config()

    # Load catalog
    catalog_path = Path("data/product_catalog/catalog.json")

    if not catalog_path.exists():
        print(f"❌ Catalog not found: {catalog_path}")
        print(f"   Run: python scripts/generate_sample_products.py")
        return

    print(f"📖 Loading catalog from: {catalog_path}")
    products = load_catalog(catalog_path)
    print(f"  ✓ Loaded {len(products)} products")
    print()

    # Initialize CLIP model
    print(f"🤖 Loading CLIP model: {config.model.clip_model_name}")
    print(f"   Device: {config.model.clip_device}")
    model = SentenceTransformer(
        config.model.clip_model_name,
        device=config.model.clip_device
    )
    print(f"  ✓ Model loaded")
    print()

    # Encode images
    print(f"🔄 Encoding {len(products)} product images...")
    image_paths = [Path(p["image_path"]) for p in products]

    # Check which images exist
    existing_paths = [p for p in image_paths if p.exists()]
    print(f"  Found {len(existing_paths)}/{len(image_paths)} images")

    if len(existing_paths) == 0:
        print(f"❌ No product images found!")
        print(f"   Run: python scripts/generate_sample_products.py")
        return

    # Filter products to only those with existing images
    products = [p for p, path in zip(products, image_paths) if path.exists()]

    embeddings = encode_images(
        existing_paths,
        model,
        batch_size=config.model.clip_batch_size
    )
    print(f"  ✓ Generated embeddings: {embeddings.shape}")
    print()

    # Connect to Qdrant
    print(f"🔗 Connecting to Qdrant: {config.qdrant.url}")
    client = QdrantClient(url=config.qdrant.url)
    print(f"  ✓ Connected")
    print()

    # Create collection if it doesn't exist
    collection_name = config.qdrant.collection_name
    collections = client.get_collections().collections
    collection_exists = any(c.name == collection_name for c in collections)

    if collection_exists:
        print(f"⚠️  Collection '{collection_name}' already exists")
        response = input(f"   Delete and recreate? [y/N]: ")
        if response.lower() == "y":
            client.delete_collection(collection_name)
            print(f"  ✓ Deleted existing collection")
            collection_exists = False

    if not collection_exists:
        print(f"📦 Creating collection: {collection_name}")
        client.create_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(
                size=embeddings.shape[1],
                distance=Distance.COSINE
            )
        )
        print(f"  ✓ Collection created")
    print()

    # Index products
    print(f"📥 Indexing products to Qdrant...")
    index_to_qdrant(products, embeddings, client, collection_name)
    print()

    # Verify
    collection_info = client.get_collection(collection_name)
    print(f"✅ Indexing complete!")
    print(f"   Collection: {collection_name}")
    print(f"   Vector count: {collection_info.points_count}")
    print(f"   Vector size: {collection_info.config.params.vectors.size}")
    print()

    print("=" * 70)
    print("✓ Product catalog indexed successfully!")
    print("  You can now run the consumer in production mode")
    print("=" * 70)


if __name__ == "__main__":
    main()
