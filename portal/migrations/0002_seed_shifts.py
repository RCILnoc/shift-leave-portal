from datetime import time

from django.db import migrations


PREDEFINED_SHIFTS = [
    ("S1", "Morning", time(6, 0), time(14, 0)),
    ("S2", "Day", time(14, 0), time(22, 0)),
    ("S3", "Night", time(22, 0), time(6, 0)),
    ("S4", "General", time(9, 0), time(17, 0)),
]


def seed_shifts(apps, schema_editor):
    Shift = apps.get_model("portal", "Shift")
    for code, name, in_time, out_time in PREDEFINED_SHIFTS:
        Shift.objects.update_or_create(
            shift_code=code,
            defaults={
                "shift_name": name,
                "in_time": in_time,
                "out_time": out_time,
            },
        )


class Migration(migrations.Migration):
    dependencies = [
        ("portal", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_shifts, migrations.RunPython.noop),
    ]
