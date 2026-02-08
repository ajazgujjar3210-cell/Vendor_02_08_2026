"""
Report generation service for questionnaires.
"""
from io import BytesIO
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.graphics.shapes import Drawing
from reportlab.graphics.charts.piecharts import Pie

from questionnaires.models import Questionnaire
from vendors.models import VendorPOC


class QuestionnaireReportService:
    """Service for generating questionnaire reports."""
    
    @staticmethod
    def generate_pdf_report(questionnaire_id: int) -> BytesIO:
        """
        Generate a PDF report for a questionnaire with questions and answers.
        
        Args:
            questionnaire_id: Questionnaire ID
            
        Returns:
            BytesIO object containing the PDF
        """
        try:
            questionnaire = Questionnaire.objects.select_related(
                'vendor', 'project'
            ).prefetch_related(
                'questions__question',
                'responses__question'
            ).get(id=questionnaire_id)
        except Questionnaire.DoesNotExist:
            raise ValueError(f'Questionnaire with id {questionnaire_id} not found.')
        
        # Check if questionnaire is completed (100%)
        if questionnaire.status != 'completed' or questionnaire.completion_percentage < 100:
            raise ValueError('Report can only be generated for completed questionnaires (100% completion).')
        
        # Create a BytesIO buffer for the PDF
        buffer = BytesIO()
        
        # Create the PDF document with title metadata
        vendor_name = questionnaire.vendor.company_name
        doc = SimpleDocTemplate(
            buffer, 
            pagesize=letter, 
            rightMargin=72, 
            leftMargin=72, 
            topMargin=72, 
            bottomMargin=18,
            title=f"Questionnaire Report - {vendor_name}"
        )
        
        # Container for the 'Flowable' objects
        elements = []
        
        # Define styles
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor('#0066FF'),
            spaceAfter=30,
            alignment=TA_CENTER
        )
        
        heading_style = ParagraphStyle(
            'CustomHeading',
            parent=styles['Heading2'],
            fontSize=16,
            textColor=colors.HexColor('#00C8FF'),
            spaceAfter=12,
            spaceBefore=12
        )
        
        # Title
        elements.append(Paragraph("Questionnaire Report", title_style))
        elements.append(Spacer(1, 0.2*inch))
        
        # Calculate compliance status for pie chart
        questions = questionnaire.questions.all().order_by('order', 'id')
        responses_map = {r.question_id: r for r in questionnaire.responses.all()}
        
        compliant_count = 0
        non_compliant_count = 0
        partial_count = 0
        total_answered = 0
        
        for questionnaire_question in questions:
            response = responses_map.get(questionnaire_question.id)
            if response and response.answer:
                total_answered += 1
                answer = response.answer.lower().strip()
                if answer in ['yes', 'y']:
                    compliant_count += 1
                elif answer in ['no', 'n']:
                    non_compliant_count += 1
                elif answer in ['partial', 'partially']:
                    partial_count += 1
        
        # 1. OVERVIEW SECTION (Metadata)
        elements.append(Paragraph("Overview", heading_style))
        elements.append(Spacer(1, 0.1*inch))
        
        # Project display: from project FK or project_name
        project_display = (questionnaire.project.name if questionnaire.project else questionnaire.project_name) or 'N/A'
        # Assessment type display
        type_display = questionnaire.get_assessment_type_display() if questionnaire.assessment_type else 'N/A'
        # Assessment scope: map codes to labels
        scope_codes = questionnaire.assessment_scope or []
        scope_labels = [dict(Questionnaire.ASSESSMENT_SCOPE_CHOICES).get(c, c) for c in scope_codes]
        scope_display = ', '.join(scope_labels) if scope_labels else 'N/A'
        
        # Questionnaire metadata - Use Paragraph for text wrapping
        metadata_data = [
            ['Questionnaire Title:', Paragraph(questionnaire.title, styles['Normal'])],
            ['Vendor:', Paragraph(questionnaire.vendor.company_name, styles['Normal'])],
            ['Project:', project_display],
            ['Assessment Type:', type_display],
            ['Assessment Scope:', scope_display],
            ['Status:', questionnaire.get_status_display()],
            ['Completion:', f"{int(questionnaire.completion_percentage)}%"],
            ['Sent At:', questionnaire.sent_at.strftime('%Y-%m-%d %H:%M:%S') if questionnaire.sent_at else 'N/A'],
            ['Completed At:', questionnaire.completed_at.strftime('%Y-%m-%d %H:%M:%S') if questionnaire.completed_at else 'N/A'],
            ['Deadline:', questionnaire.deadline.strftime('%Y-%m-%d %H:%M:%S') if questionnaire.deadline else 'No deadline'],
            ['Generated At:', datetime.now().strftime('%Y-%m-%d %H:%M:%S')],
        ]
        
        if questionnaire.description:
            metadata_data.insert(2, ['Description:', Paragraph(questionnaire.description, styles['Normal'])])
        
        metadata_table = Table(metadata_data, colWidths=[2*inch, 4*inch])
        metadata_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#E0F2FE')),  # Ocean blue background
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (0, -1), 'LEFT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#BAE6FD')),  # Light cyan border
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('WORDWRAP', (1, 0), (1, -1), True),
        ]))
        
        elements.append(metadata_table)
        elements.append(Spacer(1, 0.3*inch))
        
        # 2. SUMMARY SECTION
        elements.append(Paragraph("Summary", heading_style))
        elements.append(Spacer(1, 0.1*inch))
        
        total_questions = questions.count()
        answered_questions = len([q for q in questions if responses_map.get(q.id) and responses_map[q.id].answer])
        unanswered_questions = total_questions - answered_questions
        
        summary_data = [
            ['Metric', 'Count'],
            ['Total Questions', str(total_questions)],
            ['Answered Questions', str(answered_questions)],
            ['Unanswered Questions', str(unanswered_questions)],
            ['Completion Percentage', f"{int(questionnaire.completion_percentage)}%"],
        ]
        
        summary_table = Table(summary_data, colWidths=[3*inch, 3*inch])
        summary_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#00C8FF')),  # Ocean cyan header
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 11),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#E0F2FE')),  # Light ocean blue border
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F0F9FF')]),  # Light ocean blue alternate
        ]))
        
        elements.append(summary_table)
        elements.append(Spacer(1, 0.3*inch))
        
        # 3. PIE CHART SECTION (Compliance Status Overview)
        if total_answered > 0:
            elements.append(Paragraph("Compliance Status Overview", heading_style))
            elements.append(Spacer(1, 0.1*inch))
            
            # Create pie chart
            drawing = Drawing(400, 200)
            pie = Pie()
            pie.x = 65
            pie.y = 15
            pie.width = 150
            pie.height = 150
            
            # Prepare data for pie chart with percentages
            data = []
            labels = []
            colors_list = []
            
            # Calculate percentages
            compliant_percentage = round((compliant_count / total_answered) * 100, 1) if total_answered > 0 else 0
            non_compliant_percentage = round((non_compliant_count / total_answered) * 100, 1) if total_answered > 0 else 0
            partial_percentage = round((partial_count / total_answered) * 100, 1) if total_answered > 0 else 0
            
            if compliant_count > 0:
                data.append(compliant_count)
                labels.append(f'{compliant_percentage}% Compliant')
                colors_list.append(colors.HexColor('#10B981'))  # Green
            
            if non_compliant_count > 0:
                data.append(non_compliant_count)
                labels.append(f'{non_compliant_percentage}% Non-Compliant')
                colors_list.append(colors.HexColor('#EF4444'))  # Red
            
            if partial_count > 0:
                data.append(partial_count)
                labels.append(f'{partial_percentage}% Partial')
                colors_list.append(colors.HexColor('#F59E0B'))  # Orange
            
            if data:
                pie.data = data
                pie.labels = labels
                pie.slices.strokeWidth = 0.5
                pie.slices.strokeColor = colors.white
                
                # Apply colors
                for i, color in enumerate(colors_list):
                    pie.slices[i].fillColor = color
                
                # Add labels
                pie.sideLabels = 1
                pie.simpleLabels = 0
                
                drawing.add(pie)
                
                # Add drawing directly to PDF (ReportLab supports Drawing objects)
                try:
                    elements.append(drawing)
                except Exception as e:
                    # Fallback: if drawing fails, show table instead
                    import logging
                    logger = logging.getLogger('questionnaires')
                    logger.warning(f"Failed to render pie chart: {str(e)}")
                    compliance_data = [
                        ['Compliance Status', 'Count', 'Percentage'],
                    ]
                    
                    if compliant_count > 0:
                        compliance_data.append([
                            'Compliant',
                            str(compliant_count),
                            f"{round((compliant_count / total_answered) * 100, 1)}%"
                        ])
                    
                    if non_compliant_count > 0:
                        compliance_data.append([
                            'Non-Compliant',
                            str(non_compliant_count),
                            f"{round((non_compliant_count / total_answered) * 100, 1)}%"
                        ])
                    
                    if partial_count > 0:
                        compliance_data.append([
                            'Partial',
                            str(partial_count),
                            f"{round((partial_count / total_answered) * 100, 1)}%"
                        ])
                    
                    compliance_table = Table(compliance_data, colWidths=[2*inch, 1.5*inch, 1.5*inch])
                    compliance_table.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#00C8FF')),  # Ocean cyan header
                        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                        ('FONTSIZE', (0, 0), (-1, -1), 11),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                        ('TOPPADDING', (0, 0), (-1, -1), 8),
                        ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#E0F2FE')),  # Light ocean blue border
                        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [
                            colors.HexColor('#CFFAFE'),  # Very light cyan for compliant
                            colors.HexColor('#F0F9FF'),  # Light ocean blue for non-compliant
                            colors.HexColor('#BAE6FD')   # Light cyan for partial
                        ]),
                    ]))
                    elements.append(compliance_table)
            
            elements.append(Spacer(1, 0.3*inch))
        
        # 4. QUESTIONS AND ANSWERS SECTION
        elements.append(Paragraph("Questions and Answers", heading_style))
        elements.append(Spacer(1, 0.1*inch))
        
        if not questions.exists():
            elements.append(Paragraph("No questions found in this questionnaire.", styles['Normal']))
        else:
            for idx, questionnaire_question in enumerate(questions, 1):
                question = questionnaire_question.question
                response = responses_map.get(questionnaire_question.id)
                
                # Question header
                question_number = f"Question {idx}"
                if question.is_required:
                    question_number += " (Required)"
                
                elements.append(Paragraph(question_number, styles['Heading3']))
                elements.append(Spacer(1, 0.1*inch))
                
                # Question details - Use Paragraph for text wrapping
                question_data = [
                    ['Question Text:', Paragraph(question.question_text, styles['Normal'])],
                    ['Question Type:', question.get_question_type_display()],
                ]
                
                if question.category:
                    question_data.append(['Category:', question.category])
                
                question_table = Table(question_data, colWidths=[1.5*inch, 4.5*inch])
                question_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#F9FAFB')),
                    ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
                    ('ALIGN', (0, 0), (0, -1), 'LEFT'),
                    ('ALIGN', (1, 0), (1, -1), 'LEFT'),
                    ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, -1), 10),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                    ('TOPPADDING', (0, 0), (-1, -1), 6),
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ('WORDWRAP', (1, 0), (1, -1), True),
                ]))
                
                elements.append(question_table)
                elements.append(Spacer(1, 0.15*inch))
                
                # Answer section - Use Paragraph for text wrapping
                if response and response.answer:
                    answer_data = [
                        ['Answer:', Paragraph(str(response.answer), styles['Normal'])],
                    ]
                    
                    if response.evidence:
                        answer_data.append(['Evidence URL:', Paragraph(str(response.evidence), styles['Normal'])])
                    
                    if response.notes:
                        answer_data.append(['Additional Notes:', Paragraph(str(response.notes), styles['Normal'])])
                    
                    answer_data.append(['Answered At:', response.created_at.strftime('%Y-%m-%d %H:%M:%S')])
                    
                    answer_table = Table(answer_data, colWidths=[1.5*inch, 4.5*inch])
                    answer_table.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (0, 0), colors.HexColor('#ECFDF5')),
                        ('BACKGROUND', (0, 1), (-1, -1), colors.white),
                        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
                        ('ALIGN', (0, 0), (0, -1), 'LEFT'),
                        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
                        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
                        ('FONTSIZE', (0, 0), (-1, -1), 10),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                        ('TOPPADDING', (0, 0), (-1, -1), 6),
                        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                        ('GRID', (0, 0), (-1, -1), 1, colors.grey),
                        ('WORDWRAP', (1, 0), (1, -1), True),
                    ]))
                    
                    elements.append(answer_table)
                else:
                    elements.append(Paragraph(
                        "<b>Answer:</b> No response provided",
                        ParagraphStyle('NoAnswer', parent=styles['Normal'], textColor=colors.HexColor('#DC2626'))
                    ))
                
                elements.append(Spacer(1, 0.3*inch))
                
                # Add page break if too many questions
                if idx % 5 == 0 and idx < questions.count():
                    elements.append(PageBreak())
        
        # Footer
        elements.append(Spacer(1, 0.5*inch))
        elements.append(Paragraph("Generated by CXOC - Vendor Assessment Platform", 
                                 ParagraphStyle('Footer', parent=styles['Normal'], 
                                               fontSize=8, textColor=colors.grey, 
                                               alignment=TA_CENTER)))
        
        # Build PDF
        doc.build(elements)
        
        # Get the value of the BytesIO buffer
        buffer.seek(0)
        return buffer
    
    @staticmethod
    def generate_declined_consent_report(questionnaire_id: int) -> BytesIO:
        """
        Generate a PDF report for a declined questionnaire showing who declined.
        
        Args:
            questionnaire_id: Questionnaire ID
            
        Returns:
            BytesIO object containing the PDF
        """
        try:
            questionnaire = Questionnaire.objects.select_related(
                'vendor'
            ).get(id=questionnaire_id)
        except Questionnaire.DoesNotExist:
            raise ValueError(f'Questionnaire with id {questionnaire_id} not found.')
        
        # Check if questionnaire is declined
        if questionnaire.status != 'declined':
            raise ValueError('Report can only be generated for declined questionnaires.')
        
        # Get primary POC
        primary_poc = questionnaire.vendor.pocs.filter(is_primary=True, is_active=True).first()
        
        # Create a BytesIO buffer for the PDF
        buffer = BytesIO()
        
        # Create the PDF document with title metadata
        vendor_name = questionnaire.vendor.company_name
        doc = SimpleDocTemplate(
            buffer, 
            pagesize=letter, 
            rightMargin=72, 
            leftMargin=72, 
            topMargin=72, 
            bottomMargin=18,
            title=f"Declined Consent Report - {vendor_name}"
        )
        
        # Container for the 'Flowable' objects
        elements = []
        
        # Define styles
        styles = getSampleStyleSheet()
        
        # Custom styles
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor('#0066FF'),
            spaceAfter=30,
            alignment=TA_CENTER
        )
        
        heading_style = ParagraphStyle(
            'CustomHeading',
            parent=styles['Heading2'],
            fontSize=16,
            textColor=colors.HexColor('#0066FF'),
            spaceAfter=12,
            spaceBefore=20
        )
        
        # Title
        elements.append(Paragraph("Security Scan Consent Declined Report", title_style))
        elements.append(Spacer(1, 0.3*inch))
        
        # Report Date
        report_date = datetime.now().strftime('%B %d, %Y at %I:%M %p')
        elements.append(Paragraph(f"<b>Report Generated:</b> {report_date}", styles['Normal']))
        elements.append(Spacer(1, 0.2*inch))
        
        # Questionnaire Information
        elements.append(Paragraph("Questionnaire Information", heading_style))
        
        questionnaire_data = [
            ['Questionnaire Title:', questionnaire.title],
            ['Vendor:', questionnaire.vendor.company_name],
            ['Status:', questionnaire.get_status_display()],
            ['Sent At:', questionnaire.sent_at.strftime('%Y-%m-%d %H:%M:%S') if questionnaire.sent_at else 'N/A'],
            ['Deadline:', questionnaire.deadline.strftime('%Y-%m-%d') if questionnaire.deadline else 'Not specified'],
        ]
        
        questionnaire_table = Table(questionnaire_data, colWidths=[2.5*inch, 4*inch])
        questionnaire_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#F0F0F0')),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
        ]))
        elements.append(questionnaire_table)
        elements.append(Spacer(1, 0.3*inch))
        
        # Decline Information
        elements.append(Paragraph("Decline Information", heading_style))
        
        decline_data = [
            ['Status:', 'Declined'],
            ['Reason:', 'Vendor declined security scan consent'],
        ]
        
        if questionnaire.updated_at:
            decline_data.append(['Declined At:', questionnaire.updated_at.strftime('%Y-%m-%d %H:%M:%S')])
        
        decline_table = Table(decline_data, colWidths=[2.5*inch, 4*inch])
        decline_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#FFE5E5')),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
        ]))
        elements.append(decline_table)
        elements.append(Spacer(1, 0.3*inch))
        
        # Vendor Contact Information
        elements.append(Paragraph("Vendor Contact Information", heading_style))
        
        if primary_poc:
            contact_data = [
                ['Contact Person Name:', primary_poc.name],
                ['Email:', primary_poc.email],
                ['Title:', primary_poc.title if primary_poc.title else 'N/A'],
                ['Phone:', primary_poc.phone if primary_poc.phone else 'N/A'],
                ['Is Primary Contact:', 'Yes'],
            ]
        else:
            contact_data = [
                ['Contact Person Name:', questionnaire.vendor.contact_person_name or 'N/A'],
                ['Email:', questionnaire.vendor.contact_person_email or 'N/A'],
                ['Note:', 'No primary POC found. Using vendor contact information.'],
            ]
        
        contact_table = Table(contact_data, colWidths=[2.5*inch, 4*inch])
        contact_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#E5F3FF')),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
        ]))
        elements.append(contact_table)
        elements.append(Spacer(1, 0.3*inch))
        
        # Additional Vendor Information
        elements.append(Paragraph("Additional Vendor Details", heading_style))
        
        vendor_data = [
            ['Company Name:', questionnaire.vendor.company_name],
            ['Domain Name:', questionnaire.vendor.domain_name or 'N/A'],
            ['Company Website:', questionnaire.vendor.company_website or 'N/A'],
        ]
        
        vendor_table = Table(vendor_data, colWidths=[2.5*inch, 4*inch])
        vendor_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#F0F0F0')),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
        ]))
        elements.append(vendor_table)
        elements.append(Spacer(1, 0.3*inch))
        
        # Footer note
        elements.append(Spacer(1, 0.2*inch))
        footer_style = ParagraphStyle(
            'Footer',
            parent=styles['Normal'],
            fontSize=9,
            textColor=colors.grey,
            alignment=TA_CENTER
        )
        elements.append(Paragraph("This report was automatically generated by CXOC - Vendor Assessment Platform", footer_style))
        
        # Build PDF
        doc.build(elements)
        buffer.seek(0)
        
        return buffer

    @staticmethod
    def generate_excel_report(questionnaire_id: int) -> BytesIO:
        """Generate an Excel report for a completed questionnaire. Returns BytesIO with .xlsx."""
        from openpyxl import Workbook
        from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
        from openpyxl.utils import get_column_letter

        questionnaire = Questionnaire.objects.select_related(
            'vendor', 'project'
        ).prefetch_related(
            'questions__question',
            'responses__question'
        ).get(id=questionnaire_id)
        if questionnaire.status != 'completed' or questionnaire.completion_percentage < 100:
            raise ValueError('Report can only be generated for completed questionnaires (100% completion).')

        wb = Workbook()
        ws_overview = wb.active
        ws_overview.title = "Overview"
        project_display = (questionnaire.project.name if questionnaire.project else questionnaire.project_name) or 'N/A'
        type_display = questionnaire.get_assessment_type_display() if questionnaire.assessment_type else 'N/A'
        scope_codes = questionnaire.assessment_scope or []
        scope_labels = [dict(Questionnaire.ASSESSMENT_SCOPE_CHOICES).get(c, c) for c in scope_codes]
        scope_display = ', '.join(scope_labels) if scope_labels else 'N/A'
        overview_data = [
            ['Questionnaire Title', questionnaire.title],
            ['Vendor', questionnaire.vendor.company_name],
            ['Project', project_display],
            ['Assessment Type', type_display],
            ['Assessment Scope', scope_display],
            ['Status', questionnaire.get_status_display()],
            ['Completion', f"{int(questionnaire.completion_percentage)}%"],
            ['Sent At', questionnaire.sent_at.strftime('%Y-%m-%d %H:%M:%S') if questionnaire.sent_at else 'N/A'],
            ['Completed At', questionnaire.completed_at.strftime('%Y-%m-%d %H:%M:%S') if questionnaire.completed_at else 'N/A'],
            ['Deadline', questionnaire.deadline.strftime('%Y-%m-%d %H:%M:%S') if questionnaire.deadline else 'No deadline'],
            ['Generated At', datetime.now().strftime('%Y-%m-%d %H:%M:%S')],
        ]
        for r, (k, v) in enumerate(overview_data, 1):
            ws_overview.cell(row=r, column=1, value=k)
            ws_overview.cell(row=r, column=2, value=v)
        ws_overview.column_dimensions['A'].width = 22
        ws_overview.column_dimensions['B'].width = 50

        questions = questionnaire.questions.all().order_by('order', 'id')
        responses_map = {r.question_id: r for r in questionnaire.responses.all()}
        total_q = questions.count()
        answered = len([q for q in questions if responses_map.get(q.id) and responses_map[q.id].answer])
        ws_summary = wb.create_sheet("Summary")
        ws_summary.append(['Metric', 'Count'])
        ws_summary.append(['Total Questions', total_q])
        ws_summary.append(['Answered', answered])
        ws_summary.append(['Unanswered', total_q - answered])
        ws_summary.append(['Completion %', int(questionnaire.completion_percentage)])

        ws_qa = wb.create_sheet("Questions & Answers")
        ws_qa.append(['#', 'Question Text', 'Question Type', 'Answer', 'Evidence', 'Notes', 'Answered At'])
        header_fill = PatternFill(start_color='00C8FF', end_color='00C8FF', fill_type='solid')
        for c in range(1, 8):
            ws_qa.cell(row=1, column=c).fill = header_fill
            ws_qa.cell(row=1, column=c).font = Font(bold=True)
        for idx, qq in enumerate(questions, 1):
            q = qq.question
            resp = responses_map.get(qq.id)
            answer = resp.answer if resp and resp.answer else ''
            evidence = resp.evidence if resp and resp.evidence else ''
            notes = resp.notes if resp and resp.notes else ''
            answered_at = resp.created_at.strftime('%Y-%m-%d %H:%M:%S') if resp and resp.created_at else ''
            ws_qa.append([idx, q.question_text or '', q.get_question_type_display(), answer, evidence, notes, answered_at])
        ws_qa.column_dimensions['A'].width = 6
        ws_qa.column_dimensions['B'].width = 45
        ws_qa.column_dimensions['C'].width = 14
        ws_qa.column_dimensions['D'].width = 20
        ws_qa.column_dimensions['E'].width = 25
        ws_qa.column_dimensions['F'].width = 25
        ws_qa.column_dimensions['G'].width = 18

        out = BytesIO()
        wb.save(out)
        out.seek(0)
        return out

    @staticmethod
    def generate_declined_excel_report(questionnaire_id: int) -> BytesIO:
        """Generate Excel report for a declined questionnaire. Returns BytesIO with .xlsx."""
        from openpyxl import Workbook

        questionnaire = Questionnaire.objects.select_related('vendor').get(id=questionnaire_id)
        if questionnaire.status != 'declined':
            raise ValueError('Report can only be generated for declined questionnaires.')
        primary_poc = questionnaire.vendor.pocs.filter(is_primary=True, is_active=True).first()

        wb = Workbook()
        ws = wb.active
        ws.title = "Declined Report"
        ws.append(['Questionnaire Information', ''])
        ws.append(['Questionnaire Title', questionnaire.title])
        ws.append(['Vendor', questionnaire.vendor.company_name])
        ws.append(['Status', questionnaire.get_status_display()])
        ws.append(['Sent At', questionnaire.sent_at.strftime('%Y-%m-%d %H:%M:%S') if questionnaire.sent_at else 'N/A'])
        ws.append(['Deadline', questionnaire.deadline.strftime('%Y-%m-%d') if questionnaire.deadline else 'Not specified'])
        ws.append([''])
        ws.append(['Decline Information', ''])
        ws.append(['Status', 'Declined'])
        ws.append(['Reason', 'Vendor declined security scan consent'])
        if questionnaire.updated_at:
            ws.append(['Declined At', questionnaire.updated_at.strftime('%Y-%m-%d %H:%M:%S')])
        ws.append([''])
        ws.append(['Vendor Contact', ''])
        if primary_poc:
            ws.append(['Contact Name', primary_poc.name])
            ws.append(['Email', primary_poc.email])
            ws.append(['Phone', primary_poc.phone or 'N/A'])
        else:
            ws.append(['Contact Name', questionnaire.vendor.contact_person_name or 'N/A'])
            ws.append(['Email', questionnaire.vendor.contact_person_email or 'N/A'])
        ws.column_dimensions['A'].width = 24
        ws.column_dimensions['B'].width = 50

        buffer = BytesIO()
        wb.save(buffer)
        buffer.seek(0)
        return buffer
