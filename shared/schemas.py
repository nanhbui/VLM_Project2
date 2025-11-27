"""Pydantic schemas for data exchange between Producer and Consumer services.

This module defines the core data models used across the system:
- DetectedObject: Represents objects detected and tracked by the Producer
- ProductInfo: Represents product catalog information from the Consumer
"""

from datetime import datetime
from typing import Optional, Tuple, List
from pydantic import BaseModel, Field, field_validator, ConfigDict


class BoundingBox(BaseModel):
    """Bounding box coordinates in normalized format [0, 1]."""

    x1: float = Field(..., ge=0.0, le=1.0, description="Top-left x coordinate (normalized)")
    y1: float = Field(..., ge=0.0, le=1.0, description="Top-left y coordinate (normalized)")
    x2: float = Field(..., ge=0.0, le=1.0, description="Bottom-right x coordinate (normalized)")
    y2: float = Field(..., ge=0.0, le=1.0, description="Bottom-right y coordinate (normalized)")

    model_config = ConfigDict(frozen=True)

    @field_validator("x2")
    @classmethod
    def validate_x2_greater_than_x1(cls, v: float, info) -> float:
        """Ensure x2 > x1."""
        if "x1" in info.data and v <= info.data["x1"]:
            raise ValueError("x2 must be greater than x1")
        return v

    @field_validator("y2")
    @classmethod
    def validate_y2_greater_than_y1(cls, v: float, info) -> float:
        """Ensure y2 > y1."""
        if "y1" in info.data and v <= info.data["y1"]:
            raise ValueError("y2 must be greater than y1")
        return v

    def to_pixel_coords(self, width: int, height: int) -> Tuple[int, int, int, int]:
        """Convert normalized coordinates to pixel coordinates.

        Args:
            width: Image width in pixels
            height: Image height in pixels

        Returns:
            Tuple of (x1_px, y1_px, x2_px, y2_px)
        """
        return (
            int(self.x1 * width),
            int(self.y1 * height),
            int(self.x2 * width),
            int(self.y2 * height),
        )

    def get_area(self) -> float:
        """Calculate normalized area of the bounding box."""
        return (self.x2 - self.x1) * (self.y2 - self.y1)


class DetectedObject(BaseModel):
    """Object detected and tracked by the Producer (Watcher) service.

    This model represents a single detected object with its tracking information,
    classification, and a base64-encoded cropped image for visual search.
    """

    track_id: int = Field(..., ge=0, description="Unique tracking ID for the object")
    class_name: str = Field(..., min_length=1, description="Detected object class (e.g., 'person', 'bottle')")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Detection confidence score")
    bbox: BoundingBox = Field(..., description="Bounding box coordinates (normalized)")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Detection timestamp (UTC)")
    image_base64: str = Field(..., min_length=1, description="Base64-encoded cropped image of the detected object")
    frame_id: int = Field(..., ge=0, description="Frame number in the video stream")

    # Optional metadata
    velocity: Optional[Tuple[float, float]] = Field(None, description="Object velocity (vx, vy) if tracked")
    dwell_time: Optional[float] = Field(None, ge=0.0, description="Time object has been in frame (seconds)")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "track_id": 42,
                "class_name": "bottle",
                "confidence": 0.92,
                "bbox": {
                    "x1": 0.25,
                    "y1": 0.30,
                    "x2": 0.35,
                    "y2": 0.65
                },
                "timestamp": "2025-01-15T10:30:45.123456",
                "image_base64": "iVBORw0KGgoAAAANSUhEUgAAAAUA...",
                "frame_id": 1234,
                "velocity": [0.01, -0.005],
                "dwell_time": 2.5
            }
        }
    )

    @field_validator("image_base64")
    @classmethod
    def validate_base64_format(cls, v: str) -> str:
        """Validate that the string looks like valid base64."""
        import re
        if not re.match(r"^[A-Za-z0-9+/]*={0,2}$", v):
            raise ValueError("Invalid base64 format")
        return v


class ProductInfo(BaseModel):
    """Product information retrieved from the visual search and catalog.

    This model represents a product in the retail catalog with all relevant
    information needed for ad copy generation and customer engagement.
    """

    sku: str = Field(..., min_length=1, description="Stock Keeping Unit (unique product identifier)")
    name: str = Field(..., min_length=1, description="Product name")
    description: str = Field(..., description="Detailed product description")
    price: float = Field(..., gt=0.0, description="Product price (in base currency)")
    currency: str = Field(default="USD", min_length=3, max_length=3, description="ISO 4217 currency code")

    # Optional fields
    category: Optional[str] = Field(None, description="Product category")
    brand: Optional[str] = Field(None, description="Product brand")
    tags: List[str] = Field(default_factory=list, description="Product tags for search/filtering")
    image_url: Optional[str] = Field(None, description="URL to product image")
    in_stock: bool = Field(default=True, description="Stock availability")
    discount_percentage: Optional[float] = Field(None, ge=0.0, le=100.0, description="Discount percentage")
    similarity_score: Optional[float] = Field(None, ge=0.0, le=1.0, description="Visual similarity score from search")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "sku": "PROD-12345",
                "name": "Premium Mineral Water",
                "description": "Refreshing natural mineral water sourced from alpine springs",
                "price": 2.99,
                "currency": "USD",
                "category": "Beverages",
                "brand": "AquaPure",
                "tags": ["water", "beverage", "healthy"],
                "image_url": "https://example.com/images/prod-12345.jpg",
                "in_stock": True,
                "discount_percentage": 10.0,
                "similarity_score": 0.87
            }
        }
    )

    def get_discounted_price(self) -> float:
        """Calculate the final price after applying discount.

        Returns:
            Final price after discount
        """
        if self.discount_percentage:
            return self.price * (1 - self.discount_percentage / 100.0)
        return self.price

    def format_price(self) -> str:
        """Format price with currency symbol.

        Returns:
            Formatted price string (e.g., "$2.99")
        """
        currency_symbols = {
            "USD": "$",
            "EUR": "€",
            "GBP": "£",
            "JPY": "¥",
        }
        symbol = currency_symbols.get(self.currency, self.currency)
        price = self.get_discounted_price()
        return f"{symbol}{price:.2f}"


class QueueMessage(BaseModel):
    """Wrapper for messages sent through Redis queue.

    Provides a consistent envelope for all queue messages with metadata.
    """

    message_id: str = Field(..., description="Unique message identifier")
    message_type: str = Field(..., description="Type of message (e.g., 'detection', 'product_match')")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Message creation timestamp")
    payload: dict = Field(..., description="Message payload (DetectedObject, ProductInfo, etc.)")
    priority: int = Field(default=5, ge=1, le=10, description="Message priority (1=highest, 10=lowest)")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "message_id": "msg-uuid-1234",
                "message_type": "detection",
                "timestamp": "2025-01-15T10:30:45.123456",
                "payload": {"track_id": 42, "class_name": "bottle"},
                "priority": 5
            }
        }
    )
