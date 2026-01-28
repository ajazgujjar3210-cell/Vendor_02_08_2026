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
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.graphics.shapes import Drawing, Circle
from reportlab.graphics.charts.piecharts import Pie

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
        vendor_name = scan.vendor.company_name
        doc = SimpleDocTemplate(
            buffer, 
            pagesize=letter, 
            rightMargin=72, 
            leftMargin=72, 
            topMargin=72, 
            bottomMargin=18,
            title=f"Security Scan Report - {vendor_name}"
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
        elements.append(Paragraph("Security Scan Report", title_style))
        elements.append(Spacer(1, 0.2*inch))
        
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
        
        # 1. OVERVIEW SECTION (Metadata)
        elements.append(Paragraph("Overview", heading_style))
        elements.append(Spacer(1, 0.1*inch))
        
        # Report metadata - Use Paragraph for text wrapping
        metadata_data = [
            ['Vendor:', Paragraph(scan.vendor.company_name, styles['Normal'])],
            ['Target URL:', Paragraph(scan.vendor.company_website or scan.vendor.domain_name or 'N/A', styles['Normal'])],
            ['Status:', scan.get_status_display()],
            ['Risk Score:', f"{scan.risk_score or 0}%"],
            ['Initiated By:', Paragraph(scan.initiated_by.get_full_name() if scan.initiated_by else 'System', styles['Normal'])],
            ['Started At:', scan.started_at.strftime('%Y-%m-%d %H:%M:%S') if scan.started_at else 'N/A'],
            ['Completed At:', scan.completed_at.strftime('%Y-%m-%d %H:%M:%S') if scan.completed_at else 'N/A'],
            ['Generated At:', datetime.now().strftime('%Y-%m-%d %H:%M:%S')],
        ]
        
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
        
        summary_data = [
            ['Severity', 'Count'],
            ['Critical', str(critical_count)],
            ['High', str(high_count)],
            ['Medium', str(medium_count)],
            ['Low', str(low_count)],
            ['Info', str(info_count)],
            ['Total', str(findings.count())],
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
        elements.append(Paragraph("Compliance Status Overview", heading_style))
        elements.append(Spacer(1, 0.1*inch))
        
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
                        colors.HexColor('#CFFAFE'),  # Very light cyan for critical
                        colors.HexColor('#F0F9FF'),  # Light ocean blue for non-compliant
                        colors.HexColor('#BAE6FD'),  # Light cyan for warning
                        colors.HexColor('#ECFDF5')   # Green for compliant
                    ]),
                ]))
                elements.append(compliance_table)
        
        elements.append(Spacer(1, 0.3*inch))
        
        # 4. DETAILED FINDINGS SECTION
        # Detailed findings
        if findings.exists():
            
            for idx, finding in enumerate(findings, 1):
                # Severity color mapping
                severity_colors = {
                    'critical': colors.HexColor('#DC2626'),
                    'high': colors.HexColor('#EA580C'),
                    'medium': colors.HexColor('#F59E0B'),
                    'low': colors.HexColor('#3B82F6'),
                    'info': colors.HexColor('#6B7280'),
                }
                
                finding_title = f"{idx}. {finding.title} ({finding.severity.upper()})"
                elements.append(Paragraph(finding_title, styles['Heading3']))
                elements.append(Spacer(1, 0.1*inch))
                
                # Use Paragraph for text wrapping
                # Sanitize description in case it contains HTML
                sanitized_description = ReportService.sanitize_html_for_reportlab(finding.description)
                try:
                    description_para = Paragraph(sanitized_description, styles['Normal'])
                except Exception:
                    # If Paragraph fails, convert to plain text
                    description_para = Paragraph(html.unescape(re.sub(r'<[^>]+>', '', sanitized_description)), styles['Normal'])
                
                finding_data = [
                    ['Description:', description_para],
                    ['CWE Reference:', finding.cwe_reference if finding.cwe_reference else 'N/A'],
                ]
                
                if finding.evidence:
                    # Sanitize HTML evidence to remove unsupported attributes
                    sanitized_evidence = ReportService.sanitize_html_for_reportlab(finding.evidence)
                    try:
                        evidence_para = Paragraph(sanitized_evidence, styles['Normal'])
                    except Exception:
                        # If Paragraph fails, convert to plain text
                        evidence_para = Paragraph(html.unescape(re.sub(r'<[^>]+>', '', sanitized_evidence)), styles['Normal'])
                    finding_data.append(['Evidence:', evidence_para])
                
                # Add remediation if available (check for non-empty string)
                # Use getattr as fallback in case field doesn't exist on old records
                remediation_value = getattr(finding, 'remediation', None)
                if remediation_value:
                    remediation_text = str(remediation_value).strip()
                    if remediation_text:
                        # Sanitize remediation text in case it contains HTML
                        sanitized_remediation = ReportService.sanitize_html_for_reportlab(remediation_text)
                        try:
                            remediation_para = Paragraph(sanitized_remediation, styles['Normal'])
                        except Exception:
                            # If Paragraph fails, convert to plain text
                            remediation_para = Paragraph(html.unescape(re.sub(r'<[^>]+>', '', sanitized_remediation)), styles['Normal'])
                        finding_data.append(['Remediation:', remediation_para])
                
                finding_table = Table(finding_data, colWidths=[1.5*inch, 4.5*inch])
                finding_table.setStyle(TableStyle([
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
                
                elements.append(finding_table)
                elements.append(Spacer(1, 0.2*inch))
        else:
            elements.append(Paragraph("No findings were discovered during this scan.", styles['Normal']))
            elements.append(Spacer(1, 0.2*inch))
        
        # Scan metadata section
        if scan.scan_metadata:
            elements.append(PageBreak())
            elements.append(Paragraph("Scan Metadata", heading_style))
            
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
                metadata_table2 = Table(metadata_info, colWidths=[2*inch, 4*inch])
                metadata_table2.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#F0F9FF')),
                    ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, -1), 10),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                    ('TOPPADDING', (0, 0), (-1, -1), 8),
                    ('GRID', (0, 0), (-1, -1), 1, colors.grey),
                ]))
                elements.append(metadata_table2)
        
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
