#!/usr/bin/env python
"""
Helper script to manage users with duplicate email issues.
"""
import os
import sys
import django

# Setup Django
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from users.models import User

def show_user(email):
    """Show user details."""
    try:
        user = User.objects.get(email=email)
        print(f"\n=== User Details ===")
        print(f"ID: {user.id}")
        print(f"Username: {user.username}")
        print(f"Email: {user.email}")
        print(f"Name: {user.get_full_name()}")
        print(f"Role: {user.role}")
        print(f"Organization: {user.organization.name if user.organization else 'None'}")
        print(f"Is Active: {user.is_active}")
        print(f"Date Joined: {user.date_joined}")
        print(f"Last Login: {user.last_login}")
        return user
    except User.DoesNotExist:
        print(f"No user found with email: {email}")
        return None

def delete_user(email):
    """Delete user by email."""
    try:
        user = User.objects.get(email=email)
        username = user.username
        user.delete()
        print(f"\n✓ User '{username}' ({email}) has been deleted successfully.")
        return True
    except User.DoesNotExist:
        print(f"\n✗ No user found with email: {email}")
        return False

def update_user_email(old_email, new_email):
    """Update user's email address."""
    try:
        user = User.objects.get(email=old_email)
        # Check if new email already exists
        if User.objects.filter(email=new_email).exists():
            print(f"\n✗ Email '{new_email}' is already in use by another user.")
            return False
        user.email = new_email
        user.save()
        print(f"\n✓ User email updated from '{old_email}' to '{new_email}'.")
        return True
    except User.DoesNotExist:
        print(f"\n✗ No user found with email: {old_email}")
        return False

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python manage_user.py show <email>          - Show user details")
        print("  python manage_user.py delete <email>        - Delete user")
        print("  python manage_user.py update-email <old_email> <new_email>  - Update email")
        sys.exit(1)
    
    command = sys.argv[1]
    
    if command == 'show':
        if len(sys.argv) < 3:
            print("Error: Email required")
            sys.exit(1)
        show_user(sys.argv[2])
    
    elif command == 'delete':
        if len(sys.argv) < 3:
            print("Error: Email required")
            sys.exit(1)
        email = sys.argv[2]
        print(f"\n⚠ WARNING: This will permanently delete the user with email: {email}")
        confirm = input("Are you sure? (yes/no): ")
        if confirm.lower() == 'yes':
            delete_user(email)
        else:
            print("Operation cancelled.")
    
    elif command == 'update-email':
        if len(sys.argv) < 4:
            print("Error: Old email and new email required")
            sys.exit(1)
        update_user_email(sys.argv[2], sys.argv[3])
    
    else:
        print(f"Unknown command: {command}")
        sys.exit(1)

