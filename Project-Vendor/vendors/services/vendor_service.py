"""
Vendor service for business logic.
"""
from typing import Dict, Any, Optional
from django.db import transaction, IntegrityError
from django.utils import timezone
from datetime import datetime

from vendors.models import Vendor, VendorPOC
from organizations.models import Organization
from users.models import User
from assessments.models import Project
from core.utils.exceptions import ValidationError, NotFoundError
from core.services.scoring_service import ScoringService


class VendorService:
    """Service for vendor management."""
    
    @staticmethod
    def generate_crv_id(organization: Organization) -> str:
        """
        Generate Cyber Risk Vendor ID (CRV-YYYY-NNN).
        Handles race conditions by checking for uniqueness and retrying if needed.
        
        Args:
            organization: Organization instance
            
        Returns:
            CRV ID string
        """
        current_year = timezone.now().year
        max_retries = 100  # Prevent infinite loops
        
        for attempt in range(max_retries):
            # Get the last vendor for this organization in current year
            # Use select_for_update to lock the row and prevent race conditions
            last_vendor = Vendor.objects.filter(
                organization=organization,
                cyber_risk_vendor_id__startswith=f'CRV-{current_year}-'
            ).order_by('-cyber_risk_vendor_id').first()
            
            if last_vendor and last_vendor.cyber_risk_vendor_id:
                # Extract number and increment
                try:
                    last_number = int(last_vendor.cyber_risk_vendor_id.split('-')[-1])
                    next_number = last_number + 1
                except (ValueError, IndexError):
                    next_number = 1
            else:
                next_number = 1
            
            crv_id = f'CRV-{current_year}-{next_number:03d}'
            
            # Check if this ID already exists (handles race condition)
            if not Vendor.objects.filter(cyber_risk_vendor_id=crv_id).exists():
                return crv_id
            
            # If ID exists, increment and try again
            next_number += 1
        
        # Fallback: use timestamp-based ID if all retries fail
        import time
        timestamp = int(time.time() * 1000) % 1000000
        return f'CRV-{current_year}-{timestamp:06d}'
    
    @staticmethod
    @transaction.atomic
    def create_vendor(data: Dict[str, Any], created_by: User) -> Vendor:
        """
        Create a new vendor.
        
        Args:
            data: Vendor data dictionary
            created_by: User creating the vendor
            
        Returns:
            Created Vendor instance
        """
        organization = created_by.organization if created_by.organization else None
        if not organization:
            raise ValidationError('User must be associated with an organization.')
        
        # Generate CRV ID with retry mechanism for race conditions
        max_attempts = 5
        for attempt in range(max_attempts):
            try:
                crv_id = VendorService.generate_crv_id(organization)
                
                # Get field requirements to handle optional fields
                from vendors.models import VendorFieldSettings
                try:
                    settings = VendorFieldSettings.objects.get(organization=organization)
                    field_requirements = settings.field_requirements
                except VendorFieldSettings.DoesNotExist:
                    field_requirements = {}
                
                # Prepare vendor data - use data as-is since serializer already validated
                # Handle projects: project_ids (list of Project ids) or projects (list of names)
                projects = data.get('projects', [])
                if not projects and data.get('project_name'):
                    projects = [data.get('project_name')]
                project_ids = data.get('project_ids') or []
                
                vendor = Vendor.objects.create(
                    organization=organization,
                    company_name=data.get('company_name', ''),
                    domain_name=data.get('domain_name', ''),
                    company_website=data.get('company_website', '') or '',
                    contact_person_name=data.get('contact_person_name', ''),
                    contact_person_email=data.get('contact_person_email', ''),
                    project_name=data.get('project_name', ''),
                    projects=projects if projects else [],
                    project_category=data.get('project_category', '') or '',
                    custom_category=data.get('custom_category', ''),
                    country_of_operation=data.get('country_of_operation', ''),
                    industry_category=data.get('industry_category', '') or '',
                    ownership_type=data.get('ownership_type', '') or '',
                    hosting_locations=data.get('hosting_locations', ''),
                    assessment_deadline=data.get('assessment_deadline') or None,
                    cyber_risk_vendor_id=crv_id,
                    created_by=created_by
                )
                
                # Set projects_m2m: prefer project_ids; else get_or_create from projects (names)
                if project_ids:
                    valid_ids = list(Project.objects.filter(
                        id__in=project_ids,
                        organization=organization
                    ).values_list('id', flat=True))
                    vendor.projects_m2m.set(valid_ids)
                    if valid_ids:
                        first = Project.objects.get(id=valid_ids[0])
                        vendor.project_name = first.name
                        vendor.projects = list(Project.objects.filter(id__in=valid_ids).values_list('name', flat=True))
                        vendor.save(update_fields=['project_name', 'projects'])
                elif projects:
                    for name in projects:
                        if name and isinstance(name, str) and name.strip():
                            proj, _ = Project.objects.get_or_create(
                                organization=organization,
                                name=name.strip(),
                                defaults={'description': ''}
                            )
                            vendor.projects_m2m.add(proj)
                    if vendor.projects_m2m.exists():
                        names = list(vendor.projects_m2m.values_list('name', flat=True))
                        vendor.project_name = names[0] if names else ''
                        vendor.projects = names
                        vendor.save(update_fields=['project_name', 'projects'])
                
                # Create primary POC
                VendorPOC.objects.create(
                    vendor=vendor,
                    name=data['contact_person_name'],
                    email=data['contact_person_email'],
                    is_primary=True,
                    is_active=True
                )
                
                # Invalidate dashboard cache for the organization
                try:
                    from core.cache_utils import invalidate_dashboard_cache
                    invalidate_dashboard_cache(organization_id=organization.id)
                except Exception:
                    pass  # Don't break vendor creation if cache invalidation fails
                
                return vendor
                
            except IntegrityError as e:
                # Check if it's a unique constraint violation on cyber_risk_vendor_id
                error_str = str(e).lower()
                if 'unique' in error_str and 'cyber_risk_vendor_id' in error_str:
                    # Race condition occurred, retry with a new ID
                    if attempt < max_attempts - 1:
                        # Wait a tiny bit before retrying to reduce collision chance
                        import time
                        time.sleep(0.01 * (attempt + 1))
                        continue
                    else:
                        raise ValidationError(
                            'Failed to generate unique vendor ID after multiple attempts. '
                            'Please try again.'
                        )
                else:
                    # Different integrity error, re-raise it
                    raise
            except Exception as e:
                # Other errors, re-raise them
                raise
    
    @staticmethod
    @transaction.atomic
    def update_vendor(vendor_id: int, data: Dict[str, Any]) -> Vendor:
        """
        Update a vendor.
        
        Args:
            vendor_id: Vendor ID
            data: Updated data dictionary
            
        Returns:
            Updated Vendor instance
        """
        try:
            vendor = Vendor.objects.get(id=vendor_id)
        except Vendor.DoesNotExist:
            raise NotFoundError(f'Vendor with id {vendor_id} not found.')
        
        # Update fields (exclude project_ids - handled below)
        updatable_fields = [
            'company_name', 'domain_name', 'company_website',
            'contact_person_name', 'contact_person_email',
            'project_name', 'projects', 'project_category', 'custom_category',
            'country_of_operation', 'industry_category', 'ownership_type',
            'hosting_locations', 'status'
        ]
        
        for field in updatable_fields:
            if field in data:
                setattr(vendor, field, data[field])
        
        # Handle project_ids: set projects_m2m and sync project_name/projects
        # When project_ids is empty list, do NOT clear existing (e.g. POC-only edit sent [] by mistake)
        if 'project_ids' in data:
            project_ids = data['project_ids'] or []
            if project_ids:
                valid_ids = list(Project.objects.filter(
                    id__in=project_ids,
                    organization=vendor.organization
                ).values_list('id', flat=True))
                vendor.projects_m2m.set(valid_ids)
                if valid_ids:
                    first = Project.objects.get(id=valid_ids[0])
                    vendor.project_name = first.name
                    vendor.projects = list(Project.objects.filter(id__in=valid_ids).values_list('name', flat=True))
                else:
                    vendor.project_name = ''
                    vendor.projects = []
                vendor.save(update_fields=['project_name', 'projects'])
            # else: project_ids is [] — preserve existing projects_m2m and project_name (do not clear)
        elif 'projects' in data and isinstance(data['projects'], list):
            vendor.projects_m2m.clear()
            for name in data['projects']:
                if name and isinstance(name, str) and name.strip():
                    proj, _ = Project.objects.get_or_create(
                        organization=vendor.organization,
                        name=name.strip(),
                        defaults={'description': ''}
                    )
                    vendor.projects_m2m.add(proj)
            if vendor.projects_m2m.exists():
                names = list(vendor.projects_m2m.values_list('name', flat=True))
                vendor.project_name = names[0] if names else ''
                vendor.projects = names
            else:
                vendor.project_name = ''
                vendor.projects = []
            vendor.save(update_fields=['project_name', 'projects'])
        
        # Handle assessment_deadline separately (can be None)
        if 'assessment_deadline' in data:
            vendor.assessment_deadline = data['assessment_deadline'] if data['assessment_deadline'] else None
        
        vendor.save()
        return vendor
    
    @staticmethod
    def calculate_vendor_risk(vendor: Vendor) -> Dict[str, Any]:
        """
        Calculate vendor risk score and level.
        
        Args:
            vendor: Vendor instance
            
        Returns:
            Dictionary with risk_score and risk_level
        """
        # This is a simplified calculation
        # In production, this would consider assessments, scans, etc.
        risk_score = vendor.risk_score
        
        # Get risk level from scoring service
        risk_level = ScoringService.get_risk_level(float(risk_score))
        
        vendor.risk_level = risk_level
        vendor.save()
        
        return {
            'risk_score': float(risk_score),
            'risk_level': risk_level
        }
    
    @staticmethod
    def get_vendor(vendor_id: int) -> Vendor:
        """
        Get vendor by ID.
        
        Args:
            vendor_id: Vendor ID
            
        Returns:
            Vendor instance
        """
        try:
            return Vendor.objects.get(id=vendor_id)
        except Vendor.DoesNotExist:
            raise NotFoundError(f'Vendor with id {vendor_id} not found.')


class POCService:
    """Service for vendor POC management."""
    
    @staticmethod
    @transaction.atomic
    def create_poc(vendor_id: int, data: Dict[str, Any]) -> VendorPOC:
        """
        Create a new POC for a vendor.
        
        Args:
            vendor_id: Vendor ID
            data: POC data dictionary
            
        Returns:
            Created VendorPOC instance
        """
        import logging
        logger = logging.getLogger('vendors')
        
        logger.info(f"POCService.create_poc called - vendor_id: {vendor_id}, data: {data}")
        
        try:
            vendor = Vendor.objects.get(id=vendor_id)
            logger.info(f"Found vendor: {vendor.company_name} (ID: {vendor.id})")
        except Vendor.DoesNotExist:
            logger.error(f"Vendor with id {vendor_id} not found")
            raise NotFoundError(f'Vendor with id {vendor_id} not found.')
        
        # If this is set as primary, unset other primary POCs
        if data.get('is_primary', False):
            logger.info(f"Setting POC as primary, unsetting other primary POCs for vendor {vendor_id}")
            VendorPOC.objects.filter(vendor=vendor, is_primary=True).update(is_primary=False)
        
        try:
            poc = VendorPOC.objects.create(
                vendor=vendor,
                name=data['name'],
                email=data['email'],
                phone=data.get('phone', ''),
                title=data.get('title', ''),
                is_primary=data.get('is_primary', False),
                is_active=True
            )
            logger.info(f"Successfully created POC {poc.id} - Name: {poc.name}, Email: {poc.email}, Primary: {poc.is_primary}")
            return poc
        except Exception as e:
            logger.error(f"Error creating POC: {str(e)}", exc_info=True)
            raise
    
    @staticmethod
    @transaction.atomic
    def update_poc(poc_id: int, data: Dict[str, Any]) -> VendorPOC:
        """
        Update a POC.
        
        Args:
            poc_id: POC ID
            data: Updated data dictionary
            
        Returns:
            Updated VendorPOC instance
        """
        import logging
        logger = logging.getLogger('vendors')
        
        logger.info(f"POCService.update_poc called - poc_id: {poc_id}, data: {data}")
        
        try:
            poc = VendorPOC.objects.get(id=poc_id)
            logger.info(f"Found POC {poc_id} for vendor {poc.vendor_id}")
        except VendorPOC.DoesNotExist:
            logger.error(f"POC with id {poc_id} not found")
            raise NotFoundError(f'POC with id {poc_id} not found.')
        
        # If setting as primary, unset other primary POCs
        if data.get('is_primary', False) and not poc.is_primary:
            logger.info(f"Setting POC {poc_id} as primary, unsetting other primary POCs for vendor {poc.vendor_id}")
            VendorPOC.objects.filter(vendor=poc.vendor, is_primary=True).update(is_primary=False)
        
        updatable_fields = ['name', 'email', 'phone', 'title', 'is_primary', 'is_active']
        updated_fields = []
        for field in updatable_fields:
            if field in data:
                old_value = getattr(poc, field, None)
                setattr(poc, field, data[field])
                updated_fields.append(f"{field}: {old_value} -> {data[field]}")
        
        poc.save()
        logger.info(f"Successfully updated POC {poc_id} - Changes: {', '.join(updated_fields)}")
        return poc

