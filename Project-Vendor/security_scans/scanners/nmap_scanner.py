"""
Network scanner implementation with multi-phase scanning.
"""
import nmap
from typing import List, Dict, Any, Optional, Callable
import logging

logger = logging.getLogger(__name__)

# Import here to avoid circular imports
try:
    from security_scans.services.scan_service import ScanService
    SCAN_SERVICE_AVAILABLE = True
except ImportError:
    SCAN_SERVICE_AVAILABLE = False


class NMAPScanner:
    """Network scanner with multi-phase support."""
    
    def __init__(self):
        """Initialize network scanner."""
        try:
            self.nm = nmap.PortScanner()
        except Exception as e:
            logger.error(f"Failed to initialize network scanner: {str(e)}")
            self.nm = None
    
    def scan(self, target: str, quick: bool = False, deep: bool = False, 
             progress_callback: Optional[Callable] = None, scan_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Perform comprehensive network scan with multiple phases.
        
        Args:
            target: Target host or IP address
            quick: Whether to perform quick scan (top 1000 ports)
            deep: Whether to perform deep scan (OS detection, NSE scripts)
            progress_callback: Optional callback function for progress updates
            
        Returns:
            List of findings
        """
        if not self.nm:
            return []
        
        findings = []
        
        try:
            # Phase 1: Host Discovery (progress 90-99% for port/service detection phase; 100% only when scan is completed)
            if scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(scan_id, 90, 'Discovering hosts', f'Discovering hosts for {target}...', 'nmap_scan', 'info')
            elif progress_callback:
                progress_callback('Discovering hosts...')
            
            if quick:
                # Quick scan: Host discovery + fast port scan
                if scan_id and SCAN_SERVICE_AVAILABLE:
                    ScanService.update_progress(scan_id, 91, 'Running quick port scan', f'Scanning top 1000 ports on {target}...', 'nmap_scan', 'info')
                elif progress_callback:
                    progress_callback('Running quick port scan (top 1000 ports)...')
                self.nm.scan(target, arguments='-F --top-ports 1000')
            else:
                # Phase 2: Comprehensive Port Scan
                if scan_id and SCAN_SERVICE_AVAILABLE:
                    ScanService.update_progress(scan_id, 91, 'Running comprehensive port scan', f'Scanning all ports on {target}... This may take several minutes.', 'nmap_scan', 'info')
                elif progress_callback:
                    progress_callback('Running comprehensive port scan (all ports)...')
                self.nm.scan(target, arguments='-p-')
            
            # Phase 3: Service Version Detection (90-99% range; 100% only when full scan is completed)
            if not quick:
                if scan_id and SCAN_SERVICE_AVAILABLE:
                    ScanService.update_progress(scan_id, 92, 'Detecting service versions', f'Detecting service versions on open ports...', 'nmap_scan', 'info')
                elif progress_callback:
                    progress_callback('Detecting service versions...')
                self.nm.scan(target, arguments='-sV')
            
            # Phase 4: OS Detection (deep scans only)
            if deep and not quick:
                if scan_id and SCAN_SERVICE_AVAILABLE:
                    ScanService.update_progress(scan_id, 93, 'Detecting operating system', 'Attempting OS fingerprinting...', 'nmap_scan', 'info')
                elif progress_callback:
                    progress_callback('Detecting operating system...')
                try:
                    self.nm.scan(target, arguments='-O')
                    if scan_id and SCAN_SERVICE_AVAILABLE:
                        ScanService.update_progress(scan_id, 94, 'OS detection completed', 'OS fingerprinting completed', 'nmap_scan', 'success')
                except Exception as e:
                    logger.warning(f"OS detection failed: {str(e)}")
                    if scan_id and SCAN_SERVICE_AVAILABLE:
                        ScanService.update_progress(scan_id, 94, 'OS detection failed', 'OS detection failed (may require root privileges)', 'nmap_scan', 'warning')
                    elif progress_callback:
                        progress_callback('OS detection failed (may require root privileges)')
            
            # Phase 5: NSE Script Scanning (deep scans only)
            if deep and not quick:
                if scan_id and SCAN_SERVICE_AVAILABLE:
                    ScanService.update_progress(scan_id, 95, 'Running vulnerability scripts', 'Running NSE vulnerability detection scripts...', 'nmap_scan', 'info')
                elif progress_callback:
                    progress_callback('Running vulnerability scripts...')
                try:
                    self.nm.scan(target, arguments='--script=vuln,default,safe')
                    if scan_id and SCAN_SERVICE_AVAILABLE:
                        ScanService.update_progress(scan_id, 96, 'Vulnerability scripts completed', 'NSE script scanning completed', 'nmap_scan', 'success')
                except Exception as e:
                    logger.warning(f"NSE script scan failed: {str(e)}")
                    if scan_id and SCAN_SERVICE_AVAILABLE:
                        ScanService.update_progress(scan_id, 96, 'Vulnerability scripts failed', f'NSE script scan failed: {str(e)}', 'nmap_scan', 'warning')
            
            # Phase 6: UDP Scanning (deep scans only, common ports)
            if deep and not quick:
                if scan_id and SCAN_SERVICE_AVAILABLE:
                    ScanService.update_progress(scan_id, 97, 'Scanning UDP ports', 'Scanning common UDP ports...', 'nmap_scan', 'info')
                elif progress_callback:
                    progress_callback('Scanning common UDP ports...')
                try:
                    # Scan common UDP ports
                    common_udp_ports = '53,67,68,69,123,161,162,389,636,1434,1900,4500,4789'
                    self.nm.scan(target, arguments=f'-sU -p {common_udp_ports}')
                    if scan_id and SCAN_SERVICE_AVAILABLE:
                        ScanService.update_progress(scan_id, 98, 'UDP scan completed', 'UDP port scanning completed', 'nmap_scan', 'success')
                except Exception as e:
                    logger.warning(f"UDP scan failed: {str(e)}")
                    if scan_id and SCAN_SERVICE_AVAILABLE:
                        ScanService.update_progress(scan_id, 98, 'UDP scan failed', f'UDP scan failed: {str(e)}', 'nmap_scan', 'warning')
            
            # Process results
            if scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(scan_id, 99, 'Processing scan results', 'Analyzing scan results and identifying findings...', 'nmap_scan', 'info')
            elif progress_callback:
                progress_callback('Processing scan results...')
            
            for host in self.nm.all_hosts():
                host_info = {}
                
                # Get OS information if available
                if 'osmatch' in self.nm[host]:
                    os_matches = self.nm[host]['osmatch']
                    if os_matches:
                        host_info['os'] = os_matches[0].get('name', 'Unknown')
                        if progress_callback:
                            progress_callback(f'Detected OS: {host_info["os"]}')
                
                # Process protocols
                for proto in self.nm[host].all_protocols():
                    ports = list(self.nm[host][proto].keys())
                    
                    for port in ports:
                        port_info = self.nm[host][proto][port]
                        state = port_info.get('state', 'unknown')
                        
                        if progress_callback:
                            progress_callback(f'Scanning port {port}/{proto}...')
                        
                        if state == 'open':
                            service = port_info.get('name', 'unknown')
                            product = port_info.get('product', '')
                            version = port_info.get('version', '')
                            extrainfo = port_info.get('extrainfo', '')
                            
                            # Build service description
                            service_desc = service
                            if product:
                                service_desc += f' {product}'
                            if version:
                                service_desc += f' {version}'
                            if extrainfo:
                                service_desc += f' ({extrainfo})'
                            
                            if scan_id and SCAN_SERVICE_AVAILABLE:
                                ScanService.update_progress(
                                    scan_id, 99, 
                                    f'Found open port: {port}/{proto}', 
                                    f'Detected service: {service_desc} on port {port}/{proto}',
                                    'nmap_scan', 'success'
                                )
                            elif progress_callback:
                                progress_callback(f'Detected service: {service_desc} on port {port}')
                            
                            # Determine severity based on port and service
                            severity = self._determine_severity(port, service, product)
                            
                            finding = {
                                'title': f'Open Port: {port}/{proto} ({service_desc})',
                                'description': f'Port {port}/{proto} is open with service {service_desc}',
                                'severity': severity,
                                'evidence': f'Port scan result: {state}. Service: {service_desc}',
                                'scanner': 'nmap'
                            }
                            
                            # Add CVE information if available from NSE scripts
                            if 'script' in port_info:
                                script_output = port_info['script']
                                cves = self._extract_cves(script_output)
                                if cves:
                                    finding['cwe_reference'] = ', '.join(cves)
                                    finding['description'] += f' CVEs: {", ".join(cves)}'
                            
                            findings.append(finding)
                        
                        elif state == 'filtered':
                            if progress_callback:
                                progress_callback(f'Port {port}/{proto} is filtered')
            
            # Port scanning complete - progress stays at 99%; 100% is set only when full scan is completed (complete_scan)
            if scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(scan_id, 99, 'Network scan completed', f'Network scan completed. Found {len(findings)} open ports', 'nmap_scan', 'success')
            elif progress_callback:
                progress_callback(f'Network scan completed. Found {len(findings)} open ports')
            
        except Exception as e:
            logger.error(f"Network scan failed: {str(e)}")
            if progress_callback:
                progress_callback(f'Scan error: {str(e)}')
            findings.append({
                'title': 'Scan Error',
                'description': f'Network scan failed: {str(e)}',
                'severity': 'info',
                'evidence': str(e),
                'scanner': 'nmap'
            })
        
        return findings
    
    def _determine_severity(self, port: int, service: str, product: str) -> str:
        """Determine severity based on port, service, and product."""
        # Critical ports
        if port in [135, 139, 445, 1433, 3389]:  # RPC, SMB, MSSQL, RDP
            return 'high'
        
        # Database ports
        if port in [3306, 5432, 27017]:  # MySQL, PostgreSQL, MongoDB
            return 'medium'
        
        # Common web ports
        if port in [80, 443, 8080, 8443]:
            return 'low'
        
        # SSH
        if port == 22:
            return 'medium'
        
        # FTP
        if port in [21, 2121]:
            return 'medium'
        
        # Telnet
        if port == 23:
            return 'high'
        
        # Default
        return 'info'
    
    def _extract_cves(self, script_output: Dict[str, Any]) -> List[str]:
        """Extract CVE references from NSE script output."""
        cves = []
        for script_name, script_data in script_output.items():
            if isinstance(script_data, str):
                # Look for CVE patterns
                import re
                cve_pattern = r'CVE-\d{4}-\d{4,7}'
                found_cves = re.findall(cve_pattern, script_data)
                cves.extend(found_cves)
        return list(set(cves))  # Remove duplicates
