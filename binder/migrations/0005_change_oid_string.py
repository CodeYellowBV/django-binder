from __future__ import unicode_literals

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('binder', '0004_history_changeset_change_date'),
    ]

    operations = [
        migrations.AddField(
            model_name='change',
            name='oid_string',
            field=models.TextField(blank=True),
        ),
        migrations.AddIndex(
            model_name='change',
            index=models.Index(
                fields=['oid_string'],
                name='change_oid_string_idx',
                condition=~models.Q(oid_string=''),
            ),
        )
    ]
