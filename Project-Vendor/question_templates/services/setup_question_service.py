"""
Setup question service for business logic.
"""
from typing import Dict, Any, List
from django.db import transaction
from io import BytesIO
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from django.http import HttpResponse

from question_templates.models import SetupQuestion, QuestionTemplate, Question
from organizations.models import Organization
from core.utils.exceptions import ValidationError, NotFoundError


class SetupQuestionService:
    """Service for setup question management."""
    
    @staticmethod
    def export_to_excel(queryset, filename='setup_questions.xlsx'):
        """
        Export setup questions to Excel.
        
        Args:
            queryset: QuerySet of SetupQuestion objects
            filename: Name of the Excel file
            
        Returns:
            HttpResponse with Excel file
        """
        wb = Workbook()
        ws = wb.active
        ws.title = "Setup Questions"
        
        # Header row
        headers = [
            'Question Text', 'Domain', 'Control', 'Framework',
            'Question Type', 'Category', 'Is Required', 'Weightage', 'Order'
        ]
        
        # Style header
        header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
        header_font = Font(bold=True, color="FFFFFF")
        
        for col_num, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_num)
            cell.value = header
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal='center', vertical='center')
        
        # Data rows
        for row_num, question in enumerate(queryset, 2):
            ws.cell(row=row_num, column=1, value=question.question_text)
            ws.cell(row=row_num, column=2, value=question.domain or '')
            ws.cell(row=row_num, column=3, value=question.control or '')
            ws.cell(row=row_num, column=4, value=question.framework or '')
            ws.cell(row=row_num, column=5, value=question.question_type)
            ws.cell(row=row_num, column=6, value=question.category or '')
            ws.cell(row=row_num, column=7, value='Yes' if question.is_required else 'No')
            ws.cell(row=row_num, column=8, value=float(question.weightage))
            ws.cell(row=row_num, column=9, value=question.order)
        
        # Auto-adjust column widths
        for col in ws.columns:
            max_length = 0
            col_letter = col[0].column_letter
            for cell in col:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[col_letter].width = adjusted_width
        
        # Create HTTP response
        response = HttpResponse(
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        
        wb.save(response)
        return response
    
    @staticmethod
    @transaction.atomic
    def import_from_excel(file, organization: Organization = None, force_create: bool = False):
        """
        Import setup questions from Excel file.
        
        Args:
            file: Uploaded Excel file
            organization: Organization instance (optional)
            force_create: If True, always create new questions even if they exist (default: False)
            
        Returns:
            Tuple of (created_count, updated_count, errors)
        """
        try:
            wb = load_workbook(file, read_only=False, data_only=True)
            ws = wb.active
            
            # Read headers
            headers = []
            for cell in ws[1]:
                headers.append(cell.value.lower().strip() if cell.value else '')
            
            # Map headers to field names (flexible matching)
            header_map = {
                'question text': 'question_text',
                'question': 'question_text',
                'questions': 'question_text',
                'question_text': 'question_text',
                'domain': 'domain',
                'domains': 'domain',
                'control': 'control',
                'controls': 'control',
                'framework': 'framework',
                'frameworks': 'framework',
                'mapped frameworks': 'framework',
                'mapped framework': 'framework',
                'question type': 'question_type',
                'type': 'question_type',
                'question_type': 'question_type',
                'category': 'category',
                'categories': 'category',
                'is required': 'is_required',
                'required': 'is_required',
                'is_required': 'is_required',
                'weightage': 'weightage',
                'weight': 'weightage',
                'order': 'order',
                'order number': 'order',
                'sequence': 'order'
            }
            
            created_count = 0
            updated_count = 0
            errors = []
            
            # Process rows
            for row_num, row in enumerate(ws.iter_rows(min_row=2, values_only=False), 2):
                try:
                    # Build data dictionary from row
                    row_data = {}
                    for col_num, cell in enumerate(row):
                        if col_num < len(headers):
                            header = headers[col_num]
                            field_name = header_map.get(header, None)
                            if field_name:
                                value = cell.value
                                if value is not None:
                                    # Convert boolean strings
                                    if field_name == 'is_required':
                                        if isinstance(value, str):
                                            row_data[field_name] = value.lower() in ['yes', 'true', '1', 'y']
                                        else:
                                            row_data[field_name] = bool(value)
                                    # Convert numeric values
                                    elif field_name in ['weightage', 'order']:
                                        try:
                                            row_data[field_name] = float(value) if value else None
                                        except (ValueError, TypeError):
                                            row_data[field_name] = None
                                    else:
                                        row_data[field_name] = str(value).strip() if value else ''
                    
                    # Validate required field
                    if not row_data.get('question_text'):
                        errors.append(f"Row {row_num}: Question Text is required")
                        continue
                    
                    # Set defaults
                    question_text = row_data.get('question_text', '').strip()
                    if not question_text:
                        continue
                    
                    question_type = row_data.get('question_type', 'yes_no')
                    if question_type not in [choice[0] for choice in SetupQuestion.QUESTION_TYPE_CHOICES]:
                        question_type = 'yes_no'
                    
                    category = row_data.get('category', '').strip() or 'custom'
                    if category not in [choice[0] for choice in SetupQuestion.CATEGORY_CHOICES]:
                        category = 'custom'
                    
                    framework = row_data.get('framework', '').strip() or ''
                    if framework:
                        # Normalize framework value - try to match with choices
                        framework_original = framework
                        framework_lower = framework.lower()
                        
                        # Framework mapping for common variations and Excel-specific values
                        framework_mapping = {
                            'iso 27001': 'iso27001',
                            'iso27001': 'iso27001',
                            'iso 27036-3': 'iso27036_3',
                            'iso27036-3': 'iso27036_3',
                            'iso27036_3': 'iso27036_3',
                            'nist 800-53': 'nist800_53',
                            'nist800-53': 'nist800_53',
                            'nist800_53': 'nist800_53',
                            'nist 800-171': 'nist800_171',
                            'nist800-171': 'nist800_171',
                            'nist800_171': 'nist800_171',
                            'nist 800-171a': 'nist800_171',
                            'nist800-171a': 'nist800_171',
                            'nist csf': 'nist800_53',  # Map NIST CSF to NIST 800-53
                            'nist csf function grouping': 'nist800_53',
                            'nist sp 800-14': 'nist800_53',
                            'sbp framework': 'sbp',
                            'sbp': 'sbp',
                            'gdpr': 'gdpr',
                            'pdpa': 'pdpa',
                            'custom': 'custom',
                            # Map other frameworks to custom or closest match
                            'bank negara malaysia - rmit': 'custom',
                            'cbb cyber security risk management': 'custom',
                            'cis csc v8.0': 'custom',
                            'cst (citc) cybersecurity regulatory framework - saudi arabia': 'custom',
                            'emea saudi arabia sama csfv1.0': 'custom',
                            'nca email protection standard': 'custom'
                        }
                        
                        # Try exact match first
                        if framework in [choice[0] for choice in SetupQuestion.FRAMEWORK_CHOICES]:
                            pass  # Keep as is
                        elif framework_lower in framework_mapping:
                            framework = framework_mapping[framework_lower]
                        else:
                            # Try partial match with choice labels
                            matched = False
                            for choice_value, choice_label in SetupQuestion.FRAMEWORK_CHOICES:
                                choice_label_lower = choice_label.lower()
                                # Check if framework contains choice label or vice versa
                                if (framework_lower in choice_label_lower or 
                                    choice_label_lower in framework_lower or
                                    'nist' in framework_lower and 'nist' in choice_label_lower):
                                    framework = choice_value
                                    matched = True
                                    break
                            
                            if not matched:
                                # Try to match by keywords
                                if 'nist' in framework_lower:
                                    if '171' in framework_lower or '171a' in framework_lower:
                                        framework = 'nist800_171'
                                    else:
                                        framework = 'nist800_53'  # Default NIST to 800-53
                                elif 'iso' in framework_lower and '27001' in framework_lower:
                                    framework = 'iso27001'
                                elif 'iso' in framework_lower and ('27036' in framework_lower or '27036-3' in framework_lower):
                                    framework = 'iso27036_3'
                                elif 'sbp' in framework_lower:
                                    framework = 'sbp'
                                elif 'gdpr' in framework_lower:
                                    framework = 'gdpr'
                                elif 'pdpa' in framework_lower:
                                    framework = 'pdpa'
                                else:
                                    # For unknown frameworks, use custom
                                    framework = 'custom'
                    else:
                        framework = ''
                    
                    weightage = row_data.get('weightage')
                    if weightage is None:
                        weightage = 1.0
                    else:
                        try:
                            weightage = float(weightage)
                        except (ValueError, TypeError):
                            weightage = 1.0
                    
                    is_required = row_data.get('is_required', True)
                    order = row_data.get('order', 0) or 0
                    
                    # Check if question already exists (only within the same organization scope)
                    # Use exact match (case-sensitive) to avoid false matches
                    existing = None
                    if not force_create:
                        if organization:
                            # Only match questions within the same organization
                            # Don't match global questions - each org should have its own questions
                            # Use exact match to be more strict
                            existing = SetupQuestion.objects.filter(
                                question_text=question_text,
                                organization=organization
                            ).first()
                        else:
                            # For super_admin (organization=None), only match with organization=None (global questions)
                            existing = SetupQuestion.objects.filter(
                                question_text=question_text,
                                organization=None
                            ).first()
                    
                    if existing and not force_create:
                        # Update existing question within the same organization
                        existing.domain = row_data.get('domain', '').strip() or ''
                        existing.control = row_data.get('control', '').strip() or ''
                        existing.framework = framework
                        existing.question_type = question_type
                        existing.category = category
                        existing.is_required = is_required
                        existing.weightage = weightage
                        existing.order = int(order)
                        existing.save()
                        updated_count += 1
                    else:
                        # Create new question for this organization
                        SetupQuestion.objects.create(
                            organization=organization,
                            question_text=question_text,
                            domain=row_data.get('domain', '').strip() or '',
                            control=row_data.get('control', '').strip() or '',
                            framework=framework,
                            question_type=question_type,
                            category=category,
                            is_required=is_required,
                            weightage=weightage,
                            order=int(order)
                        )
                        created_count += 1
                        
                except Exception as e:
                    errors.append(f"Row {row_num}: {str(e)}")
                    continue
            
            return created_count, updated_count, errors
            
        except Exception as e:
            raise ValidationError(f"Error reading Excel file: {str(e)}")
    
    @staticmethod
    @transaction.atomic
    def create_template_from_questions(question_ids: List[int], template_data: Dict[str, Any], organization: Organization = None, question_weightages: Dict[int, float] = None) -> QuestionTemplate:
        """
        Create a template from selected setup questions.
        
        Args:
            question_ids: List of SetupQuestion IDs
            template_data: Template data (name, description, category, framework)
            organization: Organization instance (optional)
            question_weightages: Dict mapping question_id to weightage (optional)
            
        Returns:
            Created QuestionTemplate instance
        """
        # Get questions in the order they were selected
        questions = SetupQuestion.objects.filter(id__in=question_ids)
        if not questions.exists():
            raise ValidationError('No valid questions selected.')
        
        # Create a mapping to preserve order
        question_map = {q.id: q for q in questions}
        ordered_questions = [question_map[qid] for qid in question_ids if qid in question_map]
        
        # Create template (as draft if status is draft, otherwise published)
        status = template_data.get('status', 'published')
        template = QuestionTemplate.objects.create(
            name=template_data['name'],
            description=template_data.get('description', ''),
            category=template_data.get('category', 'custom'),
            framework=template_data.get('framework', ''),
            scope='organization',
            organization=organization,
            is_active=True,
            status=status
        )
        
        # Create questions in template with custom weightages
        for idx, setup_question in enumerate(ordered_questions):
            # Get weightage from question_weightages dict if provided, otherwise use question's weightage or default to 1.0
            weightage = 1.0
            if question_weightages and setup_question.id in question_weightages:
                weightage = float(question_weightages[setup_question.id])
            elif setup_question.weightage:
                weightage = float(setup_question.weightage)
            
            Question.objects.create(
                template=template,
                question_text=setup_question.question_text,
                question_type=setup_question.question_type,
                category=setup_question.category,
                domain=setup_question.domain,
                control=setup_question.control,
                framework=setup_question.framework or '',
                order=idx,
                is_required=setup_question.is_required,
                weightage=weightage
            )
        
        return template

