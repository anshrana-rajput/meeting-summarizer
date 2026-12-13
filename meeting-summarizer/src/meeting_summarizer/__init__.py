"""Meeting summarizer prototype (GAI-004): decisions, owners and deadlines with cited excerpts."""
from .pipeline import summarize
from .schema import MeetingSummary

__all__ = ["summarize", "MeetingSummary"]
__version__ = "1.0.0"
