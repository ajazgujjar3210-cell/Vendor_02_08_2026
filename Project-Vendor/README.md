# Ocean - Vendor Assessment

A comprehensive cybersecurity vendor risk management system built with Django.

## Features

- Vendor Management - Complete vendor lifecycle management
- Questionnaire Framework - Template-based questionnaire creation
- Assessment Workflow - End-to-end assessment process
- Risk Scoring - Automated risk calculation
- Security Scanning - Automated vulnerability scanning (NMAP & ZAP)
- **Code Review** - Static code analysis with Semgrep (security & best practices)
- **Notification System** - Real-time in-app notifications for key events
- Reporting - PDF and Excel report generation
- Multi-Factor Authentication - Enhanced security
- Role-Based Access Control - Granular permissions

## Technology Stack

- **Backend**: Django 4.2.7, Django REST Framework 3.14.0
- **Authentication**: JWT (djangorestframework-simplejwt)
- **Database**: SQLite (Development) / PostgreSQL (Production)
- **Task Queue**: Celery with Redis
- **Frontend**: Alpine.js, Tailwind CSS
- **Security Scanning**: NMAP, OWASP ZAP
- **Code Analysis**: Semgrep (static code analysis)

## Quick Start

1. Create virtual environment:
```bash
python -m venv venv
venv\Scripts\activate  # Windows
source venv/bin/activate  # Linux/Mac
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Configure environment variables:
```bash
cp .env.example .env
# Edit .env with your settings
```

4. Run migrations:
```bash
python manage.py migrate
```

5. Create superuser:
```bash
python manage.py createsuperuser
```

6. Start development server:
```bash
python manage.py runserver
```

## Code Review with Semgrep

Run static code analysis to detect security vulnerabilities and code quality issues:

```bash
# Security scan
run_semgrep_security.bat

# Best practices scan
run_semgrep_best_practices.bat

# Full comprehensive scan
run_semgrep_full.bat
```

See [SEMGREP_SETUP.md](SEMGREP_SETUP.md) for complete setup and usage guide.

## Project Structure

```
project/
├── config/              # Django project settings
├── core/                # Core utilities, permissions, middleware
├── organizations/       # Multi-tenant organization management
├── users/              # User management & authentication
├── vendors/            # Vendor management
├── question_templates/ # Question template management
├── questionnaires/     # Questionnaire creation & distribution
├── assessments/        # Assessment workflow & review
├── security_scans/     # Security scanning
└── notifications/      # Reusable email service
```

## Documentation

- **[Notification System](docs/NOTIFICATIONS.md)** - Complete guide for the in-app notification system
- **[Notification Quick Start](docs/NOTIFICATIONS_QUICK_START.md)** - Quick reference for notifications
- **[Security Scanning Guide](SECURITY_SCANNING_COMPLETE_GUIDE.md)** - Security scanning setup and usage
- **[Semgrep Code Review](SEMGREP_SETUP.md)** - Static code analysis setup and usage
- **[Technologies Explained](TECHNOLOGIES_EXPLAINED.md)** - Technology stack overview

