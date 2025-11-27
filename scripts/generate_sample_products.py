"""Generate sample product catalog for testing.

This script creates synthetic product images with labels for testing
the visual search functionality.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from PIL import Image, ImageDraw, ImageFont
import json

# Product catalog data
PRODUCTS = {
    "beverages": [
        {"sku": "BEV-001", "name": "Mineral Water", "color": (100, 150, 200)},
        {"sku": "BEV-002", "name": "Orange Juice", "color": (255, 165, 0)},
        {"sku": "BEV-003", "name": "Cola", "color": (139, 69, 19)},
        {"sku": "BEV-004", "name": "Green Tea", "color": (144, 238, 144)},
        {"sku": "BEV-005", "name": "Energy Drink", "color": (255, 215, 0)},
    ],
    "snacks": [
        {"sku": "SNK-001", "name": "Potato Chips", "color": (255, 223, 186)},
        {"sku": "SNK-002", "name": "Chocolate Bar", "color": (101, 67, 33)},
        {"sku": "SNK-003", "name": "Cookies", "color": (210, 180, 140)},
        {"sku": "SNK-004", "name": "Pretzels", "color": (222, 184, 135)},
    ],
    "dairy": [
        {"sku": "DAI-001", "name": "Milk", "color": (255, 255, 255)},
        {"sku": "DAI-002", "name": "Yogurt", "color": (255, 250, 250)},
        {"sku": "DAI-003", "name": "Cheese", "color": (255, 255, 224)},
    ]
}


def generate_product_image(name: str, color: tuple, output_path: Path) -> None:
    """Generate a simple product image with colored background and label.

    Args:
        name: Product name
        color: RGB color tuple
        output_path: Path to save image
    """
    # Create image
    img = Image.new("RGB", (400, 600), color=color)
    draw = ImageDraw.Draw(img)

    # Add a border
    border_color = tuple(max(0, c - 50) for c in color)
    draw.rectangle([10, 10, 390, 590], outline=border_color, width=5)

    # Add product name
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 36)
    except:
        font = ImageFont.load_default()

    # Calculate text position (centered)
    bbox = draw.textbbox((0, 0), name, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]
    text_x = (400 - text_width) // 2
    text_y = (600 - text_height) // 2

    # Add white background for text
    padding = 20
    draw.rectangle(
        [text_x - padding, text_y - padding,
         text_x + text_width + padding, text_y + text_height + padding],
        fill=(255, 255, 255, 200)
    )

    # Draw text
    draw.text((text_x, text_y), name, fill=(0, 0, 0), font=font)

    # Save image
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path)
    print(f"  ✓ {output_path}")


def generate_catalog_json(output_path: Path) -> None:
    """Generate a JSON catalog file with product metadata.

    Args:
        output_path: Path to save JSON file
    """
    catalog = []

    for category, products in PRODUCTS.items():
        for product in products:
            catalog.append({
                "sku": product["sku"],
                "name": product["name"],
                "category": category,
                "image_path": f"data/product_catalog/{category}/{product['sku']}.jpg",
                "description": f"High-quality {product['name'].lower()} from our {category} collection",
                "price": round(2.99 + len(product["name"]) * 0.1, 2),
                "currency": "USD",
                "in_stock": True,
                "tags": [category, product["name"].lower()]
            })

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(catalog, f, indent=2)

    print(f"\n✓ Catalog JSON saved: {output_path}")
    print(f"  Total products: {len(catalog)}")


def main():
    """Generate sample product catalog."""
    print("=" * 60)
    print("  Generating Sample Product Catalog")
    print("=" * 60)
    print()

    base_dir = Path(__file__).parent.parent / "data" / "product_catalog"

    total_products = 0

    for category, products in PRODUCTS.items():
        print(f"📦 Category: {category}")
        category_dir = base_dir / category

        for product in products:
            image_path = category_dir / f"{product['sku']}.jpg"
            generate_product_image(
                name=product["name"],
                color=product["color"],
                output_path=image_path
            )
            total_products += 1

        print()

    # Generate catalog JSON
    catalog_json_path = base_dir / "catalog.json"
    generate_catalog_json(catalog_json_path)

    print()
    print("=" * 60)
    print(f"✓ Generated {total_products} product images")
    print(f"✓ Saved to: {base_dir}")
    print("=" * 60)


if __name__ == "__main__":
    main()
