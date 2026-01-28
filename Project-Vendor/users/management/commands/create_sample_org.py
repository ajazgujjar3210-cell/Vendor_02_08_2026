"""
Management command to create a sample organization and organization admin user.
"""
from django.core.management.base import BaseCommand
from django.contrib.auth import password_validation
from organizations.models import Organization
from users.models import User


class Command(BaseCommand):
    help = 'Creates a sample organization and organization admin user'

    def add_arguments(self, parser):
        parser.add_argument(
            '--org-name',
            type=str,
            default='Sample Organization',
            help='Name of the organization to create'
        )
        parser.add_argument(
            '--username',
            type=str,
            default='orgadmin',
            help='Username for the organization admin'
        )
        parser.add_argument(
            '--email',
            type=str,
            default='orgadmin@example.com',
            help='Email for the organization admin'
        )
        parser.add_argument(
            '--password',
            type=str,
            default='orgadmin123',
            help='Password for the organization admin'
        )

    def handle(self, *args, **options):
        org_name = options['org_name']
        username = options['username']
        email = options['email']
        password = options['password']

        # Create organization
        org, created = Organization.objects.get_or_create(
            name=org_name,
            defaults={
                'description': 'Sample organization for testing',
                'is_active': True
            }
        )

        if created:
            self.stdout.write(
                self.style.SUCCESS(f'Successfully created organization: {org_name}')
            )
        else:
            self.stdout.write(
                self.style.WARNING(f'Organization already exists: {org_name}')
            )

        # Create organization admin user
        user, user_created = User.objects.get_or_create(
            username=username,
            defaults={
                'email': email,
                'role': 'organization_admin',
                'organization': org,
                'is_active': True,
                'is_staff': False,
                'is_superuser': False
            }
        )

        if user_created:
            # Validate password before setting
            password_validation.validate_password(password, user=user)
            user.set_password(password)
            user.save()
            self.stdout.write(
                self.style.SUCCESS(
                    f'Successfully created organization admin user: {username}'
                )
            )
            self.stdout.write(
                self.style.SUCCESS(f'Password: {password}')
            )
        else:
            # Update existing user to be org admin if not already
            if user.organization != org:
                user.organization = org
                user.role = 'organization_admin'
                user.save()
                self.stdout.write(
                    self.style.WARNING(
                        f'Updated existing user {username} to organization admin for {org_name}'
                    )
                )
            else:
                self.stdout.write(
                    self.style.WARNING(f'User already exists: {username}')
                )

        self.stdout.write(
            self.style.SUCCESS(
                f'\nYou can now login with:\n'
                f'  Username: {username}\n'
                f'  Password: {password}\n'
                f'  Organization: {org_name}'
            )
        )

