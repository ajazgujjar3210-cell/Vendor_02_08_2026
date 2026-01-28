"""
ZAP scanner implementation with real-time progress tracking.
"""
from typing import List, Dict, Any, Optional, Callable
import logging
import requests
import time
import subprocess
import os
import sys
import glob
from pathlib import Path

logger = logging.getLogger(__name__)

# Import here to avoid circular imports
try:
    from security_scans.services.scan_service import ScanService
    SCAN_SERVICE_AVAILABLE = True
except ImportError:
    SCAN_SERVICE_AVAILABLE = False


class ZAPScanner:
    """ZAP scanner for web application security scanning with real-time progress."""
    
    def __init__(self, zap_url: str = 'http://localhost:8080', api_key: str = None):
        """
        Initialize ZAP scanner.
        
        Args:
            zap_url: ZAP API URL
            api_key: ZAP API key if required
        """
        self.zap_url = zap_url.rstrip('/')
        self.api_key = api_key
        self.session_name = None
    
    def _check_and_start_zap(self, scan_id: Optional[int] = None) -> bool:
        """
        Check if ZAP is running, and if not, try to start it automatically.
        Includes cleanup of hung processes and robust health checking.
        
        Returns:
            True if ZAP is accessible, False otherwise
        """
        # First, check if ZAP is already accessible
        try:
            response = requests.get(
                f'{self.zap_url}/JSON/core/view/version/',
                timeout=5
            )
            response.raise_for_status()
            logger.info("ZAP is already running and accessible")
            return True
        except Exception:
            # ZAP is not accessible, try to start it
            logger.info("ZAP is not accessible, attempting to start it...")
            
            if scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(
                    scan_id, 30, 
                    'Starting ZAP', 
                    'ZAP is not running. Attempting to start ZAP automatically...', 
                    'zap_scan', 
                    'info'
                )
            
            # Use the robust ensure_zap_running script if available
            project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            ensure_zap_script = os.path.join(project_root, 'scripts', 'ensure_zap_running.sh')
            start_zap_script = os.path.join(project_root, 'start_zap.sh')
            
            # Try robust script first
            if os.path.exists(ensure_zap_script) and os.access(ensure_zap_script, os.X_OK):
                try:
                    logger.info(f"Using robust ZAP health check script: {ensure_zap_script}")
                    result = subprocess.run(
                        ['bash', ensure_zap_script],
                        capture_output=True,
                        text=True,
                        timeout=60,
                        cwd=project_root
                    )
                    
                    if result.returncode == 0:
                        # Wait a moment and verify ZAP is accessible
                        time.sleep(3)
                        for attempt in range(5):
                            try:
                                response = requests.get(
                                    f'{self.zap_url}/JSON/core/view/version/',
                                    timeout=5
                                )
                                response.raise_for_status()
                                logger.info("ZAP started successfully via ensure script")
                                if scan_id and SCAN_SERVICE_AVAILABLE:
                                    ScanService.update_progress(
                                        scan_id, 30, 
                                        'ZAP started', 
                                        'ZAP has been started successfully and is ready for scanning.', 
                                        'zap_scan', 
                                        'success'
                                    )
                                return True
                            except Exception:
                                if attempt < 4:
                                    time.sleep(2)
                                else:
                                    logger.warning("ZAP ensure script ran but ZAP still not accessible")
                    else:
                        logger.warning(f"ZAP ensure script returned non-zero exit code: {result.returncode}")
                        logger.debug(f"Script output: {result.stdout}\n{result.stderr}")
                except subprocess.TimeoutExpired:
                    logger.warning("ZAP ensure script timed out")
                except Exception as e:
                    logger.warning(f"Failed to execute ZAP ensure script: {str(e)}")
            
            # Fallback to regular start script
            if os.path.exists(start_zap_script) and os.access(start_zap_script, os.X_OK):
                try:
                    logger.info(f"Using fallback ZAP start script: {start_zap_script}")
                    # Clean up hung processes first
                    self._cleanup_hung_zap_processes()
                    
                    result = subprocess.run(
                        ['bash', start_zap_script],
                        capture_output=True,
                        text=True,
                        timeout=30
                    )
                    
                    if result.returncode == 0:
                        logger.info("ZAP start script executed successfully")
                        # Wait for ZAP to initialize
                        time.sleep(10)
                        
                        # Check if ZAP is now accessible with retries
                        for attempt in range(6):
                            try:
                                response = requests.get(
                                    f'{self.zap_url}/JSON/core/view/version/',
                                    timeout=5
                                )
                                response.raise_for_status()
                                logger.info("ZAP started successfully and is now accessible")
                                if scan_id and SCAN_SERVICE_AVAILABLE:
                                    ScanService.update_progress(
                                        scan_id, 30, 
                                        'ZAP started', 
                                        'ZAP has been started successfully and is ready for scanning.', 
                                        'zap_scan', 
                                        'success'
                                    )
                                return True
                            except Exception:
                                if attempt < 5:
                                    time.sleep(3)
                                else:
                                    logger.warning("ZAP start script ran but ZAP is still not accessible after waiting")
                    else:
                        logger.warning(f"ZAP start script returned non-zero exit code: {result.returncode}")
                        logger.debug(f"Script output: {result.stdout}\n{result.stderr}")
                except subprocess.TimeoutExpired:
                    logger.warning("ZAP start script timed out")
                except Exception as e:
                    logger.warning(f"Failed to execute ZAP start script: {str(e)}")
            else:
                logger.warning(f"ZAP start script not found at {start_zap_script} or not executable")
            
            # If we get here, ZAP couldn't be started automatically
            return False
    
    def _cleanup_hung_zap_processes(self):
        """Clean up hung ZAP processes on port 8080."""
        try:
            import socket
            # Check if port 8080 is in use
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(1)
            result = sock.connect_ex(('localhost', 8080))
            sock.close()
            
            if result == 0:
                # Port is in use, try to find and kill hung processes
                logger.info("Port 8080 is in use, checking for hung processes...")
                # Use ss/netstat to find PID using port 8080
                try:
                    import subprocess
                    result = subprocess.run(
                        ['ss', '-tlnp'], 
                        capture_output=True, 
                        text=True, 
                        timeout=5
                    )
                    if result.returncode == 0:
                        for line in result.stdout.split('\n'):
                            if ':8080' in line and 'java' in line.lower():
                                # Extract PID if possible
                                import re
                                pid_match = re.search(r'pid=(\d+)', line)
                                if pid_match:
                                    pid = pid_match.group(1)
                                    # Check if it's actually responding
                                    try:
                                        test_response = requests.get(
                                            f'{self.zap_url}/JSON/core/view/version/',
                                            timeout=2
                                        )
                                        test_response.raise_for_status()
                                        # It's responding, don't kill it
                                        continue
                                    except Exception:
                                        # Not responding, might be hung
                                        logger.warning(f"Found potentially hung ZAP process (PID: {pid})")
                                        try:
                                            import os
                                            os.kill(int(pid), 9)
                                            logger.info(f"Killed hung ZAP process (PID: {pid})")
                                            time.sleep(2)
                                        except Exception as e:
                                            logger.debug(f"Could not kill process {pid}: {str(e)}")
                except Exception as e:
                    logger.debug(f"Could not check for hung processes: {str(e)}")
        except Exception as e:
            logger.debug(f"Error during cleanup: {str(e)}")
    
    def scan(self, target_url: str, deep: bool = False, 
             progress_callback: Optional[Callable] = None, scan_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Perform comprehensive ZAP scan with real-time progress.
        
        Args:
            target_url: Target URL to scan
            deep: Whether to perform deep scan (includes AJAX spider and active scan)
            progress_callback: Optional callback function for progress updates
            
        Returns:
            List of findings
        """
        findings = []
        
        try:
            # Ensure URL has protocol
            if not target_url.startswith(('http://', 'https://')):
                target_url = 'https://' + target_url
            
            # Create a new session
            self.session_name = f'scan_{int(time.time())}'
            
            if scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(scan_id, 30, 'Initializing ZAP scanner', f'Connecting to ZAP API at {self.zap_url}...', 'zap_scan', 'info')
            elif progress_callback:
                progress_callback('Initializing ZAP scanner...')
            
            # Stop any existing scans to prevent conflicts
            try:
                self._stop_all_scans()
                # Wait a bit longer for scans to fully stop
                time.sleep(3)
            except Exception as e:
                logger.warning(f"Could not stop existing ZAP scans: {str(e)}")
            
            # Check if ZAP is running, and try to start it if not
            zap_connected = self._check_and_start_zap(scan_id)
            
            # If ZAP still not accessible after auto-start attempt, verify with retry logic
            if not zap_connected:
                max_retries = 3
                retry_delay = 3
                
                for attempt in range(max_retries):
                    try:
                        if attempt > 0:
                            if scan_id and SCAN_SERVICE_AVAILABLE:
                                ScanService.update_progress(scan_id, 30, 'Retrying ZAP connection', f'Retrying connection to ZAP (attempt {attempt + 1}/{max_retries})...', 'zap_scan', 'info')
                            time.sleep(retry_delay)
                        
                        response = requests.get(
                            f'{self.zap_url}/JSON/core/view/version/',
                            timeout=10
                        )
                        response.raise_for_status()
                        zap_connected = True
                        break  # Success, exit retry loop
                    except requests.exceptions.Timeout:
                        if attempt < max_retries - 1:
                            logger.warning(f"ZAP connection timeout (attempt {attempt + 1}/{max_retries}), retrying...")
                            continue
                        else:
                            error_msg = (
                                f'ZAP connection timed out after {max_retries} attempts.\n'
                                'ZAP may be busy processing another scan or still starting up.\n'
                                'Please wait a moment and try again, or manually start ZAP using:\n'
                                'bash start_zap.sh'
                            )
                            if scan_id and SCAN_SERVICE_AVAILABLE:
                                ScanService.update_progress(scan_id, 30, 'ZAP connection timeout', error_msg, 'zap_scan', 'error')
                            raise ConnectionError(f"ZAP connection timed out at {self.zap_url} after {max_retries} attempts")
                    except requests.exceptions.ConnectionError:
                        if attempt < max_retries - 1:
                            logger.warning(f"ZAP connection error (attempt {attempt + 1}/{max_retries}), retrying...")
                            continue
                        else:
                            error_msg = (
                                'ZAP is not accessible at http://localhost:8080.\n'
                                'To fix this, start ZAP manually:\n'
                                '1. Run: bash start_zap.sh (in project root)\n'
                                '2. Or install ZAP and start it manually\n'
                                '3. ZAP must be running on http://localhost:8080'
                            )
                            if scan_id and SCAN_SERVICE_AVAILABLE:
                                ScanService.update_progress(scan_id, 30, 'ZAP not accessible', error_msg, 'zap_scan', 'error')
                            raise ConnectionError(f"ZAP is not accessible at {self.zap_url}. Please start ZAP using 'bash start_zap.sh'")
                    except Exception as e:
                        if attempt < max_retries - 1:
                            logger.warning(f"ZAP connection error (attempt {attempt + 1}/{max_retries}): {str(e)}, retrying...")
                            continue
                        else:
                            error_msg = (
                                f'Failed to connect to ZAP: {str(e)}\n'
                                'To fix: Start ZAP using: bash start_zap.sh'
                            )
                            if scan_id and SCAN_SERVICE_AVAILABLE:
                                ScanService.update_progress(scan_id, 30, 'ZAP connection failed', error_msg, 'zap_scan', 'error')
                            raise ConnectionError(f"Failed to connect to ZAP at {self.zap_url}: {str(e)}")
            
            if not zap_connected:
                raise ConnectionError(f"Failed to connect to ZAP at {self.zap_url} after {max_retries} attempts")
            
            # Phase 1: Spider Scan
            if scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(scan_id, 32, 'Starting spider scan', f'Starting spider scan to crawl {target_url}...', 'zap_scan', 'info')
            elif progress_callback:
                progress_callback('Starting spider scan (crawling website)...')
            
            # Wait a moment to ensure ZAP is ready after stopping previous scans
            time.sleep(2)
            
            spider_scan_id = self._start_spider(target_url)
            if spider_scan_id:
                self._wait_for_spider(spider_scan_id, progress_callback, scan_id)
                # Wait a moment for ZAP to process spider results
                time.sleep(2)
            else:
                error_msg = (
                    'ZAP spider scan failed to start.\n'
                    'ZAP may not be running or may be busy.\n'
                    'To fix: Start ZAP using: bash start_zap.sh\n'
                    'ZAP must be running on http://localhost:8080'
                )
                if scan_id and SCAN_SERVICE_AVAILABLE:
                    ScanService.update_progress(scan_id, 32, 'ZAP spider scan failed', error_msg, 'zap_scan', 'error')
                elif progress_callback:
                    progress_callback('ZAP spider scan failed to start. Please start ZAP using: bash start_zap.sh')
                raise ConnectionError(f"ZAP spider scan failed. ZAP may not be accessible at {self.zap_url}. Please start ZAP using 'bash start_zap.sh'")
            
            # Phase 2: AJAX Spider (for JavaScript-heavy apps, deep scans only)
            if deep:
                if scan_id and SCAN_SERVICE_AVAILABLE:
                    ScanService.update_progress(scan_id, 40, 'Starting AJAX spider', 'Starting AJAX spider for JavaScript-heavy applications...', 'zap_scan', 'info')
                elif progress_callback:
                    progress_callback('Starting AJAX spider (for JavaScript applications)...')
                
                ajax_scan_id = self._start_ajax_spider(target_url)
                if ajax_scan_id:
                    self._wait_for_ajax_spider(ajax_scan_id, progress_callback, scan_id)
                    # Wait a moment for ZAP to process AJAX spider results
                    time.sleep(2)
            
            # Phase 3: Active Scan
            # Ensure URL is in ZAP's site tree before starting active scan
            if not self._is_url_in_site_tree(target_url):
                logger.warning(f"URL {target_url} not in ZAP site tree, attempting to add it...")
                self._add_url_to_site_tree(target_url)
                time.sleep(1)
            
            if scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(scan_id, 45, 'Starting active scan', 'Starting active vulnerability scanning... This may take several minutes.', 'zap_scan', 'info')
            elif progress_callback:
                progress_callback('Starting active vulnerability scan...')
            
            active_scan_id = self._start_active_scan(target_url)
            if active_scan_id and active_scan_id != "0" and active_scan_id != 0:
                self._wait_for_active_scan(active_scan_id, progress_callback, scan_id)
            else:
                error_msg = (
                    'ZAP active scan failed to start.\n'
                    'ZAP may not be running or may be busy.\n'
                    'To fix: Start ZAP using: bash start_zap.sh\n'
                    'ZAP must be running on http://localhost:8080'
                )
                if scan_id and SCAN_SERVICE_AVAILABLE:
                    ScanService.update_progress(scan_id, 45, 'Active scan failed', error_msg, 'zap_scan', 'error')
                elif progress_callback:
                    progress_callback('Active scan failed to start. Please start ZAP using: bash start_zap.sh')
                logger.error(f"ZAP active scan failed. Invalid scan ID: {active_scan_id}")
                raise ConnectionError(f"ZAP active scan failed. ZAP may not be accessible at {self.zap_url}. Please start ZAP using 'bash start_zap.sh'")
            
            # Phase 4: Get Alerts
            if scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(scan_id, 55, 'Collecting results', 'Collecting vulnerability scan results...', 'zap_scan', 'info')
            elif progress_callback:
                progress_callback('Collecting scan results...')
            
            alerts = self._get_alerts()
            
            # Convert alerts to findings
            if scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(scan_id, 56, 'Processing vulnerabilities', f'Processing {len(alerts)} discovered vulnerabilities...', 'zap_scan', 'info')
            elif progress_callback:
                progress_callback(f'Processing {len(alerts)} vulnerabilities...')
            
            for idx, alert in enumerate(alerts):
                if progress_callback and idx % 10 == 0:
                    progress_callback(f'Processing vulnerability {idx + 1}/{len(alerts)}...')
                
                severity_map = {
                    'High': 'high',
                    'Medium': 'medium',
                    'Low': 'low',
                    'Informational': 'info'
                }
                
                risk = alert.get('risk', 'Low')
                severity = severity_map.get(risk, 'low')
                
                # Build evidence
                evidence = f"URL: {alert.get('url', 'N/A')}\n"
                evidence += f"Parameter: {alert.get('param', 'N/A')}\n"
                evidence += f"Attack: {alert.get('attack', 'N/A')}\n"
                if alert.get('evidence'):
                    evidence += f"Evidence: {alert.get('evidence')}"
                
                finding = {
                    'title': alert.get('name', 'Unknown Vulnerability'),
                    'description': alert.get('description', ''),
                    'severity': severity,
                    'evidence': evidence,
                    'cwe_reference': alert.get('cweid', ''),
                    'scanner': 'zap',
                    'remediation': alert.get('solution', '')  # Save solution in remediation field
                }
                
                findings.append(finding)
            
            if scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(scan_id, 60, 'ZAP scan completed', f'ZAP scan completed. Found {len(findings)} vulnerabilities', 'zap_scan', 'success')
            elif progress_callback:
                progress_callback(f'ZAP scan completed. Found {len(findings)} vulnerabilities')
            
            # Cleanup old session files after scan completes
            try:
                logger.info("Cleaning up old ZAP session files after scan completion...")
                self._cleanup_old_sessions(max_file_size_mb=50, days_to_keep=1)
            except Exception as e:
                logger.warning(f"Failed to cleanup ZAP sessions after scan: {str(e)}")
                # Don't fail the scan if cleanup fails
            
        except Exception as e:
            logger.error(f"ZAP scan failed: {str(e)}")
            if progress_callback:
                progress_callback(f'Scan error: {str(e)}')
            # Don't add error finding - let tasks.py handle it silently
            # Re-raise exception so tasks.py can catch and handle gracefully
            raise
        
        return findings
    
    def _start_spider(self, target_url: str) -> Optional[str]:
        """Start ZAP spider scan with retry logic."""
        max_retries = 3
        retry_delay = 3
        
        for attempt in range(max_retries):
            try:
                params = {'url': target_url}
                if self.api_key:
                    params['apikey'] = self.api_key
                
                logger.info(f"Starting ZAP spider scan for URL: {target_url} (attempt {attempt + 1}/{max_retries})")
                
                # Check if ZAP is ready by checking if there are any running scans
                try:
                    check_response = requests.get(
                        f'{self.zap_url}/JSON/spider/view/scans/',
                        timeout=5
                    )
                    if check_response.status_code == 200:
                        running_scans = check_response.json().get('scans', [])
                        running_count = sum(1 for s in running_scans if s.get('state') not in ['FINISHED', 'STOPPED'])
                        if running_count > 0:
                            logger.warning(f"ZAP has {running_count} running spider scans, waiting before starting new one...")
                            time.sleep(5)
                except Exception as e:
                    logger.debug(f"Could not check running scans: {str(e)}")
                
                response = requests.get(
                    f'{self.zap_url}/JSON/spider/action/scan/',
                    params=params,
                    timeout=30  # Increased timeout to 30 seconds
                )
                response.raise_for_status()
                result = response.json()
                
                # Log full response for debugging
                logger.debug(f"ZAP spider scan response: {result}")
                
                # Check for ZAP error messages in response
                if 'code' in result and result.get('code') != 'OK':
                    error_msg = result.get('message', 'Unknown ZAP error')
                    logger.error(f"ZAP API returned error: {error_msg} (code: {result.get('code')})")
                    if attempt < max_retries - 1:
                        logger.warning(f"ZAP spider scan error (attempt {attempt + 1}/{max_retries}), retrying...")
                        time.sleep(retry_delay)
                        continue
                    else:
                        logger.error(f"ZAP spider scan failed after {max_retries} attempts: {error_msg}")
                        return None
                
                scan_id = result.get('scan')
                
                if scan_id is None or scan_id == "0" or scan_id == 0:
                    error_msg = result.get('message', 'Invalid scan ID returned')
                    logger.error(f"ZAP spider scan returned invalid scan ID: {scan_id}, message: {error_msg}, full response: {result}")
                    if attempt < max_retries - 1:
                        logger.warning(f"ZAP spider scan returned invalid scan ID: {scan_id} (attempt {attempt + 1}/{max_retries}), retrying...")
                        time.sleep(retry_delay)
                        continue
                    else:
                        logger.error(f"ZAP spider scan failed to start. Invalid scan ID: {scan_id} after {max_retries} attempts. Response: {result}")
                        return None
                
                logger.info(f"ZAP spider scan started successfully with scan ID: {scan_id}")
                return str(scan_id)
            except requests.exceptions.Timeout:
                if attempt < max_retries - 1:
                    logger.warning(f"ZAP spider scan start timeout (attempt {attempt + 1}/{max_retries}), retrying...")
                    time.sleep(retry_delay)
                    continue
                else:
                    logger.error(f"ZAP spider scan start timed out after {max_retries} attempts")
                    return None
            except requests.exceptions.ConnectionError as e:
                if attempt < max_retries - 1:
                    logger.warning(f"ZAP connection error (attempt {attempt + 1}/{max_retries}): {str(e)}, retrying...")
                    time.sleep(retry_delay)
                    continue
                else:
                    logger.error(f"Failed to connect to ZAP at {self.zap_url}: {str(e)}")
                    logger.error("ZAP is not running. Run 'bash start_zap.sh' to start ZAP")
                    return None
            except Exception as e:
                if attempt < max_retries - 1:
                    logger.warning(f"ZAP spider scan start error (attempt {attempt + 1}/{max_retries}): {str(e)}, retrying...")
                    time.sleep(retry_delay)
                    continue
                else:
                    logger.error(f"Failed to start ZAP spider: {str(e)}")
                    return None
        
        return None
    
    def _wait_for_spider(self, scan_id: str, progress_callback: Optional[Callable] = None, zap_scan_id: Optional[int] = None):
        """Wait for spider scan to complete with progress updates."""
        max_wait = 900  # 15 minutes max (increased to allow standard scans to complete)
        start_time = time.time()
        last_status = -1
        
        while time.time() - start_time < max_wait:
            try:
                params = {'scanId': scan_id}
                if self.api_key:
                    params['apikey'] = self.api_key
                
                response = requests.get(
                    f'{self.zap_url}/JSON/spider/view/status/',
                    params=params,
                    timeout=15
                )
                response.raise_for_status()
                result = response.json()
                status = int(result.get('status', 0))
                
                if status != last_status:
                    if zap_scan_id and SCAN_SERVICE_AVAILABLE:
                        ScanService.update_progress(zap_scan_id, 32 + int(status * 0.08), 'Spider scan in progress', f'Spider scan progress: {status}% - Crawling website...', 'zap_scan', 'info')
                    elif progress_callback:
                        progress_callback(f'Spider scan progress: {status}%')
                    last_status = status
                
                if status >= 100:
                    if zap_scan_id and SCAN_SERVICE_AVAILABLE:
                        ScanService.update_progress(zap_scan_id, 40, 'Spider scan completed', 'Spider scan completed successfully', 'zap_scan', 'success')
                    break
                
                time.sleep(2)
            except Exception as e:
                logger.warning(f"Error checking spider status: {str(e)}")
                time.sleep(2)
    
    def _start_ajax_spider(self, target_url: str) -> Optional[str]:
        """Start ZAP AJAX spider scan."""
        try:
            params = {'url': target_url}
            if self.api_key:
                params['apikey'] = self.api_key
            
            response = requests.get(
                f'{self.zap_url}/JSON/ajaxSpider/action/scan/',
                params=params,
                timeout=10
            )
            response.raise_for_status()
            result = response.json()
            return result.get('scan')
        except requests.exceptions.ConnectionError as e:
            logger.error(f"Failed to connect to ZAP at {self.zap_url}: {str(e)}")
            logger.error("ZAP is not running. Run 'bash start_zap.sh' to start ZAP")
            return None
        except Exception as e:
            logger.error(f"Failed to start ZAP AJAX spider: {str(e)}")
            return None
    
    def _wait_for_ajax_spider(self, scan_id: str, progress_callback: Optional[Callable] = None, zap_scan_id: Optional[int] = None):
        """Wait for AJAX spider scan to complete."""
        max_wait = 1800  # 30 minutes max (increased to allow deep scans to complete)
        start_time = time.time()
        
        while time.time() - start_time < max_wait:
            try:
                params = {}
                if self.api_key:
                    params['apikey'] = self.api_key
                
                response = requests.get(
                    f'{self.zap_url}/JSON/ajaxSpider/view/status/',
                    params=params,
                    timeout=15
                )
                response.raise_for_status()
                result = response.json()
                status = result.get('status', '')
                
                if zap_scan_id and SCAN_SERVICE_AVAILABLE:
                    ScanService.update_progress(zap_scan_id, 40, 'AJAX spider running', f'AJAX spider status: {status}', 'zap_scan', 'info')
                elif progress_callback:
                    progress_callback(f'AJAX spider status: {status}')
                
                if status == 'stopped':
                    if zap_scan_id and SCAN_SERVICE_AVAILABLE:
                        ScanService.update_progress(zap_scan_id, 44, 'AJAX spider completed', 'AJAX spider scan completed', 'zap_scan', 'success')
                    break
                
                time.sleep(3)
            except Exception as e:
                logger.warning(f"Error checking AJAX spider status: {str(e)}")
                time.sleep(3)
    
    def _start_active_scan(self, target_url: str) -> Optional[str]:
        """Start ZAP active scan with retry logic."""
        max_retries = 3
        retry_delay = 3
        
        for attempt in range(max_retries):
            try:
                params = {'url': target_url}
                if self.api_key:
                    params['apikey'] = self.api_key
                
                response = requests.get(
                    f'{self.zap_url}/JSON/ascan/action/scan/',
                    params=params,
                    timeout=20  # Increased timeout from 10 to 20 seconds
                )
                response.raise_for_status()
                result = response.json()
                
                # Check for ZAP error messages in response
                if 'code' in result and result.get('code') != 'OK':
                    error_msg = result.get('message', 'Unknown ZAP error')
                    logger.error(f"ZAP API returned error: {error_msg} (code: {result.get('code')})")
                    if attempt < max_retries - 1:
                        logger.warning(f"ZAP active scan error (attempt {attempt + 1}/{max_retries}), retrying...")
                        time.sleep(retry_delay)
                        continue
                    else:
                        logger.error(f"ZAP active scan failed after {max_retries} attempts: {error_msg}")
                        return None
                
                scan_id = result.get('scan')
                
                # Log the full response for debugging
                logger.debug(f"ZAP active scan response: {result}")
                
                # Check if scan_id is valid (not None, "0", or 0)
                if scan_id is None or scan_id == "0" or scan_id == 0:
                    # Check if there's an error message
                    error_msg = result.get('message', 'Invalid scan ID returned')
                    logger.error(f"ZAP active scan returned invalid scan ID: {scan_id}, message: {error_msg}")
                    if attempt < max_retries - 1:
                        logger.warning(f"ZAP active scan returned invalid scan ID: {scan_id} (attempt {attempt + 1}/{max_retries}), retrying...")
                        time.sleep(retry_delay)
                        continue
                    else:
                        logger.error(f"ZAP active scan failed to start. Invalid scan ID: {scan_id} after {max_retries} attempts. Response: {result}")
                        return None
                
                return str(scan_id)  # Ensure it's a string
            except requests.exceptions.Timeout:
                if attempt < max_retries - 1:
                    logger.warning(f"ZAP active scan start timeout (attempt {attempt + 1}/{max_retries}), retrying...")
                    time.sleep(retry_delay)
                    continue
                else:
                    logger.error(f"ZAP active scan start timed out after {max_retries} attempts")
                    return None
            except requests.exceptions.ConnectionError as e:
                if attempt < max_retries - 1:
                    logger.warning(f"ZAP connection error (attempt {attempt + 1}/{max_retries}): {str(e)}, retrying...")
                    time.sleep(retry_delay)
                    continue
                else:
                    logger.error(f"Failed to connect to ZAP at {self.zap_url}: {str(e)}")
                    logger.error("ZAP is not running. Run 'bash start_zap.sh' to start ZAP")
                    return None
            except Exception as e:
                if attempt < max_retries - 1:
                    logger.warning(f"ZAP active scan start error (attempt {attempt + 1}/{max_retries}): {str(e)}, retrying...")
                    time.sleep(retry_delay)
                    continue
                else:
                    logger.error(f"Failed to start ZAP active scan: {str(e)}")
                    return None
        
        return None
    
    def _stop_all_scans(self):
        """Stop all running ZAP scans (spider and active scans)."""
        try:
            # Stop active scans
            params = {}
            if self.api_key:
                params['apikey'] = self.api_key
            
            try:
                response = requests.get(
                    f'{self.zap_url}/JSON/ascan/action/stopAllScans/',
                    params=params,
                    timeout=10
                )
                response.raise_for_status()
                logger.debug("Stopped all active scans")
            except Exception as e:
                logger.debug(f"Could not stop active scans (may not be running): {str(e)}")
            
            # Stop spider scans
            try:
                response = requests.get(
                    f'{self.zap_url}/JSON/spider/action/stopAllScans/',
                    params=params,
                    timeout=10
                )
                response.raise_for_status()
                logger.debug("Stopped all spider scans")
            except Exception as e:
                logger.debug(f"Could not stop spider scans (may not be running): {str(e)}")
            
            # Wait longer for scans to fully stop and ZAP to be ready
            time.sleep(3)
            
            # Clear ZAP session to start fresh
            try:
                response = requests.get(
                    f'{self.zap_url}/JSON/core/action/newSession/',
                    params=params,
                    timeout=10
                )
                response.raise_for_status()
                logger.debug("Created new ZAP session")
                time.sleep(2)  # Wait for session to initialize
            except Exception as e:
                logger.debug(f"Could not create new ZAP session: {str(e)}")
        except Exception as e:
            logger.warning(f"Error stopping ZAP scans: {str(e)}")
    
    def _is_url_in_site_tree(self, url: str) -> bool:
        """Check if URL is in ZAP's site tree."""
        try:
            params = {}
            if self.api_key:
                params['apikey'] = self.api_key
            
            response = requests.get(
                f'{self.zap_url}/JSON/core/view/urls/',
                params=params,
                timeout=10
            )
            response.raise_for_status()
            result = response.json()
            urls = result.get('urls', [])
            
            # Check if URL or its base is in the site tree
            url_base = url.rstrip('/')
            for site_url in urls:
                if url_base in site_url or site_url in url_base:
                    return True
            return False
        except Exception as e:
            logger.debug(f"Could not check site tree: {str(e)}")
            return False  # Assume not in tree if we can't check
    
    def _add_url_to_site_tree(self, url: str):
        """Add URL to ZAP's site tree by accessing it."""
        try:
            params = {'url': url}
            if self.api_key:
                params['apikey'] = self.api_key
            
            response = requests.get(
                f'{self.zap_url}/JSON/core/action/accessUrl/',
                params=params,
                timeout=15
            )
            response.raise_for_status()
            logger.debug(f"Added URL {url} to ZAP site tree")
        except Exception as e:
            logger.warning(f"Could not add URL to site tree: {str(e)}")
    
    def _wait_for_active_scan(self, scan_id: str, progress_callback: Optional[Callable] = None, zap_scan_id: Optional[int] = None):
        """Wait for active scan to complete with progress updates."""
        # Validate scan_id before proceeding
        if not scan_id or scan_id == "0" or scan_id == 0:
            logger.error(f"Invalid scan_id provided to _wait_for_active_scan: {scan_id}")
            if zap_scan_id and SCAN_SERVICE_AVAILABLE:
                ScanService.update_progress(zap_scan_id, 45, 'Active scan failed', 'Invalid scan ID received from ZAP', 'zap_scan', 'error')
            return
        
        max_wait = 3600  # 60 minutes max (increased to allow active scans to complete fully)
        start_time = time.time()
        last_progress = 0
        consecutive_errors = 0
        max_consecutive_errors = 5
        
        while time.time() - start_time < max_wait:
            try:
                params = {'scanId': scan_id}
                if self.api_key:
                    params['apikey'] = self.api_key
                
                response = requests.get(
                    f'{self.zap_url}/JSON/ascan/view/status/',
                    params=params,
                    timeout=15
                )
                response.raise_for_status()
                result = response.json()
                status = int(result.get('status', 0))
                
                # Reset error counter on successful request
                consecutive_errors = 0
                
                if status != last_progress:
                    if zap_scan_id and SCAN_SERVICE_AVAILABLE:
                        ScanService.update_progress(zap_scan_id, 45 + int(status * 0.1), 'Active scan in progress', f'Active scan progress: {status}% - Testing for vulnerabilities...', 'zap_scan', 'info')
                    elif progress_callback:
                        progress_callback(f'Active scan progress: {status}%')
                    last_progress = status
                
                if status >= 100:
                    if zap_scan_id and SCAN_SERVICE_AVAILABLE:
                        ScanService.update_progress(zap_scan_id, 55, 'Active scan completed', 'Active vulnerability scan completed', 'zap_scan', 'success')
                    break
                
                time.sleep(3)
            except requests.exceptions.HTTPError as e:
                # Check if it's a 400 Bad Request (invalid scan ID)
                if e.response and e.response.status_code == 400:
                    consecutive_errors += 1
                    logger.warning(f"ZAP returned 400 Bad Request for scan ID {scan_id}. This usually means the scan failed to start. Error count: {consecutive_errors}")
                    if consecutive_errors >= max_consecutive_errors:
                        logger.error(f"Too many consecutive errors ({consecutive_errors}) checking active scan status. Stopping wait loop.")
                        if zap_scan_id and SCAN_SERVICE_AVAILABLE:
                            ScanService.update_progress(zap_scan_id, 45, 'Active scan failed', f'ZAP scan ID {scan_id} is invalid. Scan may have failed to start.', 'zap_scan', 'error')
                        break
                else:
                    logger.warning(f"Error checking active scan status: {str(e)}")
                time.sleep(3)
            except Exception as e:
                consecutive_errors += 1
                logger.warning(f"Error checking active scan status: {str(e)}. Error count: {consecutive_errors}")
                if consecutive_errors >= max_consecutive_errors:
                    logger.error(f"Too many consecutive errors ({consecutive_errors}). Stopping wait loop.")
                    if zap_scan_id and SCAN_SERVICE_AVAILABLE:
                        ScanService.update_progress(zap_scan_id, 45, 'Active scan failed', f'Failed to check scan status: {str(e)}', 'zap_scan', 'error')
                    break
                time.sleep(3)
    
    def _get_alerts(self) -> List[Dict]:
        """Get alerts from ZAP."""
        try:
            params = {}
            if self.api_key:
                params['apikey'] = self.api_key
            
            response = requests.get(
                f'{self.zap_url}/JSON/core/view/alerts/',
                params=params,
                timeout=10
            )
            response.raise_for_status()
            result = response.json()
            return result.get('alerts', [])
        except Exception as e:
            logger.error(f"Failed to get ZAP alerts: {str(e)}")
            return []
    
    def _cleanup_old_sessions(self, max_file_size_mb: int = 50, days_to_keep: int = 1):
        """
        Clean up old ZAP session files to free disk space.
        
        Args:
            max_file_size_mb: Maximum file size in MB (files larger than this will be deleted)
            days_to_keep: Keep files from last N days
        """
        try:
            zap_session_dir = Path.home() / '.ZAP' / 'session'
            if not zap_session_dir.exists():
                logger.debug("ZAP session directory not found, skipping cleanup")
                return
            
            # Get current session name if ZAP is running
            current_session = None
            try:
                response = requests.get(
                    f'{self.zap_url}/JSON/core/view/sessionLocation/',
                    timeout=5
                )
                if response.status_code == 200:
                    session_path = response.json().get('sessionLocation', '')
                    if session_path:
                        current_session = Path(session_path).stem
            except Exception:
                pass  # ZAP might not be running, that's okay
            
            deleted_count = 0
            freed_space = 0
            
            # Find all session files
            session_files = []
            for pattern in ['*.data', '*.log', '*.backup', '*.script', '*.properties', '*.tmp']:
                session_files.extend(zap_session_dir.glob(pattern))
            
            for file_path in session_files:
                try:
                    # Skip lock files
                    if file_path.suffix == '.lck':
                        continue
                    
                    # Get file info
                    file_size = file_path.stat().st_size
                    file_size_mb = file_size / (1024 * 1024)
                    file_age_seconds = time.time() - file_path.stat().st_mtime
                    file_age_days = file_age_seconds / 86400
                    
                    # Get session name
                    session_name = file_path.stem.split('.')[0] if '.' in file_path.stem else file_path.stem
                    
                    # Skip current session
                    if current_session and session_name == current_session:
                        logger.debug(f"Skipping current session file: {file_path.name}")
                        continue
                    
                    # Delete if file is too large or too old
                    should_delete = False
                    reason = ""
                    
                    if file_size_mb > max_file_size_mb:
                        should_delete = True
                        reason = f"too large ({file_size_mb:.1f}MB > {max_file_size_mb}MB)"
                    elif file_age_days > days_to_keep:
                        should_delete = True
                        reason = f"too old ({file_age_days:.1f} days > {days_to_keep} days)"
                    
                    if should_delete:
                        try:
                            file_path.unlink()
                            deleted_count += 1
                            freed_space += file_size
                            logger.info(f"Deleted ZAP session file: {file_path.name} ({reason}, {file_size_mb:.1f}MB)")
                        except Exception as e:
                            logger.warning(f"Failed to delete {file_path.name}: {str(e)}")
                    
                except Exception as e:
                    logger.warning(f"Error processing session file {file_path.name}: {str(e)}")
                    continue
            
            if deleted_count > 0:
                freed_space_mb = freed_space / (1024 * 1024)
                logger.info(f"ZAP session cleanup: Deleted {deleted_count} files, freed {freed_space_mb:.1f}MB")
            else:
                logger.debug("ZAP session cleanup: No files to delete")
                
        except Exception as e:
            logger.warning(f"Error during ZAP session cleanup: {str(e)}")
            # Don't raise - cleanup failure shouldn't break scans