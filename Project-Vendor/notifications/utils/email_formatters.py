"""
Email formatting utilities.
"""
from typing import Dict, Any


def format_email_context(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Format email context for template rendering.
    
    Args:
        context: Raw context dictionary
        
    Returns:
        Formatted context dictionary
    """
    formatted = {}
    for key, value in context.items():
        if value is None:
            formatted[key] = ''
        elif isinstance(value, (int, float)):
            formatted[key] = str(value)
        else:
            formatted[key] = value
    
    return formatted

