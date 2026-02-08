from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('questionnaires', '0012_add_questionnaire_project_fk'),
    ]

    operations = [
        migrations.AddField(
            model_name='questionnaire',
            name='contact_email',
            field=models.EmailField(
                blank=True,
                null=True,
                max_length=254,
                help_text='Reply-to email for vendor questions',
            ),
        ),
    ]


