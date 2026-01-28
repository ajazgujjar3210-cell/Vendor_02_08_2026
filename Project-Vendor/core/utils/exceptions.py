"""
Custom exceptions for the Vendor Assessment Platform.
"""
from rest_framework.exceptions import APIException
from rest_framework import status


class VendorAssessmentException(APIException):
    """Base exception for Vendor Assessment Platform."""
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = 'An error occurred.'
    default_code = 'error'


class ValidationError(VendorAssessmentException):
    """Custom validation error."""
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = 'Validation error.'
    default_code = 'validation_error'


class NotFoundError(VendorAssessmentException):
    """Resource not found error."""
    status_code = status.HTTP_404_NOT_FOUND
    default_detail = 'Resource not found.'
    default_code = 'not_found'


class PermissionDeniedError(VendorAssessmentException):
    """Permission denied error."""
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = 'Permission denied.'
    default_code = 'permission_denied'


class BusinessLogicError(VendorAssessmentException):
    """Business logic error."""
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = 'Business logic error.'
    default_code = 'business_logic_error'

