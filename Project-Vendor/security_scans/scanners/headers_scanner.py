"""
Security Headers Scanner implementation.
"""
import requests
from typing import List, Dict, Any, Optional, Callable
import logging

logger = logging.getLogger(__name__)

# Import here to avoid circular imports
try:
    from security_scans.services.scan_service import ScanService
    SCAN_SERVICE_AVAILABLE = True
except ImportError:
    SCAN_SERVICE_AVAILABLE = False


class HeadersScanner:
    """HTTP Security Headers analyzer."""
    
    # Required security headers and their recommended values
    SECURITY_HEADERS = {
        'Content-Security-Policy': {
            'required': True,
            'severity_if_missing': 'high',
            'description': 'Prevents XSS attacks by controlling resource loading',
            'remediation': 'Add Content-Security-Policy header to your web server configuration. Example: Content-Security-Policy: default-src \'self\'; script-src \'self\' \'unsafe-inline\'; style-src \'self\' \'unsafe-inline\'; img-src \'self\' data: https:; font-src \'self\' data:;'
        },
        'Strict-Transport-Security': {
            'required': True,
            'severity_if_missing': 'high',
            'description': 'Forces HTTPS connections (HSTS)',
            'remediation': 'Add Strict-Transport-Security header to your web server configuration. Example: Strict-Transport-Security: max-age=31536000; includeSubDomains; preload. This forces browsers to use HTTPS for all connections.'
        },
        'X-Frame-Options': {
            'required': True,
            'severity_if_missing': 'medium',
            'description': 'Prevents clickjacking attacks',
            'remediation': 'Add X-Frame-Options header to your web server configuration. Recommended value: X-Frame-Options: DENY (or SAMEORIGIN if you need to embed in same-origin frames).'
        },
        'X-Content-Type-Options': {
            'required': True,
            'severity_if_missing': 'medium',
            'description': 'Prevents MIME type sniffing',
            'remediation': 'Add X-Content-Type-Options header to your web server configuration. Recommended value: X-Content-Type-Options: nosniff. This prevents browsers from MIME-sniffing responses.'
        },
        'X-XSS-Protection': {
            'required': False,  # Deprecated but still useful
            'severity_if_missing': 'low',
            'description': 'Legacy XSS protection (deprecated)'
        },
        'Referrer-Policy': {
            'required': False,
            'severity_if_missing': 'low',
            'description': 'Controls referrer information sent'
        },
        'Permissions-Policy': {
            'required': False,
            'severity_if_missing': 'low',
            'description': 'Controls browser features and APIs'
        },
        'Cross-Origin-Embedder-Policy': {
            'required': False,
            'severity_if_missing': 'info',
            'description': 'Isolates document from cross-origin content'
        },
        'Cross-Origin-Opener-Policy': {
            'required': False,
            'severity_if_missing': 'info',
            'description': 'Isolates browsing context'
        },
        'Cross-Origin-Resource-Policy': {
            'required': False,
            'severity_if_missing': 'info',
            'description': 'Prevents cross-origin resource loading'
        }
    }
    
    def scan(self, url: str, progress_callback: Optional[Callable] = None, scan_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Analyze HTTP security headers.
        
        Args:
            url: Target URL
            progress_callback: Optional callback function for progress updates
            
        Returns:
            List of findings
        """
        findings = []
        headers_summary = {}
        
        try:
            if progress_callback:
                progress_callback('Fetching HTTP headers...')
            
            # Ensure URL has protocol
            if not url.startswith(('http://', 'https://')):
                url = 'https://' + url
            
            # Fetch headers
            # Suppress SSL warnings for development
            import urllib3
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
            response = requests.get(url, timeout=10, allow_redirects=True, verify=False)
            headers = response.headers
            
            if progress_callback:
                progress_callback('Analyzing security headers...')
            
            # Check each security header
            for header_name, header_config in self.SECURITY_HEADERS.items():
                header_value = headers.get(header_name, '')
                
                if progress_callback:
                    progress_callback(f'Checking {header_name}...')
                
                headers_summary[header_name] = {
                    'present': bool(header_value),
                    'value': header_value
                }
                
                if not header_value:
                    if header_config['required']:
                        findings.append({
                            'title': f'Missing Security Header: {header_name}',
                            'description': f'{header_config["description"]}. This header is recommended for security.',
                            'severity': header_config['severity_if_missing'],
                            'evidence': f'Header {header_name} is not present in response',
                            'scanner': 'headers',
                            'cwe_reference': 'CWE-693' if 'CSP' in header_name else 'CWE-1021',
                            'remediation': header_config.get('remediation', 'Add the missing security header to your web server configuration.')
                        })
                else:
                    # Validate header values
                    self._validate_header(header_name, header_value, findings)
            
            # Store headers summary for metadata
            self.headers_summary = headers_summary
            
            if scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(scan_id, 80, 'Security headers analysis completed', f'Security headers analysis completed. Found {len(findings)} issues.', 'headers_scan', 'success')
            elif progress_callback:
                progress_callback('Security headers analysis completed')
            
            return findings
            
        except requests.exceptions.SSLError:
            findings.append({
                'title': 'SSL Certificate Error',
                'description': 'Could not verify SSL certificate. Headers scan may be incomplete.',
                'severity': 'warning',
                'evidence': 'SSL verification failed',
                'scanner': 'headers',
                'remediation': 'Ensure your SSL certificate is valid and properly configured. Check certificate expiration and chain of trust.'
            })
            return findings
        except requests.exceptions.Timeout:
            findings.append({
                'title': 'Request Timeout',
                'description': f'Request to {url} timed out',
                'severity': 'info',
                'evidence': 'Connection timeout',
                'scanner': 'headers',
                'remediation': 'Check server availability and network connectivity. Ensure the server is responding within the timeout period.'
            })
            return findings
        except requests.exceptions.RequestException as e:
            logger.error(f"Headers scan failed for {url}: {str(e)}")
            findings.append({
                'title': 'Headers Scan Error',
                'description': f'Failed to fetch headers: {str(e)}',
                'severity': 'info',
                'evidence': str(e),
                'scanner': 'headers',
                'remediation': 'Verify server is accessible and responding. Check firewall rules and server configuration.'
            })
            return findings
    
    def _validate_header(self, header_name: str, header_value: str, findings: List[Dict[str, Any]]):
        """
        Validate specific header values.
        
        Args:
            header_name: Name of the header
            header_value: Value of the header
            findings: List to append findings to
        """
        header_value_lower = header_value.lower()
        
        # Check X-Frame-Options
        if header_name == 'X-Frame-Options':
            if header_value_lower not in ['deny', 'sameorigin']:
                findings.append({
                    'title': 'Weak X-Frame-Options Value',
                    'description': f'X-Frame-Options should be "DENY" or "SAMEORIGIN", found: {header_value}',
                    'severity': 'medium',
                    'evidence': f'Value: {header_value}',
                    'scanner': 'headers',
                    'cwe_reference': 'CWE-1021',
                    'remediation': 'Update X-Frame-Options header value to "DENY" (recommended) or "SAMEORIGIN" if you need to embed pages in same-origin frames.'
                })
        
        # Check Strict-Transport-Security
        elif header_name == 'Strict-Transport-Security':
            if 'max-age' not in header_value_lower:
                findings.append({
                    'title': 'Invalid HSTS Configuration',
                    'description': 'HSTS header missing max-age directive',
                    'severity': 'high',
                    'evidence': f'Value: {header_value}',
                    'scanner': 'headers',
                    'cwe_reference': 'CWE-319',
                    'remediation': 'Update HSTS header to include max-age directive. Recommended: Strict-Transport-Security: max-age=31536000; includeSubDomains; preload'
                })
            elif 'includeSubDomains' not in header_value_lower:
                findings.append({
                    'title': 'HSTS Missing includeSubDomains',
                    'description': 'HSTS should include includeSubDomains directive for better security',
                    'severity': 'low',
                    'evidence': f'Value: {header_value}',
                    'scanner': 'headers',
                    'remediation': 'Add includeSubDomains directive to HSTS header. Update to: Strict-Transport-Security: max-age=31536000; includeSubDomains'
                })
        
        # Check X-Content-Type-Options
        elif header_name == 'X-Content-Type-Options':
            if header_value_lower != 'nosniff':
                findings.append({
                    'title': 'Invalid X-Content-Type-Options Value',
                    'description': f'X-Content-Type-Options should be "nosniff", found: {header_value}',
                    'severity': 'medium',
                    'evidence': f'Value: {header_value}',
                    'scanner': 'headers',
                    'cwe_reference': 'CWE-693',
                    'remediation': 'Update X-Content-Type-Options header value to "nosniff". This prevents browsers from MIME-sniffing responses.'
                })
        
        # Check Content-Security-Policy
        elif header_name == 'Content-Security-Policy':
            if 'unsafe-inline' in header_value_lower or 'unsafe-eval' in header_value_lower:
                findings.append({
                    'title': 'Weak CSP Configuration',
                    'description': 'CSP contains unsafe-inline or unsafe-eval, which reduces security',
                    'severity': 'medium',
                    'evidence': f'Value contains unsafe directives',
                    'scanner': 'headers',
                    'cwe_reference': 'CWE-79',
                    'remediation': 'Remove unsafe-inline and unsafe-eval from CSP. Use nonces or hashes for inline scripts/styles instead. Example: script-src \'self\' \'nonce-{random}\'; style-src \'self\' \'nonce-{random}\';'
                })
    
    def get_headers_summary(self) -> Dict[str, Any]:
        """Get the headers summary."""
        return getattr(self, 'headers_summary', {})

