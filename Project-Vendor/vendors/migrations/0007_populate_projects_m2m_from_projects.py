# Data migration: populate projects_m2m from projects (JSONField list of strings)

from django.db import migrations


def populate_projects_m2m(apps, schema_editor):
    Vendor = apps.get_model('vendors', 'Vendor')
    Project = apps.get_model('assessments', 'Project')
    for vendor in Vendor.objects.all():
        names = []
        if vendor.project_name and vendor.project_name.strip():
            names.append(vendor.project_name.strip())
        if vendor.projects and isinstance(vendor.projects, list):
            for p in vendor.projects:
                if p and isinstance(p, str) and p.strip():
                    names.append(p.strip())
        seen = set()
        for name in names:
            if name in seen:
                continue
            seen.add(name)
            project, _ = Project.objects.get_or_create(
                organization=vendor.organization,
                name=name,
                defaults={'description': ''}
            )
            vendor.projects_m2m.add(project)


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('vendors', '0006_add_projects_m2m'),
        ('assessments', '0004_add_project_model'),
    ]

    operations = [
        migrations.RunPython(populate_projects_m2m, noop_reverse),
    ]
