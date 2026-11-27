"""Open SNAP Rules: per-state, barcode-level SNAP food-restriction eligibility with reasons and citations.

Not an official USDA or state determination.
"""

from .definitions import DEFINITIONS, Finding, evaluate_all
from .engine import CHECK, ELIGIBLE, RESTRICTED, Verdict, evaluate, evaluate_findings
from .product import Product
from .states import FEDERAL, STATES, get_state

__version__ = "0.1.0"

__all__ = [
    "CHECK", "DEFINITIONS", "ELIGIBLE", "FEDERAL", "Finding", "Product", "RESTRICTED", "STATES", "Verdict",
    "evaluate", "evaluate_all", "evaluate_findings", "get_state", "__version__",
]
