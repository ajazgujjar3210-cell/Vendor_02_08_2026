"""
Celery tasks for security scans with comprehensive scanning support.
"""
from celery import shared_task
from django.utils import timezone
import logging
import time

from security_scans.models import SecurityScan
from security_scans.scanners.nmap_scanner import NMAPScanner
from security_scans.scanners.zap_scanner import ZAPScanner
from security_scans.scanners.ssl_scanner import SSLScanner
from security_scans.scanners.headers_scanner import HeadersScanner
from security_scans.scanners.subdomain_scanner import SubdomainScanner
from security_scans.scanners.asset_discovery_scanner import AssetDiscoveryScanner
from security_scans.services.scan_service import ScanService

logger = logging.getLogger(__name__)


@shared_task(bind=True)
def check_scan_completion_task(self, scan_id: int, scan_type: str):
    """
    Dedicated task to check and complete a scan after all tasks should be done.
    This is a safety mechanism to ensure scans complete even if individual tasks fail to trigger completion.
    
    Args:
        scan_id: SecurityScan ID
        scan_type: Type of scan (quick/standard/deep)
    """
    try:
        scan = SecurityScan.objects.get(id=scan_id)
        
        if scan.status == 'completed':
            logger.info(f"Scan {scan_id} already completed, skipping completion check")
            return
        
        if scan.status == 'failed':
            logger.info(f"Scan {scan_id} already failed, skipping completion check")
            return
        
        if scan.status == 'running':
            logger.info(f"Scan {scan_id} still running after expected duration. Completing scan...")
            ScanService.complete_scan(scan_id)
            logger.info(f"Scan {scan_id} marked as completed by completion check task")
        else:
            logger.info(f"Scan {scan_id} status is {scan.status}, not completing")
            
    except SecurityScan.DoesNotExist:
        logger.warning(f"Scan {scan_id} not found in completion check task")
    except Exception as e:
        logger.error(f"Error in completion check task for scan {scan_id}: {str(e)}")


def check_and_complete_scan(scan_id: int, scan_type: str, task_name: str, wait_time: int = 20):
    """
    Check if all tasks for a scan are complete and mark scan as completed.
    
    Args:
        scan_id: SecurityScan ID
        scan_type: Type of scan (quick/standard/deep)
        task_name: Name of the current task (for logging)
        wait_time: Time to wait for other tasks to finish (seconds)
    """
    try:
        scan = SecurityScan.objects.get(id=scan_id)
        
        # Only proceed if scan is still running
        if scan.status != 'running':
            logger.info(f"Scan {scan_id} status is {scan.status}, skipping completion check from {task_name}")
            return
        
        # Determine which task should be the last one to complete
        last_tasks = {
            'quick': 'headers_scan',      # Headers is last for quick scan
            'standard': 'subdomain_scan',  # Subdomain is last for standard scan
            'deep': 'subdomain_scan',      # Subdomain is last for deep scan
            'asset_discovery': 'asset_discovery_scan'  # Asset discovery is last for asset discovery scan
        }
        
        expected_last_task = last_tasks.get(scan_type, 'headers_scan')
        
        # If this is the expected last task, complete immediately after a short wait
        if task_name == expected_last_task:
            logger.info(f"Task {task_name} is the expected last task for {scan_type} scan {scan_id}. Waiting {wait_time}s then completing...")
            time.sleep(wait_time)
            scan.refresh_from_db()
            if scan.status == 'running':
                logger.info(f"Completing scan {scan_id} from last task {task_name}")
                try:
                    ScanService.complete_scan(scan_id)
                    logger.info(f"Scan {scan_id} marked as completed successfully")
                except Exception as e:
                    logger.error(f"Failed to complete scan {scan_id} from {task_name}: {str(e)}")
                    # Try one more time after a short delay
                    time.sleep(2)
                    try:
                        scan.refresh_from_db()
                        if scan.status == 'running':
                            ScanService.complete_scan(scan_id)
                            logger.info(f"Scan {scan_id} completed on retry")
                    except Exception as e2:
                        logger.error(f"Retry also failed for scan {scan_id}: {str(e2)}")
            else:
                logger.info(f"Scan {scan_id} already {scan.status}, not completing")
            return
        
        # For other tasks, wait and check but don't complete (let the last task do it)
        logger.info(f"Task {task_name} completed for scan {scan_id} ({scan_type}). Waiting {wait_time}s for other tasks...")
        time.sleep(wait_time)
        
        # Re-check status
        scan.refresh_from_db()
        
        # Only complete if this is a quick scan and we're past the expected completion point
        # For standard/deep scans, let the subdomain task handle completion
        if scan.status == 'running' and scan_type == 'quick':
            # For quick scans, if we've waited and still running, complete it
            # This handles cases where headers task might have failed
            logger.info(f"Quick scan {scan_id} still running after {task_name} completed. Completing...")
            ScanService.complete_scan(scan_id)
            logger.info(f"Scan {scan_id} marked as completed")
        else:
            logger.info(f"Scan {scan_id} status is {scan.status}, not completing from {task_name} (expected last task: {expected_last_task})")
            
    except SecurityScan.DoesNotExist:
        logger.warning(f"Scan {scan_id} not found when checking completion from {task_name}")
    except Exception as e:
        logger.warning(f"Could not complete scan {scan_id} from {task_name}: {str(e)}")


def create_progress_callback(scan_id: int, phase: str, base_percentage: int = 0, 
                              percentage_range: int = 100):
    """
    Create a progress callback function for scanners.
    
    Args:
        scan_id: Scan ID
        phase: Phase identifier
        base_percentage: Starting percentage for this phase
        percentage_range: Percentage range this phase covers
        
    Returns:
        Callback function
    """
    def callback(message: str):
        # Calculate percentage within this phase
        # For simplicity, we'll use a linear progression
        # In a real implementation, scanners would report their own progress
        current_pct = base_percentage + (percentage_range // 2)  # Midpoint for now
        ScanService.update_progress(
            scan_id, 
            current_pct, 
            step=message,
            message=message,
            phase=phase,
            status='info'
        )
    return callback


@shared_task(bind=True)
def run_nmap_scan_task(self, scan_id: int, quick: bool = False, deep: bool = False):
    """
    Run network scan task with progress tracking.
    
    Args:
        scan_id: SecurityScan ID
        quick: Whether to perform quick scan
        deep: Whether to perform deep scan
    """
    try:
        scan = SecurityScan.objects.select_related('vendor').get(id=scan_id)
    except SecurityScan.DoesNotExist:
        logger.warning(f"Scan {scan_id} does not exist. NMAP task skipped.")
        return
    
    try:
        scanner = NMAPScanner()
        
        # Get target from vendor
        target = scan.vendor.domain_name or scan.vendor.company_website
        if not target:
            raise ValueError("Vendor must have domain_name or company_website")
        
        # Create progress callback
        progress_callback = create_progress_callback(scan_id, 'nmap_scan', 0, 30)
        
        # Update progress (90-99% for port/service phase; 100% only when full scan is completed)
        ScanService.update_progress(
            scan_id, 90, 
            'Initializing network scanner', 
            f'Starting network scan for {target}',
            phase='nmap_scan',
            status='info'
        )
        
        # Run scan with scan_id for direct progress updates
        findings = scanner.scan(target, quick=quick, deep=deep, progress_callback=progress_callback, scan_id=scan_id)
        
        # Add findings
        ScanService.update_progress(
            scan_id, 99, 
            'Processing scan results', 
            f'Found {len(findings)} potential issues',
            phase='nmap_scan',
            status='info'
        )
        
        for idx, finding_data in enumerate(findings):
            ScanService.add_finding(scan_id, finding_data)
            # Stay at 99% until full scan is completed (100% only in complete_scan)
            ScanService.update_progress(
                scan_id, 99, 
                'Adding findings', 
                f'Added finding: {finding_data.get("title", "")}',
                phase='nmap_scan',
                status='success'
            )
        
        ScanService.update_progress(
            scan_id, 99, 
            'Network scan completed', 
            f'Network scan completed with {len(findings)} findings',
            phase='nmap_scan',
            status='success'
        )
        logger.info(f"NMAP scan completed for scan {scan_id}")
        ScanService.mark_task_completed(scan_id, 'nmap_scan')
        ScanService.try_complete_scan(scan_id)
    except Exception as e:
        logger.error(f"NMAP scan task failed for scan {scan_id}: {str(e)}")
        try:
            ScanService.fail_scan(scan_id, str(e))
            scan = SecurityScan.objects.get(id=scan_id)
            ScanService.update_progress(
                scan_id, 0,
                'Network scan failed',
                f'Scan failed: {str(e)}',
                phase='nmap_scan',
                status='error'
            )
        except:
            pass
        raise


@shared_task(bind=True)
def run_zap_scan_task(self, scan_id: int, deep: bool = False):
    """
    Run ZAP scan task with real-time progress tracking.
    If ZAP is not available, logs warning and continues without failing the scan.
    
    Args:
        scan_id: SecurityScan ID
        deep: Whether to perform deep scan
    """
    try:
        scan = SecurityScan.objects.select_related('vendor').get(id=scan_id)
    except SecurityScan.DoesNotExist:
        logger.warning(f"Scan {scan_id} does not exist. ZAP task skipped.")
        return
    
    try:
        scanner = ZAPScanner()
        
        # Get target URL from vendor
        target_url = scan.vendor.company_website
        if not target_url:
            logger.warning(f"Vendor {scan.vendor.id} does not have company_website. ZAP scan skipped.")
            # Don't fail the scan, just skip ZAP
            return
        
        # Pre-flight check: Ensure ZAP is running before starting scan
        ScanService.update_progress(
            scan_id, 30, 
            'Checking web scanner availability', 
            'Verifying web application scanner is running and accessible...',
            phase='zap_scan',
            status='info'
        )
        
        # Ensure ZAP is running (this will start it if needed)
        if not scanner._check_and_start_zap(scan_id):
            logger.warning(f"ZAP could not be started for scan {scan_id}. Skipping ZAP scan.")
            ScanService.update_progress(
                scan_id, 30,
                'Web application scan skipped',
                'The web application scanner is not accessible. Scan will continue with other checks.',
                phase='zap_scan',
                status='warning'
            )
            ScanService.mark_task_completed(scan_id, 'zap_scan')
            ScanService.try_complete_scan(scan_id)
            return
        
        # Create progress callback
        progress_callback = create_progress_callback(scan_id, 'zap_scan', 30, 30)
        
        # Update progress
        ScanService.update_progress(
            scan_id, 30, 
            'Initializing web application scanner', 
            f'Starting web application scan for {target_url}',
            phase='zap_scan',
            status='info'
        )
        
        # Run scan with scan_id for direct progress updates
        findings = scanner.scan(target_url, deep=deep, progress_callback=progress_callback, scan_id=scan_id)
        
        # Add findings
        ScanService.update_progress(
            scan_id, 55, 
            'Processing vulnerabilities', 
            f'Found {len(findings)} vulnerabilities',
            phase='zap_scan',
            status='info'
        )
        
        for idx, finding_data in enumerate(findings):
            ScanService.add_finding(scan_id, finding_data)
            # Update progress as findings are added
            progress = 55 + int((idx + 1) / len(findings) * 5) if findings else 59
            ScanService.update_progress(
                scan_id, progress, 
                'Adding vulnerabilities', 
                f'Added: {finding_data.get("title", "")}',
                phase='zap_scan',
                status='success'
            )
        
        ScanService.update_progress(
            scan_id, 60, 
            'Web application scan completed', 
            f'Web application scan completed with {len(findings)} vulnerabilities',
            phase='zap_scan',
            status='success'
        )
        ScanService.mark_task_completed(scan_id, 'zap_scan')
        ScanService.try_complete_scan(scan_id)
        logger.info(f"ZAP scan completed for scan {scan_id}")
    except SecurityScan.DoesNotExist:
        logger.warning(f"Scan {scan_id} does not exist. ZAP task skipped.")
        return
    except ConnectionError as e:
        # ZAP is not available - log warning but don't fail the scan
        logger.warning(f"ZAP is not accessible for scan {scan_id}: {str(e)}. Continuing with other scans.")
        try:
            ScanService.update_progress(
                scan_id, 30,
                'Web application scan skipped',
                'The web application scanner is not accessible. Scan will continue with other checks.',
                phase='zap_scan',
                status='warning'
            )
            ScanService.mark_task_completed(scan_id, 'zap_scan')
            ScanService.try_complete_scan(scan_id)
        except Exception:
            pass
        # Don't raise - let other scans continue
        return
    except Exception as e:
        # For other errors, log but don't fail the entire scan
        logger.error(f"ZAP scan task error for scan {scan_id}: {str(e)}")
        try:
            ScanService.update_progress(
                scan_id, 30,
                'Web application scan skipped',
                'The web application scan encountered an error. Scan will continue with other checks.',
                phase='zap_scan',
                status='warning'
            )
            ScanService.mark_task_completed(scan_id, 'zap_scan')
            ScanService.try_complete_scan(scan_id)
        except Exception:
            pass
        # Don't raise - let other scans continue
        return


@shared_task(bind=True)
def run_ssl_scan_task(self, scan_id: int):
    """
    Run SSL/TLS certificate scan task.
    
    Args:
        scan_id: SecurityScan ID
    """
    try:
        scan = SecurityScan.objects.select_related('vendor').get(id=scan_id)
    except SecurityScan.DoesNotExist:
        logger.warning(f"Scan {scan_id} does not exist. SSL task skipped.")
        return
    
    try:
        scanner = SSLScanner()
        
        # Get target from vendor
        target = scan.vendor.domain_name or scan.vendor.company_website
        if not target:
            raise ValueError("Vendor must have domain_name or company_website")
        
        # Remove protocol if present
        hostname = target.replace('https://', '').replace('http://', '').split('/')[0].split(':')[0]
        port = 443
        
        # Create progress callback
        progress_callback = create_progress_callback(scan_id, 'ssl_scan', 60, 10)
        
        # Update progress
        ScanService.update_progress(
            scan_id, 60, 
            'Starting SSL/TLS analysis', 
            f'Analyzing SSL certificate for {hostname}',
            phase='ssl_scan',
            status='info'
        )
        
        # Run scan with scan_id for direct progress updates
        findings = scanner.scan(hostname, port, progress_callback=progress_callback, scan_id=scan_id)
        
        # Store certificate info in metadata
        cert_info = scanner.get_cert_info()
        if cert_info:
            ScanService.update_metadata(scan_id, {'ssl_certificate': cert_info})
        
        # Add findings
        for finding_data in findings:
            ScanService.add_finding(scan_id, finding_data)
        
        ScanService.update_progress(
            scan_id, 70, 
            'SSL/TLS analysis completed', 
            f'SSL analysis completed with {len(findings)} findings',
            phase='ssl_scan',
            status='success'
        )
        ScanService.mark_task_completed(scan_id, 'ssl_scan')
        ScanService.try_complete_scan(scan_id)
        logger.info(f"SSL scan completed for scan {scan_id}")
    except Exception as e:
        logger.error(f"SSL scan task failed for scan {scan_id}: {str(e)}")
        ScanService.update_progress(
            scan_id, 60,
            'SSL scan failed',
            f'Scan failed: {str(e)}',
            phase='ssl_scan',
            status='error'
        )
        ScanService.mark_task_completed(scan_id, 'ssl_scan')
        ScanService.try_complete_scan(scan_id)


@shared_task(bind=True)
def run_headers_scan_task(self, scan_id: int):
    """
    Run security headers scan task.
    
    Args:
        scan_id: SecurityScan ID
    """
    try:
        scan = SecurityScan.objects.select_related('vendor').get(id=scan_id)
    except SecurityScan.DoesNotExist:
        logger.warning(f"Scan {scan_id} does not exist. Headers task skipped.")
        return
    
    try:
        scanner = HeadersScanner()
        
        # Get target URL from vendor
        target_url = scan.vendor.company_website
        if not target_url:
            raise ValueError("Vendor must have company_website for headers scan")
        
        # Create progress callback
        progress_callback = create_progress_callback(scan_id, 'headers_scan', 70, 10)
        
        # Update progress
        ScanService.update_progress(
            scan_id, 70, 
            'Starting security headers analysis', 
            f'Analyzing HTTP headers for {target_url}',
            phase='headers_scan',
            status='info'
        )
        
        # Run scan with scan_id for direct progress updates
        findings = scanner.scan(target_url, progress_callback=progress_callback, scan_id=scan_id)
        
        # Store headers summary in metadata
        headers_summary = scanner.get_headers_summary()
        if headers_summary:
            ScanService.update_metadata(scan_id, {'security_headers': headers_summary})
        
        # Add findings
        for finding_data in findings:
            ScanService.add_finding(scan_id, finding_data)
        
        ScanService.update_progress(
            scan_id, 80, 
            'Security headers analysis completed', 
            f'Headers analysis completed with {len(findings)} findings',
            phase='headers_scan',
            status='success'
        )
        ScanService.mark_task_completed(scan_id, 'headers_scan')
        ScanService.try_complete_scan(scan_id)
        logger.info(f"Headers scan completed for scan {scan_id}")
    except SecurityScan.DoesNotExist:
        logger.warning(f"Scan {scan_id} does not exist. Headers task skipped.")
        return
    except Exception as e:
        logger.error(f"Headers scan task failed for scan {scan_id}: {str(e)}")
        try:
            ScanService.update_progress(
                scan_id, 70,
                'Headers scan failed',
                f'Scan failed: {str(e)}',
                phase='headers_scan',
                status='error'
            )
            ScanService.mark_task_completed(scan_id, 'headers_scan')
            ScanService.try_complete_scan(scan_id)
        except SecurityScan.DoesNotExist:
            logger.warning(f"Scan {scan_id} was deleted before error could be logged.")


@shared_task(bind=True)
def run_subdomain_scan_task(self, scan_id: int):
    """
    Run subdomain enumeration scan task.
    
    Args:
        scan_id: SecurityScan ID
    """
    try:
        scan = SecurityScan.objects.select_related('vendor').get(id=scan_id)
    except SecurityScan.DoesNotExist:
        logger.warning(f"Scan {scan_id} does not exist. Subdomain task skipped.")
        return
    
    try:
        scanner = SubdomainScanner()
        
        # Get target domain from vendor
        domain = scan.vendor.domain_name or scan.vendor.company_website
        if not domain:
            raise ValueError("Vendor must have domain_name or company_website")
        
        # Clean domain
        domain = domain.replace('https://', '').replace('http://', '').split('/')[0].split(':')[0]
        if domain.startswith('www.'):
            domain = domain[4:]
        
        # Create progress callback
        progress_callback = create_progress_callback(scan_id, 'subdomain_scan', 80, 10)
        
        # Update progress
        ScanService.update_progress(
            scan_id, 80, 
            'Starting subdomain enumeration', 
            f'Enumerating subdomains for {domain}',
            phase='subdomain_scan',
            status='info'
        )
        
        # Run scan with scan_id for direct progress updates
        findings = scanner.scan(domain, progress_callback=progress_callback, scan_id=scan_id)
        
        # Store discovered subdomains in metadata
        discovered = scanner.get_discovered_subdomains()
        if discovered:
            ScanService.update_metadata(scan_id, {'subdomains': discovered})
        
        # Add findings
        for finding_data in findings:
            ScanService.add_finding(scan_id, finding_data)
        
        ScanService.update_progress(
            scan_id, 90, 
            'Subdomain enumeration completed', 
            f'Found {len(discovered)} subdomains',
            phase='subdomain_scan',
            status='success'
        )
        ScanService.mark_task_completed(scan_id, 'subdomain_scan')
        ScanService.try_complete_scan(scan_id)
        logger.info(f"Subdomain scan completed for scan {scan_id}")
    except SecurityScan.DoesNotExist:
        logger.warning(f"Scan {scan_id} does not exist. Subdomain task skipped.")
        return
    except Exception as e:
        logger.error(f"Subdomain scan task failed for scan {scan_id}: {str(e)}")
        try:
            ScanService.update_progress(
                scan_id, 80,
                'Subdomain scan failed',
                f'Scan failed: {str(e)}',
                phase='subdomain_scan',
                status='error'
            )
            ScanService.mark_task_completed(scan_id, 'subdomain_scan')
            ScanService.try_complete_scan(scan_id)
        except SecurityScan.DoesNotExist:
            logger.warning(f"Scan {scan_id} was deleted before error could be logged.")


@shared_task(bind=True)
def run_asset_discovery_scan_task(self, scan_id: int):
    """
    Run asset discovery scan task.
    
    Args:
        scan_id: SecurityScan ID
    """
    try:
        scan = SecurityScan.objects.select_related('vendor').get(id=scan_id)
    except SecurityScan.DoesNotExist:
        logger.warning(f"Scan {scan_id} does not exist. Asset discovery task skipped.")
        return
    
    try:
        scanner = AssetDiscoveryScanner()
        
        # Get target domain from vendor
        domain = scan.vendor.domain_name or scan.vendor.company_website
        if not domain:
            raise ValueError("Vendor must have domain_name or company_website")
        
        # Clean domain
        domain = domain.replace('https://', '').replace('http://', '').split('/')[0].split(':')[0]
        if domain.startswith('www.'):
            domain = domain[4:]
        
        # Create progress callback
        progress_callback = create_progress_callback(scan_id, 'asset_discovery_scan', 0, 100)
        
        # Update progress
        ScanService.update_progress(
            scan_id, 10, 
            'Starting asset discovery', 
            f'Discovering assets for {domain}',
            phase='asset_discovery_scan',
            status='info'
        )
        
        # Run scan with scan_id for direct progress updates
        findings = scanner.scan(domain, progress_callback=progress_callback, scan_id=scan_id)
        
        # Store discovered assets in metadata
        discovered = scanner.get_discovered_assets()
        if discovered:
            from django.utils import timezone
            ScanService.update_metadata(scan_id, {
                'discovered_assets': discovered,
                'asset_count': len(discovered),
                'scan_timestamp': timezone.now().isoformat()
            })
        
        # Add findings
        for finding_data in findings:
            ScanService.add_finding(scan_id, finding_data)
        
        ScanService.update_progress(
            scan_id, 99, 
            'Asset discovery completed', 
            f'Found {len(discovered)} assets',
            phase='asset_discovery_scan',
            status='success'
        )
        ScanService.mark_task_completed(scan_id, 'asset_discovery_scan')
        ScanService.try_complete_scan(scan_id)
        logger.info(f"Asset discovery scan completed for scan {scan_id}")
    except SecurityScan.DoesNotExist:
        logger.warning(f"Scan {scan_id} does not exist. Asset discovery task skipped.")
        return
    except Exception as e:
        logger.error(f"Asset discovery scan task failed for scan {scan_id}: {str(e)}")
        try:
            ScanService.update_progress(
                scan_id, 50,
                'Asset discovery failed',
                f'Scan failed: {str(e)}',
                phase='asset_discovery_scan',
                status='error'
            )
            ScanService.mark_task_completed(scan_id, 'asset_discovery_scan')
            ScanService.try_complete_scan(scan_id)
        except SecurityScan.DoesNotExist:
            logger.warning(f"Scan {scan_id} was deleted before error could be logged.")


@shared_task(bind=True)
def run_comprehensive_scan_task(self, scan_id: int, scan_type: str):
    """
    Orchestrate comprehensive scan with all phases.
    
    Args:
        scan_id: SecurityScan ID
        scan_type: Type of scan (quick/standard/deep/asset_discovery)
    """
    try:
        scan = SecurityScan.objects.select_related('vendor').get(id=scan_id)
    except SecurityScan.DoesNotExist:
        logger.warning(f"Scan {scan_id} does not exist. Task may have been queued for a deleted scan.")
        return  # Silently return if scan doesn't exist
    
    try:
        # Update scan status to running if still queued
        if scan.status == 'queued':
            scan.status = 'running'
            if not scan.started_at:
                from django.utils import timezone
                scan.started_at = timezone.now()
            scan.save()
            logger.info(f"Scan {scan_id} status updated to 'running'")
        
        # Update progress immediately when task starts
        ScanService.update_progress(
            scan_id, 2,
            'Comprehensive scan task started',
            f'Celery task started. Orchestrating {scan_type} scan for {scan.vendor.company_name}...',
            phase='orchestration',
            status='info'
        )
        
        # Determine which scans to run based on scan type and set expected_tasks so we only complete when ALL finish
        if scan_type == 'quick':
            expected_tasks = ['nmap_scan', 'ssl_scan', 'headers_scan']
            ScanService.update_progress(
                scan_id, 3,
                'Queueing quick scan tasks',
                'Queueing: Network quick scan, SSL analysis, and security headers check...',
                phase='orchestration',
                status='info'
            )
            ScanService.update_metadata(scan_id, {'expected_tasks': expected_tasks, 'tasks_completed': []})
            run_nmap_scan_task.delay(scan_id, quick=True)
            run_ssl_scan_task.delay(scan_id)
            run_headers_scan_task.delay(scan_id)
        elif scan_type == 'standard':
            expected_tasks = ['nmap_scan', 'zap_scan', 'ssl_scan', 'headers_scan', 'subdomain_scan']
            ScanService.update_progress(
                scan_id, 3,
                'Queueing standard scan tasks',
                'Queueing: Network full scan, web application scan, SSL analysis, security headers, and subdomain enumeration...',
                phase='orchestration',
                status='info'
            )
            ScanService.update_metadata(scan_id, {'expected_tasks': expected_tasks, 'tasks_completed': []})
            run_nmap_scan_task.delay(scan_id, quick=False)
            run_zap_scan_task.delay(scan_id, deep=False)
            run_ssl_scan_task.delay(scan_id)
            run_headers_scan_task.delay(scan_id)
            run_subdomain_scan_task.delay(scan_id)
        elif scan_type == 'deep':
            expected_tasks = ['nmap_scan', 'zap_scan', 'ssl_scan', 'headers_scan', 'subdomain_scan']
            ScanService.update_progress(
                scan_id, 3,
                'Queueing deep scan tasks',
                'Queueing: Network deep scan (with OS detection), web application deep scan (with AJAX spider), SSL analysis, security headers, and comprehensive subdomain enumeration...',
                phase='orchestration',
                status='info'
            )
            ScanService.update_metadata(scan_id, {'expected_tasks': expected_tasks, 'tasks_completed': []})
            run_nmap_scan_task.delay(scan_id, quick=False, deep=True)
            run_zap_scan_task.delay(scan_id, deep=True)
            run_ssl_scan_task.delay(scan_id)
            run_headers_scan_task.delay(scan_id)
            run_subdomain_scan_task.delay(scan_id)
        elif scan_type == 'asset_discovery':
            expected_tasks = ['asset_discovery_scan']
            ScanService.update_progress(
                scan_id, 3,
                'Queueing asset discovery scan task',
                'Queueing: Asset discovery scan...',
                phase='orchestration',
                status='info'
            )
            ScanService.update_metadata(scan_id, {'expected_tasks': expected_tasks, 'tasks_completed': []})
            run_asset_discovery_scan_task.delay(scan_id)
        else:
            raise ValueError(f'Unknown scan type: {scan_type}')
        
        ScanService.update_progress(
            scan_id, 4,
            'All scan tasks queued',
            'All scan tasks have been queued. Waiting for Celery worker to process them...',
            phase='orchestration',
            status='info'
        )
        
        # Schedule a completion check task that runs after all tasks should be done
        # This ensures the scan completes even if individual tasks don't trigger completion
        expected_duration = {
            'quick': 5 * 60,    # 5 minutes for quick scan
            'standard': 25 * 60,  # 25 minutes for standard scan
            'deep': 60 * 60,      # 60 minutes for deep scan
            'asset_discovery': 10 * 60  # 10 minutes for asset discovery scan
        }
        
        # Schedule completion check with some buffer time
        check_delay = expected_duration.get(scan_type, 30 * 60) + (2 * 60)  # Add 2 minutes buffer
        check_scan_completion_task.apply_async(
            args=[scan_id, scan_type],
            countdown=check_delay
        )
        logger.info(f"Scheduled completion check for scan {scan_id} in {check_delay} seconds")
    except Exception as e:
        logger.error(f"Comprehensive scan task failed for scan {scan_id}: {str(e)}")
        try:
            ScanService.fail_scan(scan_id, str(e))
        except SecurityScan.DoesNotExist:
            logger.warning(f"Scan {scan_id} was deleted before error could be logged.")
        except Exception:
            pass
        raise
