"""Quick test of Qdrant API."""
from qdrant_client import QdrantClient
import numpy as np

client = QdrantClient(url='http://localhost:6333')

# Check available methods
print("Search-related methods:")
for method in dir(client):
    if 'search' in method.lower() or 'query' in method.lower():
        print(f"  - {method}")

print("\nTrying search...")
try:
    # Generate a random query vector
    query_vector = np.random.rand(512).tolist()

    # Try the search method
    results = client.search(
        collection_name="product_embeddings",
        query_vector=query_vector,
        limit=3,
        with_payload=True
    )

    print(f"✓ Search works! Found {len(results)} results")
    for i, r in enumerate(results):
        print(f"  {i+1}. {r.payload.get('name')} - Score: {r.score:.3f}")

except Exception as e:
    print(f"❌ Search failed: {e}")
    print(f"   Error type: {type(e).__name__}")
