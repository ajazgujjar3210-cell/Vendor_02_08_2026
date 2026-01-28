"""
Test script to verify Gmail email configuration.
Run this after updating your .env file with Gmail credentials.
"""
import os
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.core.mail import send_mail
from django.conf import settings

def test_email():
    """Test sending an email."""
    try:
        print("Testing email configuration...")
        print(f"EMAIL_HOST: {settings.EMAIL_HOST}")
        print(f"EMAIL_PORT: {settings.EMAIL_PORT}")
        print(f"EMAIL_HOST_USER: {settings.EMAIL_HOST_USER}")
        print(f"DEFAULT_FROM_EMAIL: {settings.DEFAULT_FROM_EMAIL}")
        print("\nSending test email...")
        
        send_mail(
            subject='Test Email from Vendor Assessment Platform',
            message='This is a test email to verify your Gmail configuration is working correctly.',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[settings.EMAIL_HOST_USER],  # Send to yourself
            fail_silently=False,
        )
        
        print("✅ Email sent successfully! Check your inbox.")
        return True
    except Exception as e:
        print(f"❌ Error sending email: {str(e)}")
        print("\nTroubleshooting tips:")
        print("1. Make sure you're using an App Password, not your regular Gmail password")
        print("2. Verify 2-Step Verification is enabled on your Google Account")
        print("3. Check that the App Password is correct (16 characters, no spaces)")
        print("4. Ensure EMAIL_HOST_USER and EMAIL_HOST_PASSWORD are set correctly in .env")
        return False

if __name__ == '__main__':
    test_email()

