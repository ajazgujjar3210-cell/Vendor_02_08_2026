"""
Management command to import setup questions from Excel file.
"""
import os
from django.core.management.base import BaseCommand
from django.conf import settings
from question_templates.services.setup_question_service import SetupQuestionService


class Command(BaseCommand):
    help = 'Import setup questions from Excel file'

    def add_arguments(self, parser):
        parser.add_argument(
            '--file',
            type=str,
            default='Questionnaires- To External Vendors.xlsx',
            help='Path to Excel file (relative to project root)'
        )
        parser.add_argument(
            '--org-id',
            type=int,
            default=None,
            help='Organization ID (optional, defaults to None for global)'
        )

    def handle(self, *args, **options):
        file_path = options['file']
        org_id = options['org_id']
        
        # Get absolute path
        if not os.path.isabs(file_path):
            file_path = os.path.join(settings.BASE_DIR, file_path)
        
        if not os.path.exists(file_path):
            self.stdout.write(self.style.ERROR(f'File not found: {file_path}'))
            return
        
        self.stdout.write(f'Importing questions from: {file_path}')
        
        # Get organization if provided
        organization = None
        if org_id:
            from organizations.models import Organization
            try:
                organization = Organization.objects.get(id=org_id)
                self.stdout.write(f'Importing for organization: {organization.name}')
            except Organization.DoesNotExist:
                self.stdout.write(self.style.ERROR(f'Organization with ID {org_id} not found'))
                return
        
        # Open file and import
        try:
            with open(file_path, 'rb') as f:
                created_count, updated_count, errors = SetupQuestionService.import_from_excel(
                    f, organization
                )
                
                self.stdout.write(self.style.SUCCESS(
                    f'\nImport completed successfully!'
                ))
                self.stdout.write(f'Created: {created_count} questions')
                self.stdout.write(f'Updated: {updated_count} questions')
                
                if errors:
                    self.stdout.write(self.style.WARNING(f'\nErrors encountered:'))
                    for error in errors:
                        self.stdout.write(self.style.WARNING(f'  - {error}'))
                else:
                    self.stdout.write(self.style.SUCCESS('No errors encountered!'))
                    
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Error importing file: {str(e)}'))
            import traceback
            self.stdout.write(traceback.format_exc())

