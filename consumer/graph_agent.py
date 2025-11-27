"""LangGraph agent for orchestrating ad copy generation workflow.

This module defines a StateGraph that coordinates product information retrieval
and LLM-based ad copy generation using LangGraph.
"""

import logging
from typing import TypedDict, Optional, Annotated
from operator import add

from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from shared.schemas import ProductInfo
from shared.config import get_config

logger = logging.getLogger(__name__)


class AdCopyState(TypedDict):
    """State schema for the ad copy generation graph.

    Attributes:
        product_info: Retrieved product information
        detected_object_class: Class name of detected object (e.g., 'bottle')
        ad_copy: Generated ad copy/slogan
        error: Error message if any step fails
        history: List of processing steps for debugging
    """
    product_info: Optional[ProductInfo]
    detected_object_class: str
    ad_copy: Optional[str]
    error: Optional[str]
    history: Annotated[list[str], add]  # Accumulate history


class AdCopyGenerator:
    """LangGraph-based ad copy generation orchestrator.

    This class builds and manages a StateGraph that:
    1. Validates product information
    2. Generates creative ad copy using LLM
    3. Formats and returns the final result
    """

    def __init__(self, mock_mode: bool = False):
        """Initialize the ad copy generator.

        Args:
            mock_mode: If True, use mock LLM responses instead of API calls
        """
        self.mock_mode = mock_mode
        config = get_config()

        # Initialize LLM
        if not mock_mode:
            try:
                self.llm = ChatOpenAI(
                    api_key=config.llm.api_key,
                    model_name=config.llm.model_name,
                    temperature=config.llm.temperature,
                    max_tokens=config.llm.max_tokens,
                )
                logger.info(f"LLM initialized: {config.llm.model_name}")
            except Exception as e:
                logger.error(f"Failed to initialize LLM: {e}")
                logger.warning("Falling back to mock mode")
                self.mock_mode = True
                self.llm = None
        else:
            self.llm = None
            logger.info("Ad copy generator initialized in MOCK mode")

        # Build the graph
        self.graph = self._build_graph()
        self.app = self.graph.compile()

    def _build_graph(self) -> StateGraph:
        """Build the LangGraph StateGraph for ad copy generation.

        Returns:
            Compiled StateGraph
        """
        # Create graph
        workflow = StateGraph(AdCopyState)

        # Add nodes
        workflow.add_node("validate_product", self._validate_product_node)
        workflow.add_node("generate_ad_copy", self._generate_ad_copy_node)
        workflow.add_node("format_output", self._format_output_node)

        # Define edges
        workflow.set_entry_point("validate_product")

        workflow.add_conditional_edges(
            "validate_product",
            self._should_continue_after_validation,
            {
                "generate": "generate_ad_copy",
                "end": END
            }
        )

        workflow.add_edge("generate_ad_copy", "format_output")
        workflow.add_edge("format_output", END)

        logger.info("LangGraph workflow built successfully")
        return workflow

    def _validate_product_node(self, state: AdCopyState) -> AdCopyState:
        """Node 1: Validate that product information is available.

        Args:
            state: Current state

        Returns:
            Updated state
        """
        logger.debug("Node: validate_product")

        if not state.get("product_info"):
            state["error"] = "No product information available"
            state["history"].append("❌ Validation failed: No product info")
            logger.warning("Product validation failed: No product info")
            return state

        product = state["product_info"]
        if not product.name or not product.description:
            state["error"] = "Incomplete product information"
            state["history"].append("❌ Validation failed: Incomplete product data")
            logger.warning("Product validation failed: Incomplete data")
            return state

        state["history"].append(f"✓ Product validated: {product.name} (SKU: {product.sku})")
        logger.info(f"Product validation passed: {product.name}")
        return state

    def _should_continue_after_validation(self, state: AdCopyState) -> str:
        """Conditional edge: Decide whether to continue or end.

        Args:
            state: Current state

        Returns:
            "generate" to continue, "end" to stop
        """
        if state.get("error"):
            return "end"
        return "generate"

    def _generate_ad_copy_node(self, state: AdCopyState) -> AdCopyState:
        """Node 2: Generate creative ad copy using LLM.

        Args:
            state: Current state

        Returns:
            Updated state with generated ad copy
        """
        logger.debug("Node: generate_ad_copy")

        product = state["product_info"]

        if self.mock_mode or not self.llm:
            # Mock ad copy generation
            mock_copy = self._generate_mock_ad_copy(product)
            state["ad_copy"] = mock_copy
            state["history"].append("✓ Ad copy generated (MOCK mode)")
            logger.info(f"Mock ad copy generated for {product.name}")
            return state

        try:
            # Build prompt for LLM
            system_prompt = SystemMessage(content=self._get_system_prompt())
            user_prompt = HumanMessage(content=self._build_user_prompt(product, state.get("detected_object_class", "")))

            # Call LLM
            logger.debug("Calling LLM for ad copy generation...")
            response = self.llm.invoke([system_prompt, user_prompt])
            ad_copy = response.content.strip()

            state["ad_copy"] = ad_copy
            state["history"].append("✓ Ad copy generated via LLM")
            logger.info(f"LLM ad copy generated: {ad_copy[:50]}...")

        except Exception as e:
            logger.error(f"LLM generation failed: {e}")
            state["error"] = f"LLM generation failed: {str(e)}"
            state["history"].append(f"❌ LLM generation failed: {e}")
            # Fallback to mock
            state["ad_copy"] = self._generate_mock_ad_copy(product)
            state["history"].append("✓ Fallback to mock ad copy")

        return state

    def _format_output_node(self, state: AdCopyState) -> AdCopyState:
        """Node 3: Format the final output.

        Args:
            state: Current state

        Returns:
            Updated state with formatted output
        """
        logger.debug("Node: format_output")

        product = state["product_info"]
        ad_copy = state.get("ad_copy", "")

        # Add product metadata to ad copy
        formatted = f"{ad_copy}\n\n"
        formatted += f"Product: {product.name}\n"
        formatted += f"Price: {product.format_price()}"

        if product.discount_percentage:
            formatted += f" (Save {product.discount_percentage:.0f}%!)"

        state["ad_copy"] = formatted
        state["history"].append("✓ Output formatted")
        logger.info("Ad copy formatting completed")

        return state

    def _get_system_prompt(self) -> str:
        """Get the system prompt for the LLM.

        Returns:
            System prompt string
        """
        return """You are a creative copywriter for a retail store. Your job is to write
short, catchy, and persuasive ad slogans (1-2 sentences) for products detected in a video feed.

Guidelines:
- Keep it concise (20-30 words max)
- Be energetic and engaging
- Highlight key benefits or unique features
- Use action-oriented language
- Make it memorable

Do not include price or discount information (that will be added separately).
Just focus on creating an appealing, creative slogan."""

    def _build_user_prompt(self, product: ProductInfo, detected_class: str) -> str:
        """Build the user prompt with product details.

        Args:
            product: Product information
            detected_class: Detected object class name

        Returns:
            User prompt string
        """
        prompt = f"""Create a catchy ad slogan for this product:

Product Name: {product.name}
Category: {product.category or 'General'}
Brand: {product.brand or 'N/A'}
Description: {product.description}
Tags: {', '.join(product.tags) if product.tags else 'N/A'}

Context: This product was detected in a video feed as a '{detected_class}' object.

Generate ONE compelling slogan (1-2 sentences max):"""

        return prompt

    def _generate_mock_ad_copy(self, product: ProductInfo) -> str:
        """Generate mock ad copy without calling LLM.

        Args:
            product: Product information

        Returns:
            Mock ad copy string
        """
        mock_slogans = {
            "water": "Refresh your day with pure hydration! Crystal clear taste that keeps you going.",
            "beverage": "Sip, smile, repeat! The perfect companion for every moment.",
            "bottle": "Grab it, love it, share it! Your favorite refreshment, now within reach.",
            "default": f"Discover the amazing {product.name}! Quality and freshness in every experience."
        }

        # Try to match category or tags
        category_lower = (product.category or "").lower()
        for key in mock_slogans:
            if key in category_lower or any(key in tag.lower() for tag in product.tags):
                return mock_slogans[key]

        return mock_slogans["default"]

    def generate(
        self,
        product_info: Optional[ProductInfo],
        detected_object_class: str = "object"
    ) -> dict:
        """Generate ad copy for a given product.

        Args:
            product_info: Product information from visual search
            detected_object_class: Class name of detected object

        Returns:
            Dictionary containing ad_copy, product_info, error, and history
        """
        logger.info(f"Generating ad copy for detected class: {detected_object_class}")

        # Initialize state
        initial_state: AdCopyState = {
            "product_info": product_info,
            "detected_object_class": detected_object_class,
            "ad_copy": None,
            "error": None,
            "history": ["🚀 Ad copy generation started"]
        }

        # Run the graph
        try:
            final_state = self.app.invoke(initial_state)
            logger.info("Ad copy generation workflow completed")
            return {
                "ad_copy": final_state.get("ad_copy"),
                "product_info": final_state.get("product_info"),
                "error": final_state.get("error"),
                "history": final_state.get("history", [])
            }
        except Exception as e:
            logger.error(f"Graph execution failed: {e}")
            return {
                "ad_copy": None,
                "product_info": product_info,
                "error": f"Graph execution failed: {str(e)}",
                "history": [f"❌ Fatal error: {e}"]
            }

    def generate_batch(
        self,
        products: list[Optional[ProductInfo]],
        detected_classes: list[str]
    ) -> list[dict]:
        """Generate ad copy for multiple products.

        Args:
            products: List of product information
            detected_classes: List of detected object class names

        Returns:
            List of results (one per product)
        """
        results = []
        for product, obj_class in zip(products, detected_classes):
            result = self.generate(product, obj_class)
            results.append(result)

        logger.info(f"Batch generation completed: {len(results)} items processed")
        return results


# Convenience function for single-use generation
def generate_ad_copy(
    product_info: Optional[ProductInfo],
    detected_object_class: str = "object",
    mock_mode: bool = True
) -> dict:
    """Convenience function to generate ad copy.

    Args:
        product_info: Product information from visual search
        detected_object_class: Class name of detected object
        mock_mode: If True, use mock LLM instead of API calls

    Returns:
        Dictionary containing ad_copy, product_info, error, and history
    """
    generator = AdCopyGenerator(mock_mode=mock_mode)
    return generator.generate(product_info, detected_object_class)
