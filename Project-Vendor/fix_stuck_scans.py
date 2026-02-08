"""
Script to fix stuck scans in queue.
This will re-queue any scans that are stuck in 'queued' status.
"""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from security_scans.models import SecurityScan
from security_scans.tasks import run_comprehensive_scan_task
from django.utils import timezone
from datetime import timedelta
import logging

logger = logging.getLogger(__name__)

def fix_stuck_scans():
    """Re-queue scans that have been stuck in 'queued' status for more than 5 minutes."""
    # Find scans stuck in queued status for more than 5 minutes
    cutoff_time = timezone.now() - timedelta(minutes=5)
    stuck_scans = SecurityScan.objects.filter(
        status='queued',
        created_at__lt=cutoff_time
    )
    
    count = stuck_scans.count()
    print(f"Found {count} stuck scans")
    
    if count == 0:
        print("No stuck scans found!")
        return
    
    # Re-queue each stuck scan
    for scan in stuck_scans:
        try:
            print(f"Re-queuing scan {scan.id} ({scan.scan_type}) for vendor {scan.vendor.company_name}")
            # Re-queue the task
            run_comprehensive_scan_task.delay(scan.id, scan.scan_type)
            print(f"  ✓ Re-queued successfully")
        except Exception as e:
            print(f"  ✗ Failed to re-queue: {str(e)}")
            # Mark as failed if we can't re-queue
            try:
                scan.status = 'failed'
                scan.save()
                print(f"  → Marked as failed")
            except:
                pass
    
    print(f"\n✓ Processed {count} stuck scans")

if __name__ == '__main__':
    fix_stuck_scans()



