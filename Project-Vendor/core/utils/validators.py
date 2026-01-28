"""
Shared validators for the Vendor Assessment Platform.
"""
import re
from django.core.exceptions import ValidationError


def validate_domain_name(value):
    """Validate domain name format."""
    domain_pattern = re.compile(
        r'^([a-zA-Z0-9]([a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}$'
    )
    if not domain_pattern.match(value):
        raise ValidationError('Invalid domain name format.')


def validate_url(value):
    """Validate URL format."""
    url_pattern = re.compile(
        r'^https?://'  # http:// or https://
        r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|'  # domain...
        r'localhost|'  # localhost...
        r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # ...or ip
        r'(?::\d+)?'  # optional port
        r'(?:/?|[/?]\S+)$', re.IGNORECASE
    )
    if not url_pattern.match(value):
        raise ValidationError('Invalid URL format.')


def validate_email(value):
    """Validate email format."""
    email_pattern = re.compile(
        r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    )
    if not email_pattern.match(value):
        raise ValidationError('Invalid email format.')

