"""
Subdomain Enumeration Scanner implementation.
"""
try:
    import dns.resolver
    import dns.exception
    DNS_AVAILABLE = True
except ImportError:
    DNS_AVAILABLE = False

import requests
from typing import List, Dict, Any, Optional, Callable, Set
import logging
import re

logger = logging.getLogger(__name__)

# Import here to avoid circular imports
try:
    from security_scans.services.scan_service import ScanService
    SCAN_SERVICE_AVAILABLE = True
except ImportError:
    SCAN_SERVICE_AVAILABLE = False


class SubdomainScanner:
    """Subdomain enumeration scanner."""
    
    # Common subdomain wordlist (truncated for brevity - in production, use a larger list)
    COMMON_SUBDOMAINS = [
        'www', 'mail', 'ftp', 'localhost', 'webmail', 'smtp', 'pop', 'ns1', 'webdisk',
        'ns2', 'cpanel', 'whm', 'autodiscover', 'autoconfig', 'm', 'imap', 'test',
        'ns', 'blog', 'pop3', 'dev', 'www2', 'admin', 'forum', 'news', 'vpn', 'ns3',
        'mail2', 'new', 'mysql', 'old', 'lists', 'support', 'mobile', 'mx', 'static',
        'docs', 'beta', 'shop', 'api', 'secure', 'demo', 'cp', 'calendar', 'wiki',
        'media', 'email', 'images', 'img', 'www1', 'intranet', 'portal', 'video',
        'sip', 'dns2', 'api1', 'www3', 'dns1', 'search', 'staging', 'server', 'mx1',
        'chat', 'wap', 'my', 'svn', 'mail1', 'sites', 'proxy', 'ads', 'host', 'cms',
        'backup', 'mx2', 'static2', 'ns4', 'www4', 'admin2', 'server2', 'blog2',
        'mx3', 'mail3', 'ns5', 'www5', 'secure2', 'vpn2', 'mail4', 'ns6', 'www6',
        'test2', 'dev2', 'staging2', 'api2', 'cdn', 'cdn2', 'origin', 'edge', 'lb',
        'loadbalancer', 'app', 'app1', 'app2', 'web', 'web1', 'web2', 'db', 'db1',
        'db2', 'redis', 'cache', 'cache1', 'monitor', 'monitoring', 'stats', 'stats1',
        'analytics', 'tracking', 'track', 'logs', 'log', 'status', 'health', 'ping',
        'git', 'github', 'gitlab', 'jenkins', 'ci', 'cd', 'build', 'deploy', 'staging',
        'prod', 'production', 'live', 'preprod', 'pre-prod', 'qa', 'quality', 'test',
        'testing', 'dev', 'development', 'stg', 'stage', 'demo', 'sandbox', 'playground'
    ]
    
    def __init__(self):
        """Initialize subdomain scanner."""
        self.discovered_subdomains: Set[str] = set()
    
    def scan(self, domain: str, progress_callback: Optional[Callable] = None, 
             use_wordlist: bool = True, use_crt: bool = True, scan_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Enumerate subdomains using multiple techniques.
        
        Args:
            domain: Base domain to enumerate
            progress_callback: Optional callback function for progress updates
            use_wordlist: Whether to use DNS brute-forcing
            use_crt: Whether to use Certificate Transparency logs
            
        Returns:
            List of findings
        """
        findings = []
        self.discovered_subdomains.clear()
        
        # Clean domain (remove protocol, www, etc.)
        domain = self._clean_domain(domain)
        
        if progress_callback:
            progress_callback(f'Starting subdomain enumeration for {domain}...')
        
        # Method 1: Certificate Transparency logs
        if use_crt:
            if scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(scan_id, 82, 'Checking Certificate Transparency logs', 'Querying crt.sh for subdomains...', 'subdomain_scan', 'info')
            elif progress_callback:
                progress_callback('Checking Certificate Transparency logs...')
            crt_subdomains = self._enumerate_via_crt(domain, progress_callback, scan_id)
            self.discovered_subdomains.update(crt_subdomains)
            if crt_subdomains:
                findings.append({
                    'title': f'Discovered {len(crt_subdomains)} subdomains via Certificate Transparency',
                    'description': f'Found subdomains: {", ".join(sorted(crt_subdomains)[:10])}{"..." if len(crt_subdomains) > 10 else ""}',
                    'severity': 'info',
                    'evidence': f'CT logs enumeration found {len(crt_subdomains)} subdomains',
                    'scanner': 'subdomain'
                })
        
        # Method 2: DNS brute-forcing
        if use_wordlist:
            if not DNS_AVAILABLE:
                findings.append({
                    'title': 'DNS Enumeration Unavailable',
                    'description': 'dnspython library not installed. Install with: pip install dnspython',
                    'severity': 'info',
                    'evidence': 'DNS enumeration skipped',
                    'scanner': 'subdomain'
                })
            else:
                if scan_id and SCAN_SERVICE_AVAILABLE:
                    ScanService.update_progress(scan_id, 85, 'DNS enumeration', f'Brute-forcing DNS with {len(self.COMMON_SUBDOMAINS)} common subdomains...', 'subdomain_scan', 'info')
                elif progress_callback:
                    progress_callback(f'Brute-forcing DNS with {len(self.COMMON_SUBDOMAINS)} common subdomains...')
                dns_subdomains = self._enumerate_via_dns(domain, progress_callback, scan_id)
                self.discovered_subdomains.update(dns_subdomains)
                if dns_subdomains:
                    findings.append({
                        'title': f'Discovered {len(dns_subdomains)} subdomains via DNS enumeration',
                        'description': f'Found subdomains: {", ".join(sorted(dns_subdomains)[:10])}{"..." if len(dns_subdomains) > 10 else ""}',
                        'severity': 'info',
                        'evidence': f'DNS enumeration found {len(dns_subdomains)} subdomains',
                        'scanner': 'subdomain'
                    })
        
        # Check for subdomain takeover vulnerabilities
        if scan_id and SCAN_SERVICE_AVAILABLE:
            ScanService.update_progress(scan_id, 88, 'Checking subdomain takeover', 'Analyzing discovered subdomains for takeover vulnerabilities...', 'subdomain_scan', 'info')
        elif progress_callback:
            progress_callback('Checking for subdomain takeover vulnerabilities...')
        
        takeover_findings = self._check_subdomain_takeover(domain, self.discovered_subdomains, progress_callback)
        findings.extend(takeover_findings)
        
        if progress_callback:
            progress_callback(f'Subdomain enumeration completed. Found {len(self.discovered_subdomains)} subdomains')
        
        return findings
    
    def _clean_domain(self, domain: str) -> str:
        """Clean domain name."""
        # Remove protocol
        domain = re.sub(r'^https?://', '', domain)
        # Remove www
        domain = re.sub(r'^www\.', '', domain)
        # Remove path
        domain = domain.split('/')[0]
        # Remove port
        domain = domain.split(':')[0]
        return domain.strip().lower()
    
    def _enumerate_via_crt(self, domain: str, progress_callback: Optional[Callable] = None, scan_id: Optional[int] = None) -> Set[str]:
        """Enumerate subdomains via Certificate Transparency logs."""
        subdomains = set()
        
        try:
            # Use crt.sh API with shorter timeout
            url = f'https://crt.sh/?q=%.{domain}&output=json'
            response = requests.get(url, timeout=10, verify=True)
            
            if response.status_code == 200:
                data = response.json()
                for entry in data:
                    name_value = entry.get('name_value', '')
                    # Extract subdomains
                    for name in name_value.split('\n'):
                        name = name.strip().lower()
                        if name and name.endswith(f'.{domain}') and name != domain:
                            subdomain = name.replace(f'.{domain}', '')
                            if subdomain and '.' not in subdomain:  # Simple subdomain only
                                subdomains.add(subdomain)
                                if scan_id and SCAN_SERVICE_AVAILABLE and len(subdomains) % 10 == 0:
                                    ScanService.update_progress(scan_id, 83, 'CT logs enumeration', f'Found {len(subdomains)} subdomains via CT logs...', 'subdomain_scan', 'info')
                                elif progress_callback and len(subdomains) % 10 == 0:
                                    progress_callback(f'Found {len(subdomains)} subdomains via CT logs...')
        except requests.exceptions.Timeout:
            logger.warning(f"CT logs enumeration timed out for {domain}")
        except requests.exceptions.RequestException as e:
            logger.warning(f"CT logs enumeration failed for {domain}: {str(e)}")
        except Exception as e:
            logger.warning(f"CT logs enumeration failed: {str(e)}")
        
        return subdomains
    
    def _enumerate_via_dns(self, domain: str, progress_callback: Optional[Callable] = None, scan_id: Optional[int] = None) -> Set[str]:
        """Enumerate subdomains via DNS brute-forcing."""
        subdomains = set()
        
        if not DNS_AVAILABLE:
            logger.warning("dnspython not available, skipping DNS enumeration")
            return subdomains
        
        resolver = dns.resolver.Resolver()
        resolver.timeout = 1  # Reduced timeout
        resolver.lifetime = 1  # Reduced lifetime
        
        # Limit to first 50 subdomains to prevent hanging
        subdomains_to_check = self.COMMON_SUBDOMAINS[:50]
        
        for idx, subdomain in enumerate(subdomains_to_check):
            try:
                full_domain = f'{subdomain}.{domain}'
                resolver.resolve(full_domain, 'A')
                subdomains.add(subdomain)
                
                if scan_id and SCAN_SERVICE_AVAILABLE and (idx + 1) % 10 == 0:
                    progress = 85 + int((idx + 1) / len(subdomains_to_check) * 3)
                    ScanService.update_progress(scan_id, progress, 'DNS enumeration', f'Checked {idx + 1}/{len(subdomains_to_check)} subdomains...', 'subdomain_scan', 'info')
                elif progress_callback and (idx + 1) % 20 == 0:
                    progress_callback(f'Checked {idx + 1}/{len(subdomains_to_check)} subdomains...')
            except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer, dns.exception.Timeout):
                pass
            except Exception as e:
                logger.debug(f"DNS query failed for {subdomain}.{domain}: {str(e)}")
        
        return subdomains
    
    def _check_subdomain_takeover(self, domain: str, subdomains: Set[str], 
                                   progress_callback: Optional[Callable] = None) -> List[Dict[str, Any]]:
        """Check for subdomain takeover vulnerabilities."""
        findings = []
        
        if not DNS_AVAILABLE:
            return findings
        
        # Common CNAME patterns that indicate potential takeover
        takeover_indicators = [
            'github.io', 'herokuapp.com', 'azurewebsites.net', 'cloudfront.net',
            's3.amazonaws.com', 'fastly.com', 'shopify.com', 'tumblr.com',
            'wordpress.com', 'ghost.io', 'helprace.com', 'helpscoutdocs.com'
        ]
        
        resolver = dns.resolver.Resolver()
        resolver.timeout = 2
        resolver.lifetime = 2
        
        for subdomain in list(subdomains)[:20]:  # Limit to first 20 for performance
            try:
                full_domain = f'{subdomain}.{domain}'
                cname_records = resolver.resolve(full_domain, 'CNAME')
                for rdata in cname_records:
                    cname_target = str(rdata.target).rstrip('.')
                    for indicator in takeover_indicators:
                        if indicator in cname_target.lower():
                            findings.append({
                                'title': f'Potential Subdomain Takeover: {full_domain}',
                                'description': f'Subdomain {full_domain} points to {cname_target}, which may be vulnerable to takeover',
                                'severity': 'high',
                                'evidence': f'CNAME: {cname_target}',
                                'scanner': 'subdomain',
                                'cwe_reference': 'CWE-922'
                            })
                            break
            except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer, dns.exception.Timeout):
                pass
            except Exception as e:
                logger.debug(f"CNAME check failed for {subdomain}.{domain}: {str(e)}")
        
        return findings
    
    def get_discovered_subdomains(self) -> List[str]:
        """Get list of discovered subdomains."""
        return sorted(list(self.discovered_subdomains))

