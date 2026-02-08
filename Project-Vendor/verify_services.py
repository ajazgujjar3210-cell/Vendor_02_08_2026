"""
Comprehensive service verification script for Vendor Assessment Platform.
Tests all critical services: ZAP, Nmap, MFA, Email, Redis, and Celery.
"""
import os
import sys
import django

# Setup Django
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

import requests
import subprocess
from django.conf import settings
from django.core.mail import send_mail
from django_otp.plugins.otp_totp.models import TOTPDevice
import redis
from celery import Celery

def print_header(title):
    """Print formatted header."""
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)

def print_status(service, status, message=""):
    """Print service status."""
    status_symbol = "[OK]" if status else "[FAIL]"
    status_color = "PASS" if status else "FAIL"
    print(f"{status_symbol} {service:30s} [{status_color:4s}] {message}")

def test_zap():
    """Test ZAP scanner connection and configuration."""
    print_header("ZAP Scanner Configuration")
    
    issues = []
    
    # Check ZAP URL configuration
    zap_url = getattr(settings, 'ZAP_URL', 'http://localhost:8080')
    print_status("ZAP URL", True, f"Configured: {zap_url}")
    
    # Test ZAP connection
    try:
        response = requests.get(f'{zap_url}/JSON/core/view/version/', timeout=5)
        if response.status_code == 200:
            version = response.json().get('version', 'Unknown')
            print_status("ZAP Connection", True, f"Connected - Version: {version}")
        else:
            print_status("ZAP Connection", False, f"HTTP {response.status_code}")
            issues.append("ZAP returned non-200 status code")
    except requests.exceptions.ConnectionError:
        print_status("ZAP Connection", False, "Cannot connect to ZAP API")
        issues.append("ZAP is not running or not accessible on port 8080")
        print("  → Solution: Start ZAP with 'docker-compose up -d zap' or check docker ps")
    except requests.exceptions.Timeout:
        print_status("ZAP Connection", False, "Connection timeout")
        issues.append("ZAP connection timed out")
    except Exception as e:
        print_status("ZAP Connection", False, f"Error: {str(e)}")
        issues.append(f"ZAP connection error: {str(e)}")
    
    # Check Docker container
    try:
        result = subprocess.run(
            ['docker', 'ps', '--filter', 'name=vendor_assessment_zap', '--format', '{{.Status}}'],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0 and result.stdout.strip():
            print_status("ZAP Docker Container", True, result.stdout.strip())
        else:
            print_status("ZAP Docker Container", False, "Container not running")
            issues.append("ZAP Docker container is not running")
    except FileNotFoundError:
        print_status("ZAP Docker Container", False, "Docker not found")
        issues.append("Docker is not installed or not in PATH")
    except Exception as e:
        print_status("ZAP Docker Container", False, f"Error: {str(e)}")
    
    # Check requests package (ZAP integration uses requests library)
    try:
        # Verify requests is available (already imported at top)
        if requests:
            print_status("ZAP Python Package", True, "requests library available (used for ZAP API)")
    except Exception:
        print_status("ZAP Python Package", False, "requests not available")
        issues.append("Install requests: pip install requests")
    
    return len(issues) == 0, issues

def test_nmap():
    """Test Nmap scanner availability and configuration."""
    print_header("Nmap Scanner Configuration")
    
    issues = []
    
    # Check python-nmap package
    try:
        import nmap
        print_status("Nmap Python Package", True, "python-nmap installed")
    except ImportError:
        print_status("Nmap Python Package", False, "python-nmap not installed")
        issues.append("Install python-nmap: pip install python-nmap")
        return False, issues
    
    # Test Nmap scanner initialization
    try:
        from security_scans.scanners.nmap_scanner import NMAPScanner
        scanner = NMAPScanner()
        if scanner.nm is not None:
            print_status("Nmap Scanner Init", True, "Scanner initialized successfully")
        else:
            print_status("Nmap Scanner Init", False, "Failed to initialize scanner")
            issues.append("Nmap scanner failed to initialize")
    except Exception as e:
        print_status("Nmap Scanner Init", False, f"Error: {str(e)}")
        issues.append(f"Nmap scanner initialization error: {str(e)}")
    
    # Check if nmap binary is available (optional, python-nmap may work without it)
    try:
        result = subprocess.run(
            ['nmap', '--version'],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0:
            version_line = result.stdout.split('\n')[0] if result.stdout else "Unknown"
            print_status("Nmap Binary", True, version_line)
        else:
            print_status("Nmap Binary", False, "nmap command not found")
            print("  → Note: python-nmap may work without system nmap binary")
    except FileNotFoundError:
        print_status("Nmap Binary", False, "nmap not in PATH")
        print("  → Note: python-nmap may work without system nmap binary")
    except Exception as e:
        print_status("Nmap Binary", False, f"Error: {str(e)}")
    
    return len(issues) == 0, issues

def test_mfa():
    """Test MFA configuration and dependencies."""
    print_header("MFA (Multi-Factor Authentication) Configuration")
    
    issues = []
    
    # Check MFA enabled setting
    mfa_enabled = getattr(settings, 'MFA_ENABLED', True)
    print_status("MFA Enabled", True, f"Set to: {mfa_enabled}")
    
    # Check django-otp package
    try:
        import django_otp
        print_status("Django-OTP Package", True, "django-otp installed")
    except ImportError:
        print_status("Django-OTP Package", False, "django-otp not installed")
        issues.append("Install django-otp: pip install django-otp")
    
    # Check pyotp package
    try:
        import pyotp
        print_status("PyOTP Package", True, "pyotp installed")
    except ImportError:
        print_status("PyOTP Package", False, "pyotp not installed")
        issues.append("Install pyotp: pip install pyotp")
    
    # Check qrcode package
    try:
        import qrcode
        print_status("QRCode Package", True, "qrcode installed")
    except ImportError:
        print_status("QRCode Package", False, "qrcode not installed")
        issues.append("Install qrcode: pip install qrcode[pil]")
    
    # Check TOTPDevice model
    try:
        device_count = TOTPDevice.objects.count()
        print_status("TOTP Device Model", True, f"Model accessible ({device_count} devices)")
    except Exception as e:
        print_status("TOTP Device Model", False, f"Error: {str(e)}")
        issues.append(f"TOTPDevice model error: {str(e)}")
    
    # Check encrypted fields for MFA secret
    try:
        from encrypted_model_fields.fields import EncryptedCharField
        print_status("Encrypted Fields", True, "django-encrypted-model-fields installed")
    except ImportError:
        print_status("Encrypted Fields", False, "django-encrypted-model-fields not installed")
        issues.append("Install django-encrypted-model-fields: pip install django-encrypted-model-fields")
    
    # Check FIELD_ENCRYPTION_KEY
    encryption_key = getattr(settings, 'FIELD_ENCRYPTION_KEY', '')
    if encryption_key:
        print_status("Encryption Key", True, "FIELD_ENCRYPTION_KEY is set")
    else:
        print_status("Encryption Key", False, "FIELD_ENCRYPTION_KEY not set in .env")
        issues.append("Set FIELD_ENCRYPTION_KEY in .env file for MFA secret encryption")
    
    return len(issues) == 0, issues

def test_email():
    """Test email service configuration."""
    print_header("Email Service Configuration")
    
    issues = []
    
    # Check email backend
    email_backend = getattr(settings, 'EMAIL_BACKEND', '')
    print_status("Email Backend", True, email_backend)
    
    # Check email host
    email_host = getattr(settings, 'EMAIL_HOST', '')
    if email_host:
        print_status("Email Host", True, email_host)
    else:
        print_status("Email Host", False, "EMAIL_HOST not configured")
        issues.append("Set EMAIL_HOST in .env file")
    
    # Check email port
    email_port = getattr(settings, 'EMAIL_PORT', 0)
    if email_port:
        print_status("Email Port", True, str(email_port))
    else:
        print_status("Email Port", False, "EMAIL_PORT not configured")
        issues.append("Set EMAIL_PORT in .env file")
    
    # Check email user
    email_user = getattr(settings, 'EMAIL_HOST_USER', '')
    if email_user:
        print_status("Email User", True, email_user)
    else:
        print_status("Email User", False, "EMAIL_HOST_USER not configured")
        issues.append("Set EMAIL_HOST_USER in .env file")
    
    # Check email password
    email_password = getattr(settings, 'EMAIL_HOST_PASSWORD', '')
    if email_password:
        print_status("Email Password", True, "***configured***")
    else:
        print_status("Email Password", False, "EMAIL_HOST_PASSWORD not configured")
        issues.append("Set EMAIL_HOST_PASSWORD in .env file")
    
    # Check default from email
    default_from = getattr(settings, 'DEFAULT_FROM_EMAIL', '')
    if default_from:
        print_status("Default From Email", True, default_from)
    else:
        print_status("Default From Email", False, "DEFAULT_FROM_EMAIL not configured")
    
    # Check email base URL
    email_base_url = getattr(settings, 'EMAIL_BASE_URL', '')
    if email_base_url:
        print_status("Email Base URL", True, email_base_url)
    else:
        print_status("Email Base URL", False, "EMAIL_BASE_URL not configured")
    
    # Check async email sending
    async_send = getattr(settings, 'EMAIL_ASYNC_SEND', False)
    print_status("Async Email Send", True, f"Set to: {async_send}")
    if async_send:
        print("  → Note: Requires Redis and Celery to be running")
    
    # Test email sending (optional, commented out to avoid sending test emails)
    # Uncomment to test actual email sending
    # try:
    #     send_mail(
    #         'Test Email',
    #         'This is a test email from Vendor Assessment Platform',
    #         default_from,
    #         [email_user],
    #         fail_silently=False,
    #     )
    #     print_status("Email Test Send", True, "Test email sent successfully")
    # except Exception as e:
    #     print_status("Email Test Send", False, f"Error: {str(e)}")
    #     issues.append(f"Email sending failed: {str(e)}")
    
    return len(issues) == 0, issues

def test_redis():
    """Test Redis connection for Celery and caching."""
    print_header("Redis Configuration")
    
    issues = []
    
    # Check Redis host and port
    redis_host = getattr(settings, 'REDIS_HOST', 'localhost')
    redis_port = getattr(settings, 'REDIS_PORT', 6379)
    print_status("Redis Host/Port", True, f"{redis_host}:{redis_port}")
    
    # Test Redis connection
    try:
        r = redis.Redis(host=redis_host, port=redis_port, db=0, socket_connect_timeout=5)
        r.ping()
        print_status("Redis Connection", True, "Connected successfully")
    except redis.ConnectionError:
        print_status("Redis Connection", False, "Cannot connect to Redis")
        issues.append(f"Redis is not running on {redis_host}:{redis_port}")
        print("  → Solution: Start Redis with 'docker-compose up -d redis' or start Redis service")
    except Exception as e:
        print_status("Redis Connection", False, f"Error: {str(e)}")
        issues.append(f"Redis connection error: {str(e)}")
    
    # Check Celery broker URL
    celery_broker = getattr(settings, 'CELERY_BROKER_URL', '')
    if celery_broker:
        print_status("Celery Broker URL", True, celery_broker)
    else:
        print_status("Celery Broker URL", False, "CELERY_BROKER_URL not configured")
        issues.append("Configure CELERY_BROKER_URL in settings")
    
    # Check Celery result backend
    celery_backend = getattr(settings, 'CELERY_RESULT_BACKEND', '')
    if celery_backend:
        print_status("Celery Result Backend", True, celery_backend)
    else:
        print_status("Celery Result Backend", False, "CELERY_RESULT_BACKEND not configured")
        issues.append("Configure CELERY_RESULT_BACKEND in settings")
    
    # Test Celery connection
    try:
        app = Celery('config')
        app.config_from_object('django.conf:settings', namespace='CELERY')
        # Try to inspect workers (may fail if no workers running, but connection should work)
        print_status("Celery Configuration", True, "Celery app configured")
    except Exception as e:
        print_status("Celery Configuration", False, f"Error: {str(e)}")
        issues.append(f"Celery configuration error: {str(e)}")
    
    # Check Docker Redis container
    try:
        result = subprocess.run(
            ['docker', 'ps', '--filter', 'name=redis', '--format', '{{.Names}}\t{{.Status}}'],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0 and result.stdout.strip():
            print_status("Redis Docker Container", True, result.stdout.strip())
        else:
            print_status("Redis Docker Container", False, "Container not found or not running")
            print("  → Note: Redis may be running outside Docker")
    except FileNotFoundError:
        print_status("Redis Docker Container", False, "Docker not found")
        print("  → Note: Redis may be running outside Docker")
    except Exception as e:
        print_status("Redis Docker Container", False, f"Error: {str(e)}")
    
    return len(issues) == 0, issues

def main():
    """Run all service verification tests."""
    print("\n" + "=" * 60)
    print("  Vendor Assessment Platform - Service Verification")
    print("=" * 60)
    
    results = {}
    all_issues = []
    
    # Run all tests
    results['zap'], zap_issues = test_zap()
    all_issues.extend(zap_issues)
    
    results['nmap'], nmap_issues = test_nmap()
    all_issues.extend(nmap_issues)
    
    results['mfa'], mfa_issues = test_mfa()
    all_issues.extend(mfa_issues)
    
    results['email'], email_issues = test_email()
    all_issues.extend(email_issues)
    
    results['redis'], redis_issues = test_redis()
    all_issues.extend(redis_issues)
    
    # Print summary
    print_header("Verification Summary")
    
    for service, status in results.items():
        print_status(service.upper(), status, "")
    
    print("\n" + "-" * 60)
    if all_issues:
        print(f"\n[WARNING] Found {len(all_issues)} issue(s) that need attention:\n")
        for i, issue in enumerate(all_issues, 1):
            print(f"  {i}. {issue}")
        print("\n" + "=" * 60)
        print("  [WARNING] Some services need configuration")
        print("=" * 60)
        return 1
    else:
        print("\n" + "=" * 60)
        print("  [SUCCESS] All services are properly configured!")
        print("=" * 60)
        return 0

if __name__ == '__main__':
    sys.exit(main())

