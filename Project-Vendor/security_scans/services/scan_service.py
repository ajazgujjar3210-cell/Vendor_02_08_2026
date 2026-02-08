"""
Security scan service for business logic.
"""
from typing import Dict, Any, Optional
from django.db import transaction
from django.db.utils import OperationalError
from django.db import DatabaseError
from django.utils import timezone
import time

from security_scans.models import SecurityScan, ScanFinding
from vendors.models import Vendor
from users.models import User
from core.utils.exceptions import ValidationError, NotFoundError
from core.services.scoring_service import ScoringService
from core.services.notification_service import NotificationService
import logging
# Import tasks inside functions to avoid circular import

logger = logging.getLogger('security_scans')


class ScanService:
    """Service for security scan management."""
    
    @staticmethod
    def initiate_scan(vendor_id: int, scan_type: str, initiated_by: User) -> SecurityScan:
        """
        Initiate a security scan.
        
        Args:
            vendor_id: Vendor ID
            scan_type: Type of scan (quick/standard/deep)
            initiated_by: User initiating the scan
            
        Returns:
            Created SecurityScan instance
        """
        # Retry logic for database lock errors - must be outside transaction
        max_retries = 3
        retry_delay = 0.1  # 100ms delay between retries
        
        for attempt in range(max_retries):
            try:
                # Use atomic transaction for each attempt
                with transaction.atomic():
                    try:
                        vendor = Vendor.objects.get(id=vendor_id)
                    except Vendor.DoesNotExist:
                        raise NotFoundError(f'Vendor with id {vendor_id} not found.')
                    
                    if scan_type not in ['quick', 'standard', 'deep', 'asset_discovery']:
                        raise ValidationError('Invalid scan type.')
                    
                    # Validate vendor has website/domain for scanning
                    if not vendor.company_website and not vendor.domain_name:
                        raise ValidationError('Vendor must have a company_website or domain_name to perform security scans.')
                    
                    # Check organization-level scan limit (5 concurrent scans max per organization)
                    # Count running or queued scans for all vendors in the same organization
                    running_scans_count = SecurityScan.objects.filter(
                        vendor__organization=vendor.organization,
                        status__in=['running', 'queued']
                    ).count()
                    
                    MAX_CONCURRENT_SCANS_PER_ORG = 5
                    if running_scans_count >= MAX_CONCURRENT_SCANS_PER_ORG:
                        raise ValidationError(
                            f'Maximum concurrent scan limit reached. Your organization already has {running_scans_count} scans running or queued. '
                            f'Please wait for some scans to complete before initiating new ones. Maximum allowed: {MAX_CONCURRENT_SCANS_PER_ORG} scans.'
                        )
                    
                    # Log scan initiation
                    logger.info(f"Initiating {scan_type} scan for vendor {vendor.company_name} (ID: {vendor.id})")
                    logger.info(f"Target: {vendor.company_website or vendor.domain_name}")
                    
                    scan = SecurityScan.objects.create(
                        vendor=vendor,
                        scan_type=scan_type,
                        status='queued',
                        initiated_by=initiated_by
                    )
                    
                    # Refresh to ensure we have the latest instance
                    scan.refresh_from_db()
                
                # Add initial progress update immediately (outside transaction to ensure it saves)
                try:
                    ScanService.update_progress(
                        scan.id, 
                        0, 
                        'Scan queued', 
                        f'Scan initiated. Preparing to start {scan_type} scan for {vendor.company_name}...',
                        phase='initialization',
                        status='info'
                    )
                except Exception as e:
                    logger.warning(f"Failed to add initial progress update: {str(e)}")
                
                # Queue task outside transaction to avoid lock issues
                try:
                    # Import here to avoid circular import
                    from security_scans.tasks import run_comprehensive_scan_task
                    run_comprehensive_scan_task.delay(scan.id, scan_type)
                except Exception as e:
                    logger.error(f"Failed to queue scan task: {str(e)}")
                    # Update scan status to failed
                    try:
                        scan.status = 'failed'
                        scan.save()
                        # Create notification for failed scan
                        NotificationService.create_scan_failed_notification(scan, str(e))
                    except Exception:
                        pass  # If we can't save, that's okay
                    raise RuntimeError(f'Failed to queue scan task: {str(e)}')
                
                # Invalidate dashboard cache for the organization
                try:
                    from core.cache_utils import invalidate_dashboard_cache
                    if vendor.organization:
                        invalidate_dashboard_cache(organization_id=vendor.organization.id)
                except Exception:
                    pass  # Don't break scan creation if cache invalidation fails
                
                return scan
                    
            except (OperationalError, DatabaseError) as e:
                if 'database is locked' in str(e).lower() and attempt < max_retries - 1:
                    time.sleep(retry_delay * (attempt + 1))  # Exponential backoff
                    continue
                raise  # Re-raise if not a lock error or max retries reached
            except (NotFoundError, ValidationError):
                # Don't retry for validation errors
                raise
        
        # If we get here, all retries failed
        raise ValidationError('Failed to create scan after retries. Database may be busy.')
    
    @staticmethod
    def update_metadata(scan_id: int, metadata: Dict[str, Any]):
        """
        Update scan metadata with retry logic for database locks.
        
        Args:
            scan_id: Scan ID
            metadata: Dictionary of metadata to merge into existing metadata
        """
        max_retries = 5
        retry_delay = 0.1
        
        for attempt in range(max_retries):
            try:
                with transaction.atomic():
                    scan = SecurityScan.objects.get(id=scan_id)
                    if not scan.scan_metadata:
                        scan.scan_metadata = {}
                    scan.scan_metadata.update(metadata)
                    scan.save(update_fields=['scan_metadata'])
                    return  # Success, exit retry loop
            except SecurityScan.DoesNotExist:
                return  # Scan doesn't exist, no point retrying
            except (OperationalError, DatabaseError) as e:
                if 'database is locked' in str(e).lower() and attempt < max_retries - 1:
                    time.sleep(retry_delay * (attempt + 1))
                    continue
                logger.warning(f"Failed to update metadata for scan {scan_id} after {attempt + 1} attempts: {str(e)}")
                return  # Give up after max retries
            except Exception as e:
                logger.warning(f"Error updating metadata for scan {scan_id}: {str(e)}")
                return
    
    @staticmethod
    def add_finding(scan_id: int, finding_data: Dict[str, Any]) -> ScanFinding:
        """
        Add a finding to a scan with retry logic for database locks.
        
        Args:
            scan_id: Scan ID
            finding_data: Finding data dictionary
            
        Returns:
            Created ScanFinding instance
        """
        max_retries = 5
        retry_delay = 0.1
        
        for attempt in range(max_retries):
            try:
                with transaction.atomic():
                    try:
                        scan = SecurityScan.objects.select_for_update(nowait=True).get(id=scan_id)
                    except SecurityScan.DoesNotExist:
                        raise NotFoundError(f'Scan with id {scan_id} not found.')
                    
                    finding = ScanFinding.objects.create(
                        scan=scan,
                        title=finding_data.get('title', ''),
                        description=finding_data.get('description', ''),
                        severity=finding_data.get('severity', 'info'),
                        evidence=finding_data.get('evidence', ''),
                        cwe_reference=finding_data.get('cwe_reference', ''),
                        scanner=finding_data.get('scanner', ''),
                        remediation=finding_data.get('remediation', '')
                    )
                    return finding
            except NotFoundError:
                raise  # Don't retry for not found errors
            except (OperationalError, DatabaseError) as e:
                if 'database is locked' in str(e).lower() and attempt < max_retries - 1:
                    time.sleep(retry_delay * (attempt + 1))
                    continue
                logger.error(f"Failed to add finding for scan {scan_id} after {attempt + 1} attempts: {str(e)}")
                raise  # Re-raise after max retries
            except Exception as e:
                if attempt < max_retries - 1:
                    time.sleep(retry_delay * (attempt + 1))
                    continue
                logger.error(f"Error adding finding for scan {scan_id}: {str(e)}")
                raise
    
    @staticmethod
    def update_progress(
        scan_id: int,
        percentage: int,
        step: str,
        message: str = '',
        phase: str = '',
        status: str = 'info'
    ):
        """
        Update scan progress with retry logic for database locks.
        
        Args:
            scan_id: Scan ID
            percentage: Progress percentage (0-100)
            step: Current step name
            message: Progress message
            phase: Phase name (optional)
            status: Status type (info, warning, error)
        """
        max_retries = 5
        retry_delay = 0.05  # Shorter delay for progress updates
        
        for attempt in range(max_retries):
            try:
                with transaction.atomic():
                    try:
                        scan = SecurityScan.objects.select_for_update(nowait=True).get(id=scan_id)
                    except SecurityScan.DoesNotExist:
                        logger.warning(f"Scan {scan_id} not found when updating progress")
                        return
                    
                    # Progress never decreases; 100% is only set when scan is completed (complete_scan)
                    new_pct = min(100, max(0, percentage))
                    scan.progress_percentage = max(scan.progress_percentage, new_pct)
                    scan.current_step = step
                    
                    # Update progress log
                    if not scan.progress_log:
                        scan.progress_log = []
                    
                    log_entry = {
                        'timestamp': timezone.now().isoformat(),
                        'percentage': scan.progress_percentage,
                        'step': step,
                        'message': message,
                        'phase': phase,
                        'status': status
                    }
                    scan.progress_log.append(log_entry)
                    
                    # Keep only last 100 log entries
                    if len(scan.progress_log) > 100:
                        scan.progress_log = scan.progress_log[-100:]
                    
                    scan.save(update_fields=['progress_percentage', 'current_step', 'progress_log'])
                    return  # Success, exit retry loop
            except (OperationalError, DatabaseError) as e:
                if 'database is locked' in str(e).lower() and attempt < max_retries - 1:
                    time.sleep(retry_delay * (attempt + 1))
                    continue
                # Don't log error for progress updates - they're frequent and non-critical
                return  # Give up silently after max retries
            except Exception as e:
                if attempt < max_retries - 1:
                    time.sleep(retry_delay * (attempt + 1))
                    continue
                logger.warning(f"Error updating progress for scan {scan_id}: {str(e)}")
                return
    
    @staticmethod
    def mark_task_completed(scan_id: int, task_name: str) -> bool:
        """
        Mark a scan task as completed (atomic). Used so we only complete the scan
        when ALL expected tasks have finished and added their findings.
        
        Args:
            scan_id: SecurityScan ID
            task_name: Task identifier (e.g. 'nmap_scan', 'ssl_scan', 'headers_scan')
            
        Returns:
            True if updated, False if scan not found or already completed
        """
        max_retries = 5
        retry_delay = 0.1
        for attempt in range(max_retries):
            try:
                with transaction.atomic():
                    scan = SecurityScan.objects.select_for_update().get(id=scan_id)
                    if scan.status != 'running' and scan.status != 'queued':
                        return False
                    if not scan.scan_metadata:
                        scan.scan_metadata = {}
                    completed = scan.scan_metadata.get('tasks_completed') or []
                    if task_name not in completed:
                        completed = list(completed) + [task_name]
                        scan.scan_metadata['tasks_completed'] = completed
                        scan.save(update_fields=['scan_metadata'])
                    return True
            except SecurityScan.DoesNotExist:
                return False
            except (OperationalError, DatabaseError) as e:
                if 'database is locked' in str(e).lower() and attempt < max_retries - 1:
                    time.sleep(retry_delay * (attempt + 1))
                    continue
                logger.warning(f"Failed to mark task completed for scan {scan_id}: {str(e)}")
                return False
            except Exception as e:
                if attempt < max_retries - 1:
                    time.sleep(retry_delay * (attempt + 1))
                    continue
                logger.warning(f"Error marking task completed for scan {scan_id}: {str(e)}")
                return False
        return False
    
    @staticmethod
    def try_complete_scan(scan_id: int) -> bool:
        """
        Complete the scan only if all expected tasks have finished.
        Prevents scan from being marked completed before all tasks add their findings.
        
        Args:
            scan_id: SecurityScan ID
            
        Returns:
            True if scan was completed, False otherwise
        """
        try:
            scan = SecurityScan.objects.get(id=scan_id)
            if scan.status != 'running':
                return False
            expected = set(scan.scan_metadata.get('expected_tasks') or [])
            completed = set(scan.scan_metadata.get('tasks_completed') or [])
            if expected and completed >= expected:
                ScanService.complete_scan(scan_id)
                return True
            return False
        except SecurityScan.DoesNotExist:
            return False
        except Exception as e:
            logger.warning(f"Error in try_complete_scan for scan {scan_id}: {str(e)}")
            return False
    
    @staticmethod
    def complete_scan(scan_id: int) -> SecurityScan:
        """
        Mark a scan as completed and calculate final risk score with retry logic.
        
        Args:
            scan_id: Scan ID
            
        Returns:
            Updated SecurityScan instance
        """
        max_retries = 5
        retry_delay = 0.1
        
        for attempt in range(max_retries):
            try:
                with transaction.atomic():
                    try:
                        # Use select_for_update without select_related to avoid outer join issue with nullable vendor
                        scan = SecurityScan.objects.select_for_update(nowait=True).get(id=scan_id)
                    except SecurityScan.DoesNotExist:
                        raise NotFoundError(f'Scan with id {scan_id} not found.')
                    
                    if scan.status == 'completed':
                        return scan  # Already completed
                    
                    # Calculate risk score from findings
                    findings = []
                    for finding in scan.findings.all():
                        findings.append({
                            'severity': finding.severity
                        })
                    
                    risk_score = ScoringService.calculate_risk_score(findings)
                    scan.risk_score = risk_score
                    scan.status = 'completed'
                    scan.progress_percentage = 100
                    scan.current_step = 'Scan completed'
                    scan.completed_at = timezone.now()
                    scan.save()
                
                # Do notification outside transaction to avoid long locks
                try:
                    NotificationService.create_scan_completed_notification(scan)
                except Exception as e:
                    logger.warning(f"Could not create scan completed notification: {str(e)}")
                
                # Email notification to vendor POC removed - scans should not notify vendors
                
                return scan
            except NotFoundError:
                raise  # Don't retry for not found errors
            except (OperationalError, DatabaseError) as e:
                if 'database is locked' in str(e).lower() and attempt < max_retries - 1:
                    time.sleep(retry_delay * (attempt + 1))
                    continue
                logger.error(f"Failed to complete scan {scan_id} after {attempt + 1} attempts: {str(e)}")
                raise  # Re-raise after max retries
            except Exception as e:
                if attempt < max_retries - 1:
                    time.sleep(retry_delay * (attempt + 1))
                    continue
                logger.error(f"Error completing scan {scan_id}: {str(e)}")
                raise
    
    @staticmethod
    def fail_scan(scan_id: int, error_message: str = None) -> SecurityScan:
        """
        Mark a scan as failed with retry logic for database locks.
        
        Args:
            scan_id: Scan ID
            error_message: Optional error message
            
        Returns:
            Updated SecurityScan instance
            
        Raises:
            NotFoundError: If scan with given ID does not exist
        """
        max_retries = 5
        retry_delay = 0.1
        
        for attempt in range(max_retries):
            try:
                with transaction.atomic():
                    try:
                        scan = SecurityScan.objects.select_related('vendor').select_for_update(nowait=True).get(id=scan_id)
                    except SecurityScan.DoesNotExist:
                        raise NotFoundError(f'Scan with id {scan_id} not found.')
                    
                    scan.status = 'failed'
                    scan.current_step = f'Scan failed: {error_message or "Unknown error"}'
                    scan.save()
                
                # Do notification outside transaction
                try:
                    NotificationService.create_scan_failed_notification(scan, error_message)
                except Exception as e:
                    logger.warning(f"Could not create scan failed notification: {str(e)}")
                
                return scan
            except NotFoundError:
                raise  # Don't retry for not found errors
            except (OperationalError, DatabaseError) as e:
                if 'database is locked' in str(e).lower() and attempt < max_retries - 1:
                    time.sleep(retry_delay * (attempt + 1))
                    continue
                logger.error(f"Failed to mark scan {scan_id} as failed after {attempt + 1} attempts: {str(e)}")
                raise  # Re-raise after max retries
            except Exception as e:
                if attempt < max_retries - 1:
                    time.sleep(retry_delay * (attempt + 1))
                    continue
                logger.error(f"Error marking scan {scan_id} as failed: {str(e)}")
                raise
    
    @staticmethod
    def stop_scan(scan_id: int) -> SecurityScan:
        """
        Stop a running scan with retry logic for database locks.
        
        Args:
            scan_id: Scan ID
            
        Returns:
            Updated SecurityScan instance
        """
        max_retries = 5
        retry_delay = 0.1
        
        for attempt in range(max_retries):
            try:
                with transaction.atomic():
                    try:
                        scan = SecurityScan.objects.select_for_update(nowait=True).get(id=scan_id)
                    except SecurityScan.DoesNotExist:
                        raise NotFoundError(f'Scan with id {scan_id} not found.')
                    
                    if scan.status == 'completed':
                        raise ValidationError('Cannot stop a scan that is already completed.')
                    if scan.status == 'failed':
                        raise ValidationError('Cannot stop a scan that has already failed.')
                    if scan.status not in ['running', 'queued']:
                        raise ValidationError('Only running or queued scans can be stopped.')
                    
                    # Update progress log
                    if not scan.progress_log:
                        scan.progress_log = []
                    scan.progress_log.append({
                        'timestamp': timezone.now().isoformat(),
                        'message': 'Scan stopped by user',
                        'percentage': scan.progress_percentage
                    })
                    
                    # Mark as completed (stopped scans are treated as completed)
                    scan.status = 'completed'
                    scan.current_step = 'Scan stopped by user'
                    scan.completed_at = timezone.now()
                    
                    # Calculate risk score from existing findings
                    if scan.findings.exists():
                        findings = []
                        for finding in scan.findings.all():
                            findings.append({
                                'severity': finding.severity
                            })
                        scan.risk_score = ScoringService.calculate_risk_score(findings)
                    
                    scan.save()
                
                return scan
            except (NotFoundError, ValidationError):
                raise  # Don't retry for validation errors
            except (OperationalError, DatabaseError) as e:
                if 'database is locked' in str(e).lower() and attempt < max_retries - 1:
                    time.sleep(retry_delay * (attempt + 1))
                    continue
                logger.error(f"Failed to stop scan {scan_id} after {attempt + 1} attempts: {str(e)}")
                raise  # Re-raise after max retries
            except Exception as e:
                if attempt < max_retries - 1:
                    time.sleep(retry_delay * (attempt + 1))
                    continue
                logger.error(f"Error stopping scan {scan_id}: {str(e)}")
                raise
