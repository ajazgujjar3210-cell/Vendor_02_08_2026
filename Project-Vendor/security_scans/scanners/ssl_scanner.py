"""
SSL/TLS Certificate Scanner implementation.
"""
import ssl
import socket
from typing import List, Dict, Any, Optional, Callable
from datetime import datetime, timedelta
import logging

try:
    from cryptography import x509
    from cryptography.hazmat.backends import default_backend
    CRYPTOGRAPHY_AVAILABLE = True
except ImportError:
    CRYPTOGRAPHY_AVAILABLE = False

logger = logging.getLogger(__name__)

# Import here to avoid circular imports
try:
    from security_scans.services.scan_service import ScanService
    SCAN_SERVICE_AVAILABLE = True
except ImportError:
    SCAN_SERVICE_AVAILABLE = False


class SSLScanner:
    """SSL/TLS certificate and configuration scanner."""
    
    def __init__(self):
        """Initialize SSL scanner."""
        self.backend = default_backend() if CRYPTOGRAPHY_AVAILABLE else None
    
    def scan(self, hostname: str, port: int = 443, progress_callback: Optional[Callable] = None, scan_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Perform SSL/TLS certificate analysis.
        
        Args:
            hostname: Target hostname
            port: Target port (default 443)
            progress_callback: Optional callback function for progress updates
            
        Returns:
            List of findings
        """
        findings = []
        
        if not CRYPTOGRAPHY_AVAILABLE:
            findings.append({
                'title': 'SSL Scanner Unavailable',
                'description': 'Cryptography library not available. Install with: pip install cryptography',
                'severity': 'info',
                'evidence': 'Missing cryptography library',
                'scanner': 'ssl'
            })
            return findings
        
        try:
            # Connect and retrieve certificate
            if scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(scan_id, 60, 'Connecting to HTTPS', f'Connecting to {hostname}:{port}...', 'ssl_scan', 'info')
            elif progress_callback:
                progress_callback('Connecting to HTTPS endpoint...')
            
            context = ssl.create_default_context()
            with socket.create_connection((hostname, port), timeout=10) as sock:
                with context.wrap_socket(sock, server_hostname=hostname) as ssock:
                    cert_der = ssock.getpeercert(binary_form=True)
                    cipher = ssock.cipher()
                    version = ssock.version()
            
            if scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(scan_id, 62, 'Retrieving certificate', 'Retrieving SSL certificate...', 'ssl_scan', 'info')
            elif progress_callback:
                progress_callback('Retrieving certificate...')
            
            # Parse certificate
            cert = x509.load_der_x509_certificate(cert_der, self.backend)
            
            if scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(scan_id, 64, 'Analyzing certificate', 'Analyzing certificate chain and validity...', 'ssl_scan', 'info')
            elif progress_callback:
                progress_callback('Analyzing certificate chain...')
            
            # Check certificate expiration
            not_after = cert.not_valid_after
            not_before = cert.not_valid_before
            days_until_expiry = (not_after - datetime.now()).days
            
            if days_until_expiry < 0:
                findings.append({
                    'title': 'Expired SSL Certificate',
                    'description': f'SSL certificate expired on {not_after.strftime("%Y-%m-%d")}',
                    'severity': 'critical',
                    'evidence': f'Certificate expired {abs(days_until_expiry)} days ago',
                    'scanner': 'ssl',
                    'cwe_reference': 'CWE-295'
                })
            elif days_until_expiry < 30:
                findings.append({
                    'title': 'SSL Certificate Expiring Soon',
                    'description': f'SSL certificate will expire in {days_until_expiry} days on {not_after.strftime("%Y-%m-%d")}',
                    'severity': 'high',
                    'evidence': f'Certificate expires in {days_until_expiry} days',
                    'scanner': 'ssl'
                })
            
            # Check certificate validity period
            validity_period = (not_after - not_before).days
            if validity_period > 825:  # More than ~2.25 years
                findings.append({
                    'title': 'Long Certificate Validity Period',
                    'description': f'Certificate valid for {validity_period} days (exceeds recommended 2 years)',
                    'severity': 'low',
                    'evidence': f'Validity period: {validity_period} days',
                    'scanner': 'ssl'
                })
            
            # Check issuer
            issuer = cert.issuer.rfc4514_string()
            if 'self' in issuer.lower() or 'localhost' in issuer.lower():
                findings.append({
                    'title': 'Self-Signed Certificate',
                    'description': f'Certificate appears to be self-signed: {issuer}',
                    'severity': 'medium',
                    'evidence': f'Issuer: {issuer}',
                    'scanner': 'ssl',
                    'cwe_reference': 'CWE-295'
                })
            
            # Check subject alternative names
            try:
                san_ext = cert.extensions.get_extension_for_oid(x509.oid.ExtensionOID.SUBJECT_ALTERNATIVE_NAME)
                san_names = san_ext.value.get_values_for_type(x509.DNSName)
            except x509.ExtensionNotFound:
                san_names = []
            
            # Check TLS version
            if scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(scan_id, 66, 'Checking TLS version', 'Checking supported TLS versions...', 'ssl_scan', 'info')
            elif progress_callback:
                progress_callback('Checking TLS version support...')
            
            deprecated_versions = []
            
            # Check for deprecated TLS versions by attempting connection with old protocols
            # Note: This is a simplified check - full version detection would require more complex logic
            if version and version in ['TLSv1', 'TLSv1.1']:
                deprecated_versions.append(version)
            
            if deprecated_versions:
                findings.append({
                    'title': 'Deprecated TLS Version Support',
                    'description': f'Server supports deprecated TLS versions: {", ".join(deprecated_versions)}',
                    'severity': 'high',
                    'evidence': f'Supported versions: {", ".join(deprecated_versions)}',
                    'scanner': 'ssl',
                    'cwe_reference': 'CWE-326'
                })
            
            # Check cipher suite
            if scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(scan_id, 68, 'Checking cipher suites', 'Analyzing cipher suite configuration...', 'ssl_scan', 'info')
            elif progress_callback:
                progress_callback('Checking cipher suites...')
            
            if cipher:
                cipher_name = cipher[0]
                # Check for weak ciphers
                weak_ciphers = ['RC4', 'DES', 'MD5', 'SHA1', 'NULL', 'EXPORT']
                if any(weak in cipher_name for weak in weak_ciphers):
                    findings.append({
                        'title': 'Weak Cipher Suite',
                        'description': f'Server uses potentially weak cipher: {cipher_name}',
                        'severity': 'medium',
                        'evidence': f'Cipher: {cipher_name}',
                        'scanner': 'ssl',
                        'cwe_reference': 'CWE-326'
                    })
            
            # Check certificate chain (basic)
            if scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(scan_id, 69, 'Validating certificate', 'Validating certificate chain...', 'ssl_scan', 'info')
            elif progress_callback:
                progress_callback('Validating certificate chain...')
            
            # Return certificate metadata
            cert_info = {
                'subject': cert.subject.rfc4514_string(),
                'issuer': issuer,
                'valid_from': not_before.isoformat(),
                'valid_to': not_after.isoformat(),
                'days_until_expiry': days_until_expiry,
                'san_names': san_names,
                'tls_version': version,
                'cipher': cipher[0] if cipher else None
            }
            
            if scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(scan_id, 70, 'SSL/TLS analysis completed', 'SSL/TLS certificate analysis completed', 'ssl_scan', 'success')
            elif progress_callback:
                progress_callback('SSL/TLS analysis completed')
            
            # Store cert_info for metadata (will be handled by caller)
            self.last_cert_info = cert_info
            
            return findings
            
        except socket.timeout:
            findings.append({
                'title': 'SSL Connection Timeout',
                'description': f'Connection to {hostname}:{port} timed out',
                'severity': 'info',
                'evidence': 'Connection timeout',
                'scanner': 'ssl'
            })
            return findings
        except ssl.SSLError as e:
            findings.append({
                'title': 'SSL Connection Error',
                'description': f'SSL connection failed: {str(e)}',
                'severity': 'medium',
                'evidence': str(e),
                'scanner': 'ssl'
            })
            return findings
        except Exception as e:
            logger.error(f"SSL scan failed for {hostname}:{port}: {str(e)}")
            findings.append({
                'title': 'SSL Scan Error',
                'description': f'SSL scan failed: {str(e)}',
                'severity': 'info',
                'evidence': str(e),
                'scanner': 'ssl'
            })
            return findings
    
    def get_cert_info(self) -> Optional[Dict[str, Any]]:
        """Get the last certificate information."""
        return getattr(self, 'last_cert_info', None)

