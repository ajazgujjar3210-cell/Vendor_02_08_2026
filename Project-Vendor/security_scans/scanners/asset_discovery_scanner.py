"""
Asset Discovery Scanner implementation.
"""
import subprocess
import shutil
import os
import json
import logging
from typing import List, Dict, Any, Optional, Callable, Set
import re

logger = logging.getLogger(__name__)

# Import here to avoid circular imports
try:
    from security_scans.services.scan_service import ScanService
    SCAN_SERVICE_AVAILABLE = True
except ImportError:
    SCAN_SERVICE_AVAILABLE = False


class AssetDiscoveryScanner:
    """Asset discovery scanner."""
    
    def __init__(self):
        """Initialize asset discovery scanner."""
        self.discovered_assets: Set[str] = set()
        self.subfinder_path = self._find_subfinder()
    
    def _find_subfinder(self) -> Optional[str]:
        """
        Find subfinder binary in system PATH or common locations.
        
        Returns:
            Path to subfinder binary or None if not found
        """
        # Check if subfinder is in PATH
        subfinder_path = shutil.which('subfinder')
        if subfinder_path:
            logger.info(f"Found subfinder at: {subfinder_path}")
            return subfinder_path
        
        # Check common installation locations
        common_paths = [
            '/usr/local/bin/subfinder',
            '/usr/bin/subfinder',
            'C:\\Program Files\\subfinder\\subfinder.exe',
            'C:\\Windows\\System32\\subfinder.exe',
        ]
        
        for path in common_paths:
            if os.path.exists(path) and os.access(path, os.X_OK):
                logger.info(f"Found subfinder at: {path}")
                return path
        
        logger.warning("subfinder not found in PATH or common locations")
        return None
    
    def _check_subfinder_installed(self) -> bool:
        """
        Check if subfinder is installed and accessible.
        
        Returns:
            True if subfinder is available, False otherwise
        """
        if not self.subfinder_path:
            return False
        
        try:
            # Test subfinder by running version command
            result = subprocess.run(
                [self.subfinder_path, '-version'],
                capture_output=True,
                timeout=5,
                text=True
            )
            return result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError, OSError) as e:
            logger.warning(f"subfinder check failed: {str(e)}")
            return False
    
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
    
    def scan(self, domain: str, progress_callback: Optional[Callable] = None, 
             scan_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Discover assets (subdomains/domains) using the configured asset discovery engine.
        
        Args:
            domain: Base domain to discover assets for
            progress_callback: Optional callback function for progress updates
            scan_id: Optional scan ID for progress updates
            
        Returns:
            List of findings
        """
        findings = []
        self.discovered_assets.clear()
        
        # Clean domain
        domain = self._clean_domain(domain)
        
        if progress_callback:
            progress_callback(f'Starting asset discovery for {domain}...')
        
        # Check if subfinder is installed
        if not self._check_subfinder_installed():
            technical_msg = 'subfinder is not installed or not accessible. Please install subfinder to use asset discovery scans.'
            user_msg = 'Asset discovery component is not available. Please contact your administrator to enable asset discovery.'
            logger.error(technical_msg)
            
            if scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(
                    scan_id, 50,
                    'Asset discovery unavailable',
                    user_msg,
                    'asset_discovery_scan',
                    'error'
                )
            
            findings.append({
                'title': 'Asset Discovery Unavailable',
                'description': user_msg,
                'severity': 'info',
                'evidence': 'Asset discovery dependency missing',
                'scanner': 'asset_discovery',
                'remediation': 'Install or configure the asset discovery dependency on the scanner host.'
            })
            return findings
        
        # Run asset discovery
        if scan_id and SCAN_SERVICE_AVAILABLE:
            ScanService.update_progress(
                scan_id, 20,
                'Running asset discovery scan',
                f'Discovering assets for {domain}...',
                'asset_discovery_scan',
                'info'
            )
        elif progress_callback:
            progress_callback(f'Running asset discovery for {domain}...')
        
        try:
            # Run subfinder with JSON output
            # Use -silent to reduce noise, -json for structured output
            cmd = [
                self.subfinder_path,
                '-d', domain,
                '-silent',
                '-json'
            ]
            
            logger.info(f"Running subfinder command: {' '.join(cmd)}")
            
            # Execute subfinder with timeout (10 minutes max)
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1
            )
            
            # Read output line by line
            assets_found = 0
            for line in process.stdout:
                line = line.strip()
                if not line:
                    continue
                
                try:
                    # Parse JSON output from subfinder
                    asset_data = json.loads(line)
                    # subfinder JSON output typically has 'host' field
                    asset = asset_data.get('host') or asset_data.get('domain') or asset_data.get('subdomain')
                    if asset:
                        asset = asset.strip().lower()
                        if asset and asset not in self.discovered_assets:
                            self.discovered_assets.add(asset)
                            assets_found += 1
                            
                            # Update progress every 10 assets
                            if assets_found % 10 == 0:
                                if scan_id and SCAN_SERVICE_AVAILABLE:
                                    progress = min(90, 20 + int((assets_found / 100) * 70))
                                    ScanService.update_progress(
                                        scan_id, progress,
                                        'Discovering assets',
                                        f'Found {assets_found} assets so far...',
                                        'asset_discovery_scan',
                                        'info'
                                    )
                                elif progress_callback:
                                    progress_callback(f'Found {assets_found} assets so far...')
                except json.JSONDecodeError:
                    # If line is not JSON, try to extract domain/subdomain from plain text
                    line = line.strip()
                    if line and '.' in line:
                        # Basic validation: looks like a domain
                        if re.match(r'^[a-zA-Z0-9]([a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?(\.[a-zA-Z0-9]([a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?)*\.[a-zA-Z]{2,}$', line):
                            if line.lower() not in self.discovered_assets:
                                self.discovered_assets.add(line.lower())
                                assets_found += 1
            
            # Wait for process to complete
            process.wait(timeout=600)  # 10 minute timeout
            
            if process.returncode != 0:
                stderr = process.stderr.read() if process.stderr else ''
                technical_error = f'subfinder exited with code {process.returncode}'
                if stderr:
                    technical_error += f': {stderr[:200]}'
                logger.warning(technical_error)
                
                # Don't fail the scan if subfinder returns non-zero, just log warning
                if not self.discovered_assets:
                    findings.append({
                        'title': 'Asset Discovery Warning',
                        'description': 'The asset discovery engine encountered an issue and no assets were discovered.',
                        'severity': 'info',
                        'evidence': f'Asset discovery engine exit code: {process.returncode}',
                        'scanner': 'asset_discovery'
                    })
        
        except subprocess.TimeoutExpired:
            logger.warning(f"subfinder timed out for {domain}")
            if scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(
                    scan_id, 90,
                    'Asset discovery timeout',
                    'Asset discovery scan timed out, but processing discovered assets...',
                    'asset_discovery_scan',
                    'warning'
                )
            findings.append({
                'title': 'Asset Discovery Timeout',
                'description': f'Asset discovery scan timed out for {domain}. Processing {len(self.discovered_assets)} assets discovered so far.',
                'severity': 'info',
                'evidence': 'Asset discovery execution timeout',
                'scanner': 'asset_discovery'
            })
            # Kill the process
            try:
                process.kill()
            except:
                pass
        
        except Exception as e:
            error_msg = f'Error running asset discovery: {str(e)}'
            logger.error(f'Error running subfinder: {str(e)}', exc_info=True)
            
            if scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(
                    scan_id, 50,
                    'Asset discovery error',
                    error_msg,
                    'asset_discovery_scan',
                    'error'
                )
            
            findings.append({
                'title': 'Asset Discovery Error',
                'description': error_msg,
                'severity': 'info',
                'evidence': str(e),
                'scanner': 'asset_discovery'
            })
        
        # Create summary finding
        if self.discovered_assets:
            assets_list = sorted(list(self.discovered_assets))
            findings.append({
                'title': f'Discovered {len(assets_list)} assets',
                'description': f'Found {len(assets_list)} assets (subdomains/domains): {", ".join(assets_list[:20])}{"..." if len(assets_list) > 20 else ""}',
                'severity': 'info',
                'evidence': f'Asset discovery found {len(assets_list)} unique assets',
                'scanner': 'asset_discovery'
            })
            
            if scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(
                    scan_id, 95,
                    'Asset discovery completed',
                    f'Successfully discovered {len(assets_list)} assets',
                    'asset_discovery_scan',
                    'success'
                )
        else:
            if scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(
                    scan_id, 90,
                    'No assets discovered',
                    'No assets were discovered for this domain',
                    'asset_discovery_scan',
                    'info'
                )
        
        if progress_callback:
            progress_callback(f'Asset discovery completed. Found {len(self.discovered_assets)} assets')
        
        return findings
    
    def get_discovered_assets(self) -> List[str]:
        """Get list of discovered assets."""
        return sorted(list(self.discovered_assets))

