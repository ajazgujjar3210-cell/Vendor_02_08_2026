"""
Custom user manager.
"""
from django.contrib.auth.models import BaseUserManager
from django.contrib.auth import password_validation


class UserManager(BaseUserManager):
    """Custom user manager."""
    
    def create_user(self, username, email, password=None, **extra_fields):
        """Create and save a regular user."""
        if not username:
            raise ValueError('The Username field must be set')
        if not email:
            raise ValueError('The Email field must be set')
        
        email = self.normalize_email(email)
        user = self.model(username=username, email=email, **extra_fields)
        # Validate and set password
        if password is not None:
            password_validation.validate_password(password, user=user)
            user.set_password(password)
        else:
            # For None password, set_password will set an unusable password
            # No validation needed for None passwords
            user.set_password(None)
        user.save(using=self._db)
        return user
    
    def create_superuser(self, username, email, password=None, **extra_fields):
        """Create and save a superuser."""
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('role', 'super_admin')
        
        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')
        
        return self.create_user(username, email, password, **extra_fields)

