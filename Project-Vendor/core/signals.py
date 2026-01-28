"""
Django signals for model updates.
"""
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver

from vendors.models import Vendor
from assessments.models import Assessment
from questionnaires.models import Questionnaire


@receiver(post_save, sender=Vendor)
def vendor_saved(sender, instance, created, **kwargs):
    """Handle vendor save signal."""
    pass


@receiver(post_delete, sender=Vendor)
def vendor_deleted(sender, instance, **kwargs):
    """Handle vendor delete signal."""
    pass


@receiver(post_save, sender=Assessment)
def assessment_saved(sender, instance, created, **kwargs):
    """Handle assessment save signal."""
    pass


@receiver(post_save, sender=Questionnaire)
def questionnaire_saved(sender, instance, created, **kwargs):
    """Handle questionnaire save signal."""
    pass

