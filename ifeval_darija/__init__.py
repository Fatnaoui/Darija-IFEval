"""Standalone reviewed Darija instruction-following evaluation."""
from .scorer import aggregate, load_records, prepare, score

__version__ = "1.4.0"
__all__ = ["aggregate", "load_records", "prepare", "score"]
