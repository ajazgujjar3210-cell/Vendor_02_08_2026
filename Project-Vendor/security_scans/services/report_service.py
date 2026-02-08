"""
Report generation service for security scans.
"""
from io import BytesIO
from datetime import datetime
import re
import html
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether, Image
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.graphics.shapes import Drawing, Circle, Rect
from reportlab.graphics.charts.piecharts import Pie
from reportlab.platypus.frames import Frame
from reportlab.platypus.doctemplate import PageTemplate, BaseDocTemplate

from security_scans.models import SecurityScan


class ReportService:
    """Service for generating security scan reports."""
    
    @staticmethod
    def sanitize_html_for_reportlab(text: str) -> str:
        """
        Sanitize HTML text to remove unsupported attributes for ReportLab Paragraph.
        ReportLab only supports limited HTML attributes, so we need to strip unsupported ones.
        
        Args:
            text: HTML text that may contain unsupported attributes
            
        Returns:
            Sanitized HTML text with only supported attributes
        """
        if not text:
            return ""
        
        # Convert to string if not already
        text = str(text)
        
        # ReportLab supported attributes (from the error message)
        supported_attrs = {
            'backColor', 'backcolor', 'bgcolor', 'color', 'dest', 'destination',
            'face', 'fg', 'fontName', 'fontSize', 'fontname', 'fontsize',
            'href', 'link', 'name', 'size', 'target', 'textColor', 'textcolor',
            'ucolor', 'ugap', 'ukind', 'underline', 'underlineColor', 'underlineGap',
            'underlineKind', 'underlineOffset', 'underlineWidth', 'underlinecolor',
            'underlinegap', 'underlinekind', 'underlineoffset', 'underlinewidth',
            'uoffset', 'width'
        }
        
        # Function to clean attributes in a tag
        def clean_tag_attrs(match):
            tag_name = match.group(1).lower()
            attrs_str = match.group(2) if match.group(2) else ""
            closing = match.group(3)
            
            # For anchor tags, validate href before keeping
            if tag_name == 'a':
                # If href is empty, invalid, or just "#", remove the tag entirely
                # Extract href value
                href_match = re.search(r'href\s*=\s*(["\'])(.*?)\1|href\s*=\s*(\S+)', attrs_str, re.IGNORECASE)
                if href_match:
                    href_value = href_match.group(2) if href_match.group(2) else (href_match.group(3) if href_match.group(3) else '')
                    # Remove tags with empty href, "#", or invalid URLs
                    if not href_value or href_value == '#' or href_value.strip() == '':
                        return ''  # Remove the tag completely
                    # Validate URL scheme
                    if not href_value.startswith(('http://', 'https://', 'mailto:', 'ftp://')):
                        # If it's not a valid URL scheme, remove the tag
                        return ''
            
            if not attrs_str:
                return f"<{tag_name}{closing}>"
            
            # Parse attributes and keep only supported ones
            # Match attribute="value" or attribute='value' or attribute=value
            attr_pattern = r'(\w+)\s*=\s*(["\'])(.*?)\2|(\w+)\s*=\s*(\S+)'
            attrs = re.findall(attr_pattern, attrs_str)
            
            cleaned_attrs = []
            for attr_match in attrs:
                if attr_match[0]:  # attribute="value" format
                    attr_name = attr_match[0].lower()
                    attr_value = attr_match[2]
                    quote = attr_match[1]
                else:  # attribute=value format
                    attr_name = attr_match[3].lower()
                    attr_value = attr_match[4]
                    quote = '"'
                
                # Special handling for href attribute
                if attr_name == 'href':
                    # Validate href value
                    if not attr_value or attr_value == '#' or attr_value.strip() == '':
                        continue  # Skip invalid href
                    # Only keep valid URL schemes
                    if not attr_value.startswith(('http://', 'https://', 'mailto:', 'ftp://')):
                        continue  # Skip invalid URL schemes
                
                # Keep only supported attributes
                if attr_name in supported_attrs:
                    cleaned_attrs.append(f'{attr_name}={quote}{attr_value}{quote}')
            
            cleaned_attrs_str = ' ' + ' '.join(cleaned_attrs) if cleaned_attrs else ''
            return f"<{tag_name}{cleaned_attrs_str}{closing}>"
        
        # Remove script and style tags completely (they're not supported anyway)
        text = re.sub(r'<script[^>]*>.*?</script>', '', text, flags=re.IGNORECASE | re.DOTALL)
        text = re.sub(r'<style[^>]*>.*?</style>', '', text, flags=re.IGNORECASE | re.DOTALL)
        
        # Remove anchor tags with invalid href before processing
        # Remove <a> tags with href="#" or empty href
        text = re.sub(r'<a[^>]*href\s*=\s*["\']?#["\']?[^>]*>', '', text, flags=re.IGNORECASE)
        text = re.sub(r'<a[^>]*href\s*=\s*["\']?["\']?[^>]*>', '', text, flags=re.IGNORECASE)
        
        # Clean all HTML tags
        # Match opening tags: <tag attr="value"> or <tag/>
        text = re.sub(r'<(\w+)([^>]*?)(/?>)', clean_tag_attrs, text, flags=re.IGNORECASE)
        
        # Remove any remaining empty anchor tags or tags that were converted to empty strings
        text = re.sub(r'<a[^>]*></a>', '', text, flags=re.IGNORECASE)
        text = re.sub(r'<a[^>]*/>', '', text, flags=re.IGNORECASE)
        
        # If the text is too complex or contains many unsupported tags, convert to plain text
        # Check if there are too many HTML tags that might cause issues
        tag_count = len(re.findall(r'<[^>]+>', text))
        if tag_count > 50:  # Too many tags, might be complex HTML
            # Convert HTML entities and strip tags, keeping only text
            text = html.unescape(text)
            text = re.sub(r'<[^>]+>', ' ', text)  # Replace tags with spaces
            text = re.sub(r'\s+', ' ', text).strip()  # Normalize whitespace
        
        return text
    
    @staticmethod
    def generate_pdf_report(scan_id: int) -> BytesIO:
        """
        Generate a PDF report for a security scan.
        
        Args:
            scan_id: SecurityScan ID
            
        Returns:
            BytesIO object containing the PDF
        """
        try:
            scan = SecurityScan.objects.select_related('vendor', 'initiated_by').prefetch_related('findings').get(id=scan_id)
        except SecurityScan.DoesNotExist:
            raise ValueError(f'Scan with id {scan_id} not found.')
        
        if scan.status != 'completed':
            raise ValueError('Report can only be generated for completed scans.')
        
        # Create a BytesIO buffer for the PDF
        buffer = BytesIO()
        
        # Create the PDF document with title metadata
        vendor_name = scan.vendor.company_name if scan.vendor else 'Unknown Vendor'
        doc = SimpleDocTemplate(
            buffer, 
            pagesize=letter, 
            rightMargin=50, 
            leftMargin=50, 
            topMargin=80, 
            bottomMargin=50,
            title=f"Security Assessment Report - {vendor_name}"
        )
        
        # Container for the 'Flowable' objects
        elements = []
        
        # Define enterprise-level styles
        styles = getSampleStyleSheet()
        
        # Cover Page Header Style
        cover_header_style = ParagraphStyle(
            'CoverHeader',
            parent=styles['Normal'],
            fontSize=32,
            textColor=colors.HexColor('#0F172A'),
            spaceAfter=10,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold',
            leading=38
        )
        
        # Cover Page Subtitle Style
        cover_subtitle_style = ParagraphStyle(
            'CoverSubtitle',
            parent=styles['Normal'],
            fontSize=18,
            textColor=colors.HexColor('#475569'),
            spaceAfter=40,
            alignment=TA_CENTER,
            fontName='Helvetica',
            leading=22
        )
        
        # Main Title Style
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=28,
            textColor=colors.HexColor('#0F172A'),
            spaceAfter=20,
            spaceBefore=20,
            alignment=TA_LEFT,
            fontName='Helvetica-Bold',
            leading=34,
            borderWidth=0,
            borderPadding=0
        )
        
        # Section Heading Style
        heading_style = ParagraphStyle(
            'CustomHeading',
            parent=styles['Heading2'],
            fontSize=18,
            textColor=colors.HexColor('#0F172A'),
            spaceAfter=14,
            spaceBefore=24,
            fontName='Helvetica-Bold',
            leading=22,
            borderWidth=0,
            borderPadding=0,
            borderColor=colors.HexColor('#00C8FF'),
            leftIndent=0
        )
        
        # Subheading Style
        subheading_style = ParagraphStyle(
            'SubHeading',
            parent=styles['Heading3'],
            fontSize=14,
            textColor=colors.HexColor('#1E293B'),
            spaceAfter=10,
            spaceBefore=16,
            fontName='Helvetica-Bold',
            leading=18
        )
        
        # Body Text Style
        body_style = ParagraphStyle(
            'BodyText',
            parent=styles['Normal'],
            fontSize=11,
            textColor=colors.HexColor('#334155'),
            spaceAfter=8,
            leading=14,
            alignment=TA_JUSTIFY
        )
        
        # Cover Page - Professional Header
        cover_header = Table([
            [Paragraph("SECURITY ASSESSMENT REPORT", cover_header_style)],
            [Paragraph("Vendor Risk Management", cover_subtitle_style)]
        ], colWidths=[6.5*inch])
        cover_header.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#F8FAFC')),
            ('LINEBELOW', (0, 0), (-1, 0), 3, colors.HexColor('#00C8FF')),
            ('TOPPADDING', (0, 0), (-1, 0), 30),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 30),
        ]))
        elements.append(cover_header)
        elements.append(Spacer(1, 0.4*inch))
        
        # Report Title with Vendor Name
        report_title = Paragraph(
            f"<b>Security Assessment Report</b><br/><font size='14' color='#64748B'>{vendor_name}</font>",
            ParagraphStyle('ReportTitle', parent=styles['Normal'], fontSize=24, textColor=colors.HexColor('#0F172A'),
                          spaceAfter=30, alignment=TA_LEFT, fontName='Helvetica-Bold', leading=30)
        )
        elements.append(report_title)
        elements.append(Spacer(1, 0.3*inch))
        
        # Calculate compliance status based on findings severity
        # Exclude ZAP-related findings if ZAP failed (filter out error/skipped findings)
        findings = scan.findings.all().exclude(
            scanner='zap'
        ).exclude(
            title__icontains='ZAP'
        ).exclude(
            title__icontains='Scan Error'
        ).exclude(
            description__icontains='ZAP scan failed'
        )
        critical_count = findings.filter(severity='critical').count()
        high_count = findings.filter(severity='high').count()
        medium_count = findings.filter(severity='medium').count()
        low_count = findings.filter(severity='low').count()
        info_count = findings.filter(severity='info').count()
        total_findings = findings.count()
        
        # Map findings to compliance categories (like in the image)
        # Critical = Critical (red)
        # High = Non-Compliant (orange)
        # Medium = Warning (golden yellow)
        # Low/Info = Compliant (green)
        compliant_count = low_count + info_count
        warning_count = medium_count
        non_compliant_count = high_count
        critical_findings_count = critical_count
        
        # Calculate percentages based on total findings
        # If no findings, show 100% compliant
        if total_findings == 0:
            compliant_percentage = 100
            warning_percentage = 0
            non_compliant_percentage = 0
            critical_percentage = 0
        else:
            compliant_percentage = round((compliant_count / total_findings) * 100, 1)
            warning_percentage = round((warning_count / total_findings) * 100, 1)
            non_compliant_percentage = round((non_compliant_count / total_findings) * 100, 1)
            critical_percentage = round((critical_findings_count / total_findings) * 100, 1)
        
        # Check if this is an asset discovery scan (moved up for use in earlier sections)
        is_asset_discovery = scan.scan_type == 'asset_discovery'
        
        # 3. FINDINGS SUMMARY SECTION (Skip for asset discovery scans)
        if not is_asset_discovery:
            elements.append(Paragraph("Findings Summary", heading_style))
            elements.append(Spacer(1, 0.15*inch))
            
            # Create severity summary with color coding
            # Convert header row to Paragraph objects for proper HTML rendering
            severity_data = [
                [
                    Paragraph('<b>Severity Level</b>', ParagraphStyle('HeaderLabel', parent=body_style, fontSize=11, 
                                                                      textColor=colors.white, fontName='Helvetica-Bold', alignment=TA_CENTER)),
                    Paragraph('<b>Count</b>', ParagraphStyle('HeaderCount', parent=body_style, fontSize=11, 
                                                            textColor=colors.white, fontName='Helvetica-Bold', alignment=TA_CENTER)),
                    Paragraph('<b>Percentage</b>', ParagraphStyle('HeaderPct', parent=body_style, fontSize=11, 
                                                                 textColor=colors.white, fontName='Helvetica-Bold', alignment=TA_CENTER))
                ],
            ]
            
            severity_colors = {
                'Critical': ('#DC2626', '#FEE2E2'),
                'High': ('#EA580C', '#FFEDD5'),
                'Medium': ('#F59E0B', '#FEF3C7'),
                'Low': ('#3B82F6', '#DBEAFE'),
                'Info': ('#6B7280', '#F3F4F6')
            }
            
            total = findings.count()
            for severity, count in [('Critical', critical_count), ('High', high_count), 
                                   ('Medium', medium_count), ('Low', low_count), ('Info', info_count)]:
                if total > 0:
                    percentage = f"{(count / total * 100):.1f}%"
                else:
                    percentage = "0.0%"
                severity_data.append([severity, str(count), percentage])
            
            # Convert Total row to Paragraph objects for proper HTML rendering
            total_row_para = [
                Paragraph('<b>Total</b>', ParagraphStyle('TotalLabel', parent=body_style, fontSize=11, 
                                                         textColor=colors.HexColor('#0F172A'), fontName='Helvetica-Bold', alignment=TA_CENTER)),
                Paragraph(f'<b>{total}</b>', ParagraphStyle('TotalValue', parent=body_style, fontSize=11, 
                                                           textColor=colors.HexColor('#0F172A'), fontName='Helvetica-Bold', alignment=TA_CENTER)),
                Paragraph('<b>100.0%</b>', ParagraphStyle('TotalPct', parent=body_style, fontSize=11, 
                                                          textColor=colors.HexColor('#0F172A'), fontName='Helvetica-Bold', alignment=TA_CENTER))
            ]
            severity_data.append(total_row_para)
            
            summary_table = Table(severity_data, colWidths=[2.5*inch, 2*inch, 2*inch])
            
            # Create table style with alternating row colors
            table_style = [
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0F172A')),  # Dark header
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 11),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
                ('TOPPADDING', (0, 0), (-1, -1), 12),
                ('LEFTPADDING', (0, 0), (-1, -1), 14),
                ('RIGHTPADDING', (0, 0), (-1, -1), 14),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ]
            
            # Add row backgrounds with severity colors
            for i, (severity, count, pct) in enumerate(severity_data[1:-1], 1):
                if severity in severity_colors:
                    text_color, bg_color = severity_colors[severity]
                    table_style.append(('BACKGROUND', (0, i), (-1, i), colors.HexColor(bg_color)))
                    table_style.append(('TEXTCOLOR', (0, i), (-1, i), colors.HexColor(text_color)))
            
            # Total row styling
            table_style.append(('BACKGROUND', (0, len(severity_data)-1), (-1, len(severity_data)-1), colors.HexColor('#F8FAFC')))
            table_style.append(('TEXTCOLOR', (0, len(severity_data)-1), (-1, len(severity_data)-1), colors.HexColor('#0F172A')))
            table_style.append(('FONTNAME', (0, len(severity_data)-1), (-1, len(severity_data)-1), 'Helvetica-Bold'))
            
            summary_table.setStyle(TableStyle(table_style))
            
            elements.append(summary_table)
            elements.append(Spacer(1, 0.4*inch))
            
            # 4. COMPLIANCE STATUS OVERVIEW - Skip for asset discovery
            elements.append(Paragraph("Compliance Status Overview", heading_style))
            elements.append(Spacer(1, 0.15*inch))
            
            # Prepare data for pie chart based on actual findings
            data = []
            labels = []
            colors_list = []
            
            # If no findings, show 100% compliant
            if total_findings == 0:
                data = [1]  # Single slice for 100%
                labels = ['0 Compliant']
                colors_list = [colors.HexColor('#10B981')]
            else:
                # Order: Critical (red), Non-Compliant (orange), Warning (golden yellow), Compliant (green)
                if critical_findings_count > 0:
                    data.append(critical_findings_count)
                    labels.append(f'{critical_findings_count} Critical')
                    colors_list.append(colors.HexColor('#DC2626'))  # Red
                
                if non_compliant_count > 0:
                    data.append(non_compliant_count)
                    labels.append(f'{non_compliant_count} Non-Compliant')
                    colors_list.append(colors.HexColor('#F97316'))  # Orange (like in image)
                
                if warning_count > 0:
                    data.append(warning_count)
                    labels.append(f'{warning_count} Warning')
                    colors_list.append(colors.HexColor('#FBBF24'))  # Golden yellow (like in image)
                
                if compliant_count > 0:
                    data.append(compliant_count)
                    labels.append(f'{compliant_count} Compliant')
                    colors_list.append(colors.HexColor('#10B981'))  # Green
            
            if data and len(data) > 0:
                try:
                    # Create pie chart (will be styled as donut)
                    drawing = Drawing(400, 250)
                    pie = Pie()
                    pie.x = 65
                    pie.y = 15
                    pie.width = 150
                    pie.height = 150
                    
                    pie.data = data
                    pie.labels = labels
                    pie.slices.strokeWidth = 2
                    pie.slices.strokeColor = colors.white
                    
                    # Apply colors - ensure we don't exceed slice count
                    for i, color in enumerate(colors_list):
                        if i < len(data):
                            try:
                                pie.slices[i].fillColor = color
                            except (IndexError, AttributeError):
                                # If slice doesn't exist, skip
                                pass
                    
                    # Configure labels - show outside
                    pie.sideLabels = 1
                    pie.simpleLabels = 0
                    pie.labelRadius = 1.2  # Move labels further out
                    
                    drawing.add(pie)
                    
                    # Note: Donut chart effect can be added later if needed
                    # For now, using regular pie chart to ensure compatibility
                    
                    # Add drawing directly to PDF
                    try:
                        from reportlab.platypus import KeepTogether
                        elements.append(KeepTogether([drawing]))
                    except Exception as e:
                        raise  # Re-raise to trigger fallback
                except Exception as e:
                    # Fallback: if drawing fails, show table instead
                    import logging
                    logger = logging.getLogger('security_scans')
                    logger.warning(f"Failed to render pie chart: {str(e)}")
                    compliance_data = [
                        ['Compliance Status', 'Count', 'Percentage'],
                    ]
                    
                    if critical_findings_count > 0:
                        compliance_data.append([
                            'Critical',
                            str(critical_findings_count),
                            f"{critical_percentage}%"
                        ])
                    
                    if non_compliant_count > 0:
                        compliance_data.append([
                            'Non-Compliant',
                            str(non_compliant_count),
                            f"{non_compliant_percentage}%"
                        ])
                    
                    if warning_count > 0:
                        compliance_data.append([
                            'Warning',
                            str(warning_count),
                            f"{warning_percentage}%"
                        ])
                    
                    if compliant_count > 0 or total_findings == 0:
                        compliance_data.append([
                            'Compliant',
                            str(compliant_count),
                            f"{compliant_percentage}%"
                        ])
                    
                    compliance_table = Table(compliance_data, colWidths=[2.5*inch, 2*inch, 2*inch])
                    compliance_table.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0F172A')),  # Dark header
                        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                        ('FONTSIZE', (0, 0), (-1, -1), 11),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
                        ('TOPPADDING', (0, 0), (-1, -1), 12),
                        ('LEFTPADDING', (0, 0), (-1, -1), 14),
                        ('RIGHTPADDING', (0, 0), (-1, -1), 14),
                        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
                        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [
                            colors.HexColor('#FEE2E2'),  # Light red for critical
                            colors.HexColor('#FFEDD5'),  # Light orange for non-compliant
                            colors.HexColor('#FEF3C7'),  # Light yellow for warning
                            colors.HexColor('#D1FAE5')   # Light green for compliant
                        ]),
                    ]))
                    elements.append(compliance_table)
            
            elements.append(Spacer(1, 0.4*inch))
        
        # 5. DETAILED FINDINGS SECTION (Skip for asset discovery scans)
        if not is_asset_discovery and findings.exists():
            elements.append(Paragraph("Detailed Findings", heading_style))
            elements.append(Spacer(1, 0.15*inch))
            
            for idx, finding in enumerate(findings, 1):
                # Severity color mapping
                severity_colors = {
                    'critical': ('#DC2626', '#FEE2E2'),
                    'high': ('#EA580C', '#FFEDD5'),
                    'medium': ('#F59E0B', '#FEF3C7'),
                    'low': ('#3B82F6', '#DBEAFE'),
                    'info': ('#6B7280', '#F3F4F6'),
                }
                
                text_color, bg_color = severity_colors.get(finding.severity, ('#6B7280', '#F3F4F6'))
                
                # Finding header box
                finding_title_para = Paragraph(
                    f"<b>Finding #{idx}: {finding.title}</b>", 
                    ParagraphStyle('FindingTitle', parent=body_style, fontSize=13, 
                                 textColor=colors.HexColor(text_color), fontName='Helvetica-Bold')
                )
                finding_severity_para = Paragraph(
                    f"<b>{finding.severity.upper()}</b>", 
                    ParagraphStyle('SeverityBadge', parent=body_style, fontSize=11, 
                                 textColor=colors.white, fontName='Helvetica-Bold',
                                 alignment=TA_RIGHT)
                )
                finding_header = Table([
                    [finding_title_para, finding_severity_para]
                ], colWidths=[5*inch, 1.5*inch])
                finding_header.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (0, 0), colors.HexColor(bg_color)),
                    ('BACKGROUND', (1, 0), (1, 0), colors.HexColor(text_color)),
                    ('TEXTCOLOR', (0, 0), (0, 0), colors.HexColor(text_color)),
                    ('TEXTCOLOR', (1, 0), (1, 0), colors.white),
                    ('ALIGN', (0, 0), (0, 0), 'LEFT'),
                    ('ALIGN', (1, 0), (1, 0), 'RIGHT'),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('LEFTPADDING', (0, 0), (-1, -1), 14),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 14),
                    ('TOPPADDING', (0, 0), (-1, -1), 10),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
                    ('BOX', (0, 0), (-1, -1), 1, colors.HexColor(text_color)),
                ]))
                elements.append(finding_header)
                elements.append(Spacer(1, 0.15*inch))
                
                # Use Paragraph for text wrapping
                # Sanitize description in case it contains HTML
                sanitized_description = ReportService.sanitize_html_for_reportlab(finding.description)
                try:
                    description_para = Paragraph(sanitized_description, styles['Normal'])
                except Exception:
                    # If Paragraph fails, convert to plain text
                    description_para = Paragraph(html.unescape(re.sub(r'<[^>]+>', '', sanitized_description)), styles['Normal'])
                
                # Finding details in a clean table format
                finding_data = []
                
                # Description row
                finding_data.append([
                    Paragraph('<b>Description</b>', ParagraphStyle('Label', parent=body_style, fontSize=10, 
                                                                    textColor=colors.HexColor('#475569'), fontName='Helvetica-Bold')),
                    description_para
                ])
                
                # CWE Reference row
                finding_data.append([
                    Paragraph('<b>CWE Reference</b>', ParagraphStyle('Label', parent=body_style, fontSize=10, 
                                                                    textColor=colors.HexColor('#475569'), fontName='Helvetica-Bold')),
                    Paragraph(finding.cwe_reference if finding.cwe_reference else 'N/A', body_style)
                ])
                
                # Evidence row (if available)
                if finding.evidence:
                    sanitized_evidence = ReportService.sanitize_html_for_reportlab(finding.evidence)
                    try:
                        evidence_para = Paragraph(sanitized_evidence, body_style)
                    except Exception:
                        evidence_para = Paragraph(html.unescape(re.sub(r'<[^>]+>', '', sanitized_evidence)), body_style)
                    finding_data.append([
                        Paragraph('<b>Evidence</b>', ParagraphStyle('Label', parent=body_style, fontSize=10, 
                                                                    textColor=colors.HexColor('#475569'), fontName='Helvetica-Bold')),
                        evidence_para
                    ])
                
                # Remediation row (if available)
                remediation_value = getattr(finding, 'remediation', None)
                if remediation_value:
                    remediation_text = str(remediation_value).strip()
                    if remediation_text:
                        sanitized_remediation = ReportService.sanitize_html_for_reportlab(remediation_text)
                        try:
                            remediation_para = Paragraph(sanitized_remediation, body_style)
                        except Exception:
                            remediation_para = Paragraph(html.unescape(re.sub(r'<[^>]+>', '', sanitized_remediation)), body_style)
                        finding_data.append([
                            Paragraph('<b>Remediation</b>', ParagraphStyle('Label', parent=body_style, fontSize=10, 
                                                                            textColor=colors.HexColor('#475569'), fontName='Helvetica-Bold')),
                            remediation_para
                        ])
                
                finding_table = Table(finding_data, colWidths=[1.8*inch, 4.7*inch])
                finding_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#F8FAFC')),
                    ('BACKGROUND', (1, 0), (1, -1), colors.white),
                    ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#475569')),
                    ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#0F172A')),
                    ('ALIGN', (0, 0), (0, -1), 'LEFT'),
                    ('ALIGN', (1, 0), (1, -1), 'LEFT'),
                    ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, -1), 10),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
                    ('TOPPADDING', (0, 0), (-1, -1), 12),
                    ('LEFTPADDING', (0, 0), (-1, -1), 14),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 14),
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ('WORDWRAP', (1, 0), (1, -1), True),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
                    ('LINEBELOW', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
                ]))
                
                elements.append(finding_table)
                elements.append(Spacer(1, 0.35*inch))
        else:
            elements.append(Paragraph("No findings were discovered during this scan.", styles['Normal']))
            elements.append(Spacer(1, 0.2*inch))
        
        # 6. TECHNICAL METADATA SECTION (Only for non-asset-discovery scans with additional metadata)
        if scan.scan_metadata and not is_asset_discovery:
            # Only show if there's meaningful metadata (SSL info, subdomains, etc.)
            metadata_info = []
            
            if scan.scan_metadata.get('subdomains'):
                metadata_info.append(['Discovered Subdomains:', ', '.join(scan.scan_metadata['subdomains'][:10])])
                if len(scan.scan_metadata['subdomains']) > 10:
                    metadata_info.append(['', f"... and {len(scan.scan_metadata['subdomains']) - 10} more"])
            
            if scan.scan_metadata.get('ssl_certificate'):
                ssl = scan.scan_metadata['ssl_certificate']
                if ssl.get('subject'):
                    metadata_info.append(['SSL Subject:', ssl['subject']])
                if ssl.get('days_until_expiry') is not None:
                    metadata_info.append(['SSL Days Until Expiry:', str(ssl['days_until_expiry'])])
                if ssl.get('tls_version'):
                    metadata_info.append(['TLS Version:', ssl['tls_version']])
            
            if metadata_info:
                elements.append(PageBreak())
                elements.append(Paragraph("Technical Metadata", heading_style))
                elements.append(Spacer(1, 0.15*inch))
                
                metadata_table2 = Table(metadata_info, colWidths=[2.2*inch, 4.3*inch])
                metadata_table2.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#F8FAFC')),
                    ('BACKGROUND', (1, 0), (1, -1), colors.white),
                    ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#475569')),
                    ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#0F172A')),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, -1), 10),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
                    ('TOPPADDING', (0, 0), (-1, -1), 12),
                    ('LEFTPADDING', (0, 0), (-1, -1), 14),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 14),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
                    ('LINEBELOW', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
                ]))
                elements.append(metadata_table2)
                elements.append(Spacer(1, 0.3*inch))
        
        # 3. DISCOVERED ASSETS SECTION (for Asset Discovery scans) - Show ALL assets
        if is_asset_discovery and scan.scan_metadata.get('discovered_assets'):
            discovered_assets = scan.scan_metadata['discovered_assets']
            
            # Filter out empty assets first
            valid_assets = [str(asset).strip() for asset in discovered_assets if str(asset).strip()]
            asset_count = len(valid_assets)  # Use count of valid assets only
            
            elements.append(Paragraph("Discovered Assets", heading_style))
            elements.append(Spacer(1, 0.15*inch))
            
            # Summary paragraph (not a table)
            summary_para = Paragraph(
                f"<b>Total Assets Discovered: {asset_count}</b><br/>"
                f"<font size='10' color='#64748B'>The following comprehensive list includes all digital assets "
                f"identified during the asset discovery assessment.</font>",
                ParagraphStyle('AssetSummary', parent=body_style, fontSize=12, 
                             textColor=colors.HexColor('#0F172A'), spaceAfter=16,
                             leftIndent=0, rightIndent=0)
            )
            elements.append(summary_para)
            elements.append(Spacer(1, 0.2*inch))
            
            # Create a table with all assets (numbered list)
            # Use a lighter header background for better text visibility
            header_bg_color = colors.HexColor('#334155')  # Dark gray-blue instead of black
            assets_data = [
                [Paragraph('<b>#</b>', ParagraphStyle('Header', parent=body_style, fontSize=11, 
                                                      textColor=colors.white, fontName='Helvetica-Bold', alignment=TA_CENTER)),
                 Paragraph('<b>Discovered Asset</b>', ParagraphStyle('Header', parent=body_style, fontSize=11, 
                                                                    textColor=colors.white, fontName='Helvetica-Bold', alignment=TA_LEFT))]
            ]
            
            # Add assets with proper numbering (only non-empty assets)
            for idx, asset_str in enumerate(valid_assets, 1):
                # Use dark text color for numbers to ensure visibility on light backgrounds
                assets_data.append([
                    Paragraph(f"{idx}.", ParagraphStyle('AssetNum', parent=body_style, fontSize=10, 
                                                       textColor=colors.HexColor('#475569'), alignment=TA_RIGHT)),
                    Paragraph(asset_str, ParagraphStyle('AssetName', parent=body_style, fontSize=10, 
                                                       textColor=colors.HexColor('#0F172A'), fontName='Courier'))
                ])
            
            # Create table with all assets
            assets_table = Table(assets_data, colWidths=[0.6*inch, 5.9*inch])
            
            # Create alternating row backgrounds - only for data rows (skip header)
            row_backgrounds = [header_bg_color]  # Header row (lighter dark gray-blue)
            for i in range(1, len(assets_data)):
                if i % 2 == 0:
                    row_backgrounds.append(colors.white)  # Even rows: white
                else:
                    row_backgrounds.append(colors.HexColor('#F8FAFC'))  # Odd rows: light gray
            
            assets_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), header_bg_color),  # Lighter dark header for better visibility
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),  # White text for header
                ('TEXTCOLOR', (0, 1), (0, -1), colors.HexColor('#475569')),  # Dark gray for number column (data rows)
                ('TEXTCOLOR', (1, 1), (1, -1), colors.HexColor('#0F172A')),  # Dark text for asset column (data rows)
                ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
                ('ALIGN', (1, 0), (1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 10),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                ('TOPPADDING', (0, 0), (-1, -1), 8),
                ('LEFTPADDING', (0, 0), (-1, -1), 12),
                ('RIGHTPADDING', (0, 0), (-1, -1), 12),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('WORDWRAP', (1, 0), (1, -1), True),
                ('ROWBACKGROUNDS', (0, 0), (-1, -1), row_backgrounds),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
                ('LINEBELOW', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
            ]))
            
            elements.append(assets_table)
            elements.append(Spacer(1, 0.3*inch))
        
        # Footer Section
        elements.append(Spacer(1, 0.5*inch))
        
        # Footer divider
        footer_divider = Table([['']], colWidths=[6.5*inch])
        footer_divider.setStyle(TableStyle([
            ('LINEABOVE', (0, 0), (-1, 0), 1, colors.HexColor('#E2E8F0')),
            ('TOPPADDING', (0, 0), (-1, -1), 20),
        ]))
        elements.append(footer_divider)
        
        # Footer text
        footer_text = Paragraph(
            f"<font size='9' color='#94A3B8'>Generated by CXOC - Vendor Assessment Platform<br/>"
            f"Report Generated: {datetime.now().strftime('%B %d, %Y at %I:%M %p')}<br/>"
            f"This report contains confidential and proprietary information.</font>",
            ParagraphStyle('Footer', parent=styles['Normal'], 
                          fontSize=9, textColor=colors.HexColor('#94A3B8'), 
                          alignment=TA_CENTER, leading=14)
        )
        elements.append(footer_text)
        
        # Build PDF
        doc.build(elements)
        
        # Get the value of the BytesIO buffer
        buffer.seek(0)
        return buffer

    @staticmethod
    def generate_excel_report(scan_id: int) -> BytesIO:
        """Generate an Excel report for a completed security scan. Returns BytesIO with .xlsx."""
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.styles.numbers import FORMAT_GENERAL

        try:
            scan = SecurityScan.objects.select_related('vendor', 'initiated_by').prefetch_related('findings').get(id=scan_id)
        except SecurityScan.DoesNotExist:
            raise ValueError(f'Scan with id {scan_id} not found.')
        if scan.status != 'completed':
            raise ValueError('Report can only be generated for completed scans.')

        # Check if this is an asset discovery scan
        is_asset_discovery = scan.scan_type == 'asset_discovery'
        
        # Setup logging
        import logging
        logger = logging.getLogger('security_scans')
        
        # Debug logging for asset discovery
        if is_asset_discovery:
            logger.info(f"Excel Report - Asset discovery scan {scan_id}")
            logger.info(f"Scan metadata exists: {scan.scan_metadata is not None}")
            if scan.scan_metadata:
                logger.info(f"Discovered assets in metadata: {scan.scan_metadata.get('discovered_assets')}")
                logger.info(f"Asset count: {scan.scan_metadata.get('asset_count')}")

        findings = scan.findings.all().exclude(scanner='zap').exclude(
            title__icontains='ZAP'
        ).exclude(
            title__icontains='Scan Error'
        ).exclude(
            description__icontains='ZAP scan failed'
        ).order_by('-severity', 'id')

        wb = Workbook()
        ws_overview = wb.active
        ws_overview.title = "Overview"
        
        # Define enterprise-grade styles
        header_fill = PatternFill(start_color='0F172A', end_color='0F172A', fill_type='solid')
        header_font = Font(bold=True, size=12, color='FFFFFF')
        label_fill = PatternFill(start_color='F8FAFC', end_color='F8FAFC', fill_type='solid')
        label_font = Font(bold=True, size=11, color='475569')
        value_font = Font(size=11, color='0F172A')
        border_thin = Border(
            left=Side(style='thin', color='E2E8F0'),
            right=Side(style='thin', color='E2E8F0'),
            top=Side(style='thin', color='E2E8F0'),
            bottom=Side(style='thin', color='E2E8F0')
        )
        center_align = Alignment(horizontal='center', vertical='center')
        left_align = Alignment(horizontal='left', vertical='top', wrap_text=True)
        
        vendor_name = scan.vendor.company_name if scan.vendor else 'Unknown'
        target_url = (scan.vendor.company_website or scan.vendor.domain_name or 'N/A') if scan.vendor else 'N/A'
        
        # Title row
        ws_overview.merge_cells('A1:B1')
        title_cell = ws_overview.cell(row=1, column=1)
        title_cell.value = 'SECURITY ASSESSMENT REPORT'
        title_cell.font = Font(bold=True, size=16, color='0F172A')
        title_cell.alignment = center_align
        title_cell.fill = PatternFill(start_color='F0F9FF', end_color='F0F9FF', fill_type='solid')
        ws_overview.row_dimensions[1].height = 30
        
        # Subtitle
        ws_overview.merge_cells('A2:B2')
        subtitle_cell = ws_overview.cell(row=2, column=1)
        subtitle_cell.value = 'Vendor Risk Management'
        subtitle_cell.font = Font(size=12, color='64748B')
        subtitle_cell.alignment = center_align
        ws_overview.row_dimensions[2].height = 20
        
        # Spacer
        ws_overview.row_dimensions[3].height = 10
        
        # Overview data
        overview_data = [
            ['Vendor', vendor_name],
            ['Target URL', target_url],
            ['Assessment Type', scan.get_scan_type_display()],
            ['Status', scan.get_status_display()],
        ]
        
        # Only include Risk Score for non-asset-discovery scans
        if not is_asset_discovery:
            overview_data.append(['Risk Score', f"{scan.risk_score or 0}%"])
        
        overview_data.extend([
            ['Initiated By', scan.initiated_by.get_full_name() if scan.initiated_by else 'System'],
            ['Started At', scan.started_at.strftime('%B %d, %Y at %I:%M %p') if scan.started_at else 'N/A'],
            ['Completed At', scan.completed_at.strftime('%B %d, %Y at %I:%M %p') if scan.completed_at else 'N/A'],
            ['Report Generated', datetime.now().strftime('%B %d, %Y at %I:%M %p')],
        ])
        
        start_row = 4
        for r, (k, v) in enumerate(overview_data, start_row):
            # Label cell
            label_cell = ws_overview.cell(row=r, column=1, value=k)
            label_cell.font = label_font
            label_cell.fill = label_fill
            label_cell.border = border_thin
            label_cell.alignment = Alignment(horizontal='left', vertical='top')
            
            # Value cell
            value_cell = ws_overview.cell(row=r, column=2, value=v)
            value_cell.font = value_font
            value_cell.border = border_thin
            value_cell.alignment = left_align
            ws_overview.row_dimensions[r].height = 25
        
        ws_overview.column_dimensions['A'].width = 20
        ws_overview.column_dimensions['B'].width = 55

        # Discovered Assets worksheet for Asset Discovery scans (create right after Overview)
        if is_asset_discovery:
            # Always create the sheet for asset discovery scans
            ws_assets = wb.create_sheet("Discovered Assets", 1)  # Insert at position 1 (after Overview)
            logger.info(f"Created 'Discovered Assets' sheet at position 1")
            
            # Get discovered assets from metadata
            discovered_assets = scan.scan_metadata.get('discovered_assets', []) if scan.scan_metadata else []
            asset_count = scan.scan_metadata.get('asset_count', len(discovered_assets)) if scan.scan_metadata else 0
            
            # Ensure we have a list
            if not isinstance(discovered_assets, list):
                discovered_assets = []
            
            logger.info(f"Processing {len(discovered_assets)} discovered assets for Excel sheet")
            
            # Title
            ws_assets.merge_cells('A1:B1')
            assets_title = ws_assets.cell(row=1, column=1)
            assets_title.value = 'Discovered Assets'
            assets_title.font = Font(bold=True, size=14, color='0F172A')
            assets_title.alignment = center_align
            assets_title.fill = PatternFill(start_color='F0F9FF', end_color='F0F9FF', fill_type='solid')
            ws_assets.row_dimensions[1].height = 30
            
            # Summary row
            ws_assets.merge_cells('A2:B2')
            summary_cell = ws_assets.cell(row=2, column=1)
            summary_cell.value = f'Total Assets Discovered: {asset_count}'
            summary_cell.font = Font(bold=True, size=12, color='0F172A')
            summary_cell.fill = PatternFill(start_color='F0F9FF', end_color='F0F9FF', fill_type='solid')
            summary_cell.alignment = center_align
            summary_cell.border = border_thin
            ws_assets.row_dimensions[2].height = 25
            
            # Spacer row
            ws_assets.row_dimensions[3].height = 10
            
            # Header row
            header_row = 4
            ws_assets.cell(row=header_row, column=1, value='#').font = header_font
            ws_assets.cell(row=header_row, column=1).fill = header_fill
            ws_assets.cell(row=header_row, column=1).border = border_thin
            ws_assets.cell(row=header_row, column=1).alignment = center_align
            ws_assets.cell(row=header_row, column=2, value='Discovered Asset').font = header_font
            ws_assets.cell(row=header_row, column=2).fill = header_fill
            ws_assets.cell(row=header_row, column=2).border = border_thin
            ws_assets.cell(row=header_row, column=2).alignment = center_align
            ws_assets.row_dimensions[header_row].height = 25
            
            # Assets list - add ALL discovered assets
            if discovered_assets and len(discovered_assets) > 0:
                asset_num = 1
                assets_written = 0
                for asset in discovered_assets:
                    asset_str = str(asset).strip()
                    if asset_str:  # Only add non-empty assets
                        row_idx = header_row + asset_num
                        ws_assets.cell(row=row_idx, column=1, value=asset_num).font = value_font
                        ws_assets.cell(row=row_idx, column=1).alignment = center_align
                        ws_assets.cell(row=row_idx, column=2, value=asset_str).font = Font(size=10, color='0F172A', name='Courier New')
                        ws_assets.cell(row=row_idx, column=2).alignment = left_align
                        
                        # Apply borders and alternating row colors
                        for c in range(1, 3):
                            ws_assets.cell(row=row_idx, column=c).border = border_thin
                            if asset_num % 2 == 0:
                                ws_assets.cell(row=row_idx, column=c).fill = PatternFill(start_color='F8FAFC', end_color='F8FAFC', fill_type='solid')
                        ws_assets.row_dimensions[row_idx].height = 20
                        asset_num += 1
                        assets_written += 1
                logger.info(f"Successfully wrote {assets_written} assets to 'Discovered Assets' sheet")
            else:
                # No assets found - add a message
                row_idx = header_row + 1
                ws_assets.merge_cells(f'A{row_idx}:B{row_idx}')
                no_assets_cell = ws_assets.cell(row=row_idx, column=1)
                no_assets_cell.value = 'No assets were discovered during this assessment.'
                no_assets_cell.font = Font(size=11, color='64748B', italic=True)
                no_assets_cell.alignment = center_align
                ws_assets.row_dimensions[row_idx].height = 25
            
            ws_assets.column_dimensions['A'].width = 10
            ws_assets.column_dimensions['B'].width = 60
            
            # Verify sheet was created
            sheet_names = [ws.title for ws in wb.worksheets]
            logger.info(f"Workbook sheets after creating 'Discovered Assets': {sheet_names}")
            if "Discovered Assets" not in sheet_names:
                logger.error("ERROR: 'Discovered Assets' sheet was not found in workbook!")

        # Summary and Findings sheets only for non-asset-discovery scans
        if not is_asset_discovery:
            # Summary sheet
            ws_summary = wb.create_sheet("Findings Summary")
            
            # Title
            ws_summary.merge_cells('A1:B1')
            summary_title = ws_summary.cell(row=1, column=1)
            summary_title.value = 'Findings Summary'
            summary_title.font = Font(bold=True, size=14, color='0F172A')
            summary_title.alignment = center_align
            summary_title.fill = PatternFill(start_color='F0F9FF', end_color='F0F9FF', fill_type='solid')
            ws_summary.row_dimensions[1].height = 30
            
            critical_count = findings.filter(severity='critical').count()
            high_count = findings.filter(severity='high').count()
            medium_count = findings.filter(severity='medium').count()
            low_count = findings.filter(severity='low').count()
            info_count = findings.filter(severity='info').count()
            total_count = findings.count()
            
            # Header row
            ws_summary.append(['Severity Level', 'Count', 'Percentage'])
            header_row = 3
            for c in range(1, 4):
                cell = ws_summary.cell(row=header_row, column=c)
                cell.font = header_font
                cell.fill = header_fill
                cell.border = border_thin
                cell.alignment = center_align
            
            # Severity rows with color coding
            severity_data = [
                ('Critical', critical_count, '#DC2626', '#FEE2E2'),
                ('High', high_count, '#EA580C', '#FFEDD5'),
                ('Medium', medium_count, '#F59E0B', '#FEF3C7'),
                ('Low', low_count, '#3B82F6', '#DBEAFE'),
                ('Info', info_count, '#6B7280', '#F3F4F6'),
            ]
            
            for idx, (severity, count, text_color, bg_color) in enumerate(severity_data, header_row + 1):
                # Strip # from hex colors for openpyxl
                text_color = text_color.lstrip('#')
                bg_color = bg_color.lstrip('#')
                percentage = f"{(count / total_count * 100):.1f}%" if total_count > 0 else "0.0%"
                ws_summary.cell(row=idx, column=1, value=severity).font = Font(bold=True, size=11, color=text_color)
                ws_summary.cell(row=idx, column=1).fill = PatternFill(start_color=bg_color, end_color=bg_color, fill_type='solid')
                ws_summary.cell(row=idx, column=2, value=count).font = value_font
                ws_summary.cell(row=idx, column=2).fill = PatternFill(start_color=bg_color, end_color=bg_color, fill_type='solid')
                ws_summary.cell(row=idx, column=3, value=percentage).font = value_font
                ws_summary.cell(row=idx, column=3).fill = PatternFill(start_color=bg_color, end_color=bg_color, fill_type='solid')
                for c in range(1, 4):
                    ws_summary.cell(row=idx, column=c).border = border_thin
                    ws_summary.cell(row=idx, column=c).alignment = center_align
            
            # Total row
            total_row = header_row + len(severity_data) + 1
            ws_summary.cell(row=total_row, column=1, value='Total').font = Font(bold=True, size=11, color='0F172A')
            ws_summary.cell(row=total_row, column=1).fill = PatternFill(start_color='F8FAFC', end_color='F8FAFC', fill_type='solid')
            ws_summary.cell(row=total_row, column=2, value=total_count).font = Font(bold=True, size=11, color='0F172A')
            ws_summary.cell(row=total_row, column=2).fill = PatternFill(start_color='F8FAFC', end_color='F8FAFC', fill_type='solid')
            ws_summary.cell(row=total_row, column=3, value='100.0%').font = Font(bold=True, size=11, color='0F172A')
            ws_summary.cell(row=total_row, column=3).fill = PatternFill(start_color='F8FAFC', end_color='F8FAFC', fill_type='solid')
            for c in range(1, 4):
                ws_summary.cell(row=total_row, column=c).border = border_thin
                ws_summary.cell(row=total_row, column=c).alignment = center_align
            
            ws_summary.column_dimensions['A'].width = 18
            ws_summary.column_dimensions['B'].width = 12
            ws_summary.column_dimensions['C'].width = 15

            # Findings sheet
            if findings.exists():
                ws_findings = wb.create_sheet("Detailed Findings")
                
                # Title
                ws_findings.merge_cells('A1:G1')
                findings_title = ws_findings.cell(row=1, column=1)
                findings_title.value = 'Detailed Findings'
                findings_title.font = Font(bold=True, size=14, color='0F172A')
                findings_title.alignment = center_align
                findings_title.fill = PatternFill(start_color='F0F9FF', end_color='F0F9FF', fill_type='solid')
                ws_findings.row_dimensions[1].height = 30
                
                # Header row
                headers = ['#', 'Title', 'Severity', 'Description', 'CWE Reference', 'Evidence', 'Remediation']
                ws_findings.append(headers)
                header_row = 3
                for c in range(1, 8):
                    cell = ws_findings.cell(row=header_row, column=c)
                    cell.font = header_font
                    cell.fill = header_fill
                    cell.border = border_thin
                    cell.alignment = center_align
                
                # Findings rows
                for idx, f in enumerate(findings, header_row + 1):
                    desc = (f.description or '')[:5000]  # Increased limit
                    evidence = (f.evidence or '')[:5000]
                    remediation = (getattr(f, 'remediation', None) or '')[:5000]
                    
                    # Severity color
                    severity_colors = {
                        'critical': ('#DC2626', '#FEE2E2'),
                        'high': ('#EA580C', '#FFEDD5'),
                        'medium': ('#F59E0B', '#FEF3C7'),
                        'low': ('#3B82F6', '#DBEAFE'),
                        'info': ('#6B7280', '#F3F4F6'),
                    }
                    text_color, bg_color = severity_colors.get(f.severity, ('#6B7280', '#F3F4F6'))
                    # Strip # from hex colors for openpyxl
                    text_color = text_color.lstrip('#')
                    bg_color = bg_color.lstrip('#')
                    
                    ws_findings.cell(row=idx, column=1, value=idx - header_row).font = value_font
                    ws_findings.cell(row=idx, column=1).alignment = center_align
                    ws_findings.cell(row=idx, column=2, value=f.title or '').font = Font(bold=True, size=11, color='0F172A')
                    ws_findings.cell(row=idx, column=3, value=f.severity.upper() or '').font = Font(bold=True, size=11, color=text_color)
                    ws_findings.cell(row=idx, column=3).fill = PatternFill(start_color=bg_color, end_color=bg_color, fill_type='solid')
                    ws_findings.cell(row=idx, column=3).alignment = center_align
                    ws_findings.cell(row=idx, column=4, value=desc).font = value_font
                    ws_findings.cell(row=idx, column=5, value=f.cwe_reference or 'N/A').font = value_font
                    ws_findings.cell(row=idx, column=5).alignment = center_align
                    ws_findings.cell(row=idx, column=6, value=evidence).font = value_font
                    ws_findings.cell(row=idx, column=7, value=remediation).font = value_font
                    
                    # Apply borders and alignment
                    for c in range(1, 8):
                        ws_findings.cell(row=idx, column=c).border = border_thin
                        if c not in [1, 3, 5]:
                            ws_findings.cell(row=idx, column=c).alignment = left_align
                        ws_findings.row_dimensions[idx].height = 30
                
                ws_findings.column_dimensions['A'].width = 6
                ws_findings.column_dimensions['B'].width = 35
                ws_findings.column_dimensions['C'].width = 12
                ws_findings.column_dimensions['D'].width = 50
                ws_findings.column_dimensions['E'].width = 15
                ws_findings.column_dimensions['F'].width = 40
                ws_findings.column_dimensions['G'].width = 40

        # Final verification - log all sheet names before saving
        if is_asset_discovery:
            final_sheet_names = [ws.title for ws in wb.worksheets]
            logger.info(f"Final workbook sheets before saving: {final_sheet_names}")
            if "Discovered Assets" not in final_sheet_names:
                logger.error("CRITICAL ERROR: 'Discovered Assets' sheet missing before save!")
        
        out = BytesIO()
        wb.save(out)
        out.seek(0)
        return out
