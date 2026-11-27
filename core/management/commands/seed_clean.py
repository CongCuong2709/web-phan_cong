"""Lệnh seed_clean: Khởi tạo tổ chức sạch với 6 phòng ban và 18 tài khoản nhân sự thật TAG (Đặc tả 12.1)."""

from django.core.management.base import BaseCommand
from django.db import transaction

from core.constants import Role, STANDARD_DEPARTMENTS
from core.models import Department, User, UserDepartment
from core.roster import DEFAULT_ACCOUNTS_PASSWORD, REAL_ACCOUNTS_ROSTER


class Command(BaseCommand):
    help = "Khởi tạo tổ chức sạch TAG (6 phòng ban chuẩn + 18 tài khoản nhân sự thật, không tạo dự án mẫu)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset-passwords",
            action="store_true",
            help="Đặt lại mật khẩu của các tài khoản đã tồn tại về mật khẩu khởi tạo mặc định.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        reset_pw = options["reset_passwords"]

        dept_map = {}
        for sort_order, code, name in STANDARD_DEPARTMENTS:
            dept, _ = Department.objects.update_or_create(
                code=code,
                defaults={"name": name, "sort_order": sort_order},
            )
            dept_map[code] = dept

        created_count = 0
        updated_count = 0

        for entry in REAL_ACCOUNTS_ROSTER:
            username = entry["username"]
            user = User.objects.filter(username__iexact=username).first()
            is_admin = entry["role"] == Role.ADMIN
            if user is None:
                user = User(
                    username=username,
                    full_name=entry["full_name"],
                    role=entry["role"],
                    job_title=entry["job_title"],
                    is_active=True,
                    is_staff=is_admin,
                    is_superuser=is_admin,
                )
                user.set_password(DEFAULT_ACCOUNTS_PASSWORD)
                user.save()
                created_count += 1
            else:
                user.username = username
                user.full_name = entry["full_name"]
                user.role = entry["role"]
                user.job_title = entry["job_title"]
                user.is_active = True
                user.is_staff = is_admin
                user.is_superuser = is_admin
                if reset_pw:
                    user.set_password(DEFAULT_ACCOUNTS_PASSWORD)
                user.save()
                updated_count += 1

            # Đồng bộ phân bổ phòng ban + chức vụ Trưởng phòng
            desired = {dept_map[code].id: is_head for code, is_head in entry["departments"]}
            UserDepartment.objects.filter(user=user).exclude(department_id__in=desired.keys()).delete()
            for dept_id, is_head in desired.items():
                UserDepartment.objects.update_or_create(
                    user=user,
                    department_id=dept_id,
                    defaults={"is_head": is_head},
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Đã khởi tạo tổ chức sạch TAG: {len(dept_map)} phòng ban, "
                f"{created_count} tài khoản mới, {updated_count} tài khoản cập nhật "
                f"(mật khẩu khởi tạo: {DEFAULT_ACCOUNTS_PASSWORD})."
            )
        )
