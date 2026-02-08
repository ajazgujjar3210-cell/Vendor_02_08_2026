"""
Management command to clear all data for an organization (vendors, questionnaires, scans, etc.).
Use for resetting an org to test from 0.
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from organizations.models import Organization
from vendors.models import Vendor, VendorPOC
from questionnaires.models import Questionnaire
from assessments.models import Assessment, Project
from security_scans.models import SecurityScan
from audit_logs.models import AuditLog
from core.models import Notification


class Command(BaseCommand):
    help = 'Clear all data for an organization (vendors, questionnaires, assessments, scans, audit logs, notifications). Org and users are kept.'

    def add_arguments(self, parser):
        parser.add_argument(
            'org_name',
            type=str,
            help='Organization name (exact or partial match, e.g. umersaleem786555)'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Only show what would be deleted, do not delete'
        )

    def handle(self, *args, **options):
        name = options['org_name'].strip()
        dry_run = options['dry_run']

        try:
            org = Organization.objects.get(name__icontains=name)
        except Organization.DoesNotExist:
            self.stderr.write(self.style.ERROR(f'Organization not found with name containing: {name}'))
            return
        except Organization.MultipleObjectsReturned:
            orgs = Organization.objects.filter(name__icontains=name)
            self.stderr.write(self.style.ERROR(f'Multiple organizations match: {list(orgs.values_list("name", flat=True))}. Use exact name.'))
            return

        self.stdout.write(f'Organization: {org.name} (id={org.id})')
        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN - no data will be deleted'))

        with transaction.atomic():
            # Counts
            vendor_ids = list(Vendor.objects.filter(organization=org).values_list('id', flat=True))
            n_vendors = len(vendor_ids)

            n_assessments = Assessment.objects.filter(vendor__organization=org).count()
            n_questionnaires = Questionnaire.objects.filter(vendor__organization=org).count()
            n_questionnaires_archived = Questionnaire.objects.filter(vendor__isnull=True, project__organization=org).count()
            n_scans = SecurityScan.objects.filter(vendor__organization=org).count()
            n_audit = AuditLog.objects.filter(organization=org).count()
            n_notifications = Notification.objects.filter(user__organization=org).count()
            n_projects = Project.objects.filter(organization=org).count()
            n_pocs = VendorPOC.objects.filter(vendor__organization=org).count()

            self.stdout.write(f'  Vendors: {n_vendors}')
            self.stdout.write(f'  Assessments: {n_assessments}')
            self.stdout.write(f'  Questionnaires (with vendor): {n_questionnaires}')
            self.stdout.write(f'  Questionnaires (archived, org project): {n_questionnaires_archived}')
            self.stdout.write(f'  Security scans: {n_scans}')
            self.stdout.write(f'  Audit logs: {n_audit}')
            self.stdout.write(f'  Notifications (org users): {n_notifications}')
            self.stdout.write(f'  Projects: {n_projects}')
            self.stdout.write(f'  Vendor POCs: {n_pocs}')

            if dry_run:
                self.stdout.write(self.style.SUCCESS('Dry run done. Run without --dry-run to delete.'))
                return

            # 1. Assessments (must delete before questionnaires due to OneToOne)
            deleted_a, _ = Assessment.objects.filter(vendor__organization=org).delete()
            self.stdout.write(f'  Deleted {deleted_a} assessment-related objects')

            # 2. Questionnaires (with vendor in org)
            deleted_q, _ = Questionnaire.objects.filter(vendor__organization=org).delete()
            self.stdout.write(f'  Deleted {deleted_q} questionnaire-related objects')

            # 3. Archived questionnaires (vendor=null, project in org)
            deleted_q2, _ = Questionnaire.objects.filter(vendor__isnull=True, project__organization=org).delete()
            self.stdout.write(f'  Deleted {deleted_q2} archived questionnaire-related objects')

            # 4. Security scans (and ScanFinding via CASCADE)
            deleted_s, _ = SecurityScan.objects.filter(vendor__organization=org).delete()
            self.stdout.write(f'  Deleted {deleted_s} security-scan-related objects')

            # 5. Audit logs
            deleted_audit, _ = AuditLog.objects.filter(organization=org).delete()
            self.stdout.write(f'  Deleted {deleted_audit} audit log objects')

            # 6. Notifications for org users
            deleted_n, _ = Notification.objects.filter(user__organization=org).delete()
            self.stdout.write(f'  Deleted {deleted_n} notification objects')

            # 7. Clear vendor <-> project M2M then delete POCs and vendors
            for vendor in Vendor.objects.filter(organization=org):
                vendor.projects_m2m.clear()
            deleted_poc, _ = VendorPOC.objects.filter(vendor__organization=org).delete()
            self.stdout.write(f'  Deleted {deleted_poc} POC objects')
            deleted_v, _ = Vendor.objects.filter(organization=org).delete()
            self.stdout.write(f'  Deleted {deleted_v} vendor-related objects')

            # 8. Projects (assessment projects for org)
            deleted_pr, _ = Project.objects.filter(organization=org).delete()
            self.stdout.write(f'  Deleted {deleted_pr} project objects')

        self.stdout.write(self.style.SUCCESS(f'All data for organization "{org.name}" has been cleared. You can test from 0.'))
