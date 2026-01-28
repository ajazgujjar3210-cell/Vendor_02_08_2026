"""
Script to update existing SetupQuestion records to assign them to a specific organization.
Run this from project root: python update_questions_organization.py
"""
import os
import sys
import django

# Setup Django
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from question_templates.models import SetupQuestion
from organizations.models import Organization
from users.models import User

def main():
    # Get the first organization admin user
    user = User.objects.filter(role='organization_admin').first()
    
    if not user:
        print('No organization admin user found. Please create one first.')
        return
    
    if not user.organization:
        print(f'User {user.username} does not have an organization assigned.')
        return
    
    organization = user.organization
    print(f'Updating questions for organization: {organization.name}')
    print(f'User: {user.username}')
    
    # Count questions with organization=None
    questions_without_org = SetupQuestion.objects.filter(organization=None)
    count = questions_without_org.count()
    
    print(f'\nFound {count} questions with organization=None')
    
    if count == 0:
        print('No questions to update.')
        return
    
    # Update them
    updated = questions_without_org.update(organization=organization)
    
    print(f'\nUpdated {updated} questions to organization: {organization.name}')
    print('Done!')

if __name__ == '__main__':
    main()

