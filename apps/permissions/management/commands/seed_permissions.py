
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.permissions.models import Permission, RolePermission
from apps.permissions.choices import PERMISSIONS
from apps.permissions.role_defaults import ROLE_PERMISSIONS


class Command(BaseCommand):

    help = "Create default Farabin permissions and role assignments"

    @transaction.atomic
    def handle(self, *args, **options):

        permission_map = {}

        for item in PERMISSIONS:
            permission, _ = Permission.objects.update_or_create(
                code=item["code"],
                defaults={
                    "name": item["name"],
                    "category": item["category"],
                    "is_active": True,
                },
            )

            permission_map[item["code"]] = permission

        created_count = 0

        for role, codes in ROLE_PERMISSIONS.items():

            for code in codes:

                permission = permission_map.get(code)

                if permission is None:
                    raise ValueError(
                        f"Unknown permission code: {code}"
                    )

                _, created = RolePermission.objects.get_or_create(
                    role=role,
                    permission=permission,
                )

                if created:
                    created_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"{len(permission_map)} permissions synchronized."
            )
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"{created_count} role permissions created."
            )
        )
