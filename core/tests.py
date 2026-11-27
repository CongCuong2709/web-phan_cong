"""Bộ kiểm thử toàn diện khóa cứng 8 kịch bản nghiệm thu (12.2), 10 tình huống biên (11) và chống Leak."""

import io
import shutil
import tempfile
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.core.exceptions import PermissionDenied
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client, TestCase, override_settings

from core import policy, rules, services
from core.constants import CommentType, Level, NotificationKind, Priority, Role, Status, WeeklyStatus
from core.dates import today_vn, week_bounds_vn
from core.models import Attachment, AuditLog, DailyLog, Department, Notification, TaskComment, User, WeeklyReport, WorkNode


def _make_valid_pdf(name="ket_qua.pdf"):
    return SimpleUploadedFile(name, b"%PDF-1.4\n%TAG valid pdf content\n%%EOF", content_type="application/pdf")


def _make_valid_docx(name="bao_cao.docx"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        zf.writestr("word/document.xml", "<w:document/>")
    return SimpleUploadedFile(
        name,
        buf.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


class TagSystemAcceptanceTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._tmp_uploads = Path(tempfile.mkdtemp(prefix="tag_test_uploads_"))
        cls._upload_override = override_settings(UPLOADS_DIR=cls._tmp_uploads)
        cls._upload_override.enable()

    @classmethod
    def tearDownClass(cls):
        cls._upload_override.disable()
        shutil.rmtree(cls._tmp_uploads, ignore_errors=True)
        super().tearDownClass()

    @classmethod
    def setUpTestData(cls):
        call_command("seed_clean")
        cls.admin = User.objects.get(username="admin")
        cls.board = User.objects.get(username="DungDN")
        cls.khanh = User.objects.get(username="KhanhNH")  # Điều hành kiêm Trưởng phòng QLDA
        cls.ha = User.objects.get(username="HaLT")  # Nhân viên QLDA
        cls.cuong = User.objects.get(username="CuongNC")  # Trưởng phòng KTTM
        cls.hang = User.objects.get(username="HangNT")  # Nhân viên KTTM
        cls.thanh = User.objects.get(username="ThanhNX")  # Trưởng phòng BCT
        cls.long_bct = User.objects.get(username="LongDN")  # Nhân viên BCT
        cls.nam = User.objects.get(username="NamNH")  # Trưởng phòng NS

        cls.dept_qlda = Department.objects.get(code="QLDA")
        cls.dept_kttm = Department.objects.get(code="KTTM")
        cls.dept_bct = Department.objects.get(code="BCT")
        cls.today = today_vn()

    def _create_base_tree(self):
        da = services.create_node(
            self.board,
            level=Level.PROJECT,
            parent=None,
            code="DA-01",
            title="Dự án Long Hậu",
            owner=self.khanh,
            start_date=self.today - timedelta(days=10),
            due_date=self.today + timedelta(days=30),
        )
        gd = services.create_node(
            self.khanh,
            level=Level.PHASE,
            parent=da,
            code="GD-01",
            title="Giai đoạn Móng",
            start_date=self.today - timedelta(days=8),
            due_date=self.today + timedelta(days=20),
        )
        hm = services.create_node(
            self.khanh,
            level=Level.CATEGORY,
            parent=gd,
            code="HM-KTTM",
            title="Mua sắm vật tư",
            owner=self.cuong,
            department=self.dept_kttm,
            start_date=self.today - timedelta(days=6),
            due_date=self.today + timedelta(days=15),
        )
        dv1 = services.create_node(
            self.cuong,
            level=Level.TASK,
            parent=hm,
            code="DV-01",
            title="Đối chiếu công nợ thép",
            owner=self.hang,
            start_date=self.today - timedelta(days=5),
            due_date=self.today + timedelta(days=5),
            priority=Priority.HIGH,
        )
        dv2 = services.create_node(
            self.cuong,
            level=Level.TASK,
            parent=hm,
            code="DV-02",
            title="Trình ký phụ lục bê tông",
            owner=self.hang,
            start_date=self.today - timedelta(days=5),
            due_date=self.today + timedelta(days=5),
        )
        return da, gd, hm, dv1, dv2

    # ------------------------------------------------------------------
    # KỊCH BẢN 1: Luồng phân cấp chuẩn từ trên xuống & chặn sai vai trò/phòng ban
    # ------------------------------------------------------------------
    def test_scenario_1_hierarchy_and_role_enforcement(self):
        da, gd, hm, dv1, _ = self._create_base_tree()
        self.assertEqual(gd.owner_id, self.khanh.id)
        self.assertEqual(dv1.department_id, self.dept_kttm.id)

        # Nhân viên không thể tạo dự án hay đầu việc
        with self.assertRaises(PermissionDenied):
            services.create_node(self.hang, level=Level.PROJECT, parent=None, title="Trái phép", owner=self.khanh)
        with self.assertRaises(PermissionDenied):
            services.create_node(self.hang, level=Level.TASK, parent=hm, title="Trái phép", owner=self.hang)

        # Điều hành không thể tạo Dự án T1 và không tự đổi Điều hành phụ trách T1
        with self.assertRaises(PermissionDenied):
            services.create_node(self.khanh, level=Level.PROJECT, parent=None, title="Trái phép", owner=self.khanh)
        self.assertFalse(policy.can_change_owner(self.khanh, da))

        # Trưởng phòng không được giao đầu việc cho nhân sự khác phòng (LongDN thuộc BCT, không thuộc KTTM)
        with self.assertRaises(services.DomainError):
            services.create_node(
                self.cuong,
                level=Level.TASK,
                parent=hm,
                title="Giao sai phòng",
                owner=self.long_bct,
                start_date=self.today,
                due_date=self.today + timedelta(days=2),
            )

        # Quyết định #7: Khóa đổi phòng ban T3 khi đã có T4 con
        with self.assertRaises(services.DomainError):
            services.update_node(self.khanh, hm, department=self.dept_bct, owner=self.thanh)

        # Quyết định #6: Tự gợi ý mã tiếp theo chuẩn
        self.assertEqual(services.suggest_next_code(Level.TASK, hm), "DV-03")

    # ------------------------------------------------------------------
    # KỊCH BẢN 2 + TÌNH HUỐNG BIÊN #1, #2: Thực thi, Nhật ký VN 00:00-07:00, Duyệt & Đã xong bất biến
    # ------------------------------------------------------------------
    def test_scenario_2_execution_daily_log_rollup_and_immutable_done(self):
        da, gd, hm, dv1, dv2 = self._create_base_tree()

        # Nhân viên bấm Bắt đầu -> cha tự chuyển Đang làm
        services.start_task(self.hang, dv1)
        hm.refresh_from_db()
        gd.refresh_from_db()
        da.refresh_from_db()
        self.assertEqual(hm.status, Status.IN_PROGRESS)
        self.assertEqual(gd.status, Status.IN_PROGRESS)
        self.assertEqual(da.status, Status.IN_PROGRESS)

        # Tình huống biên #1: 02:30 sáng giờ VN (= 19:30 hôm trước UTC) vẫn phải ghi đúng ngày VN!
        early_vn = datetime(2026, 11, 26, 2, 30, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh"))
        with patch("core.dates.timezone.localdate", return_value=early_vn.date()):
            log1 = services.upsert_daily_log(self.hang, dv1, work_done="Làm sáng sớm", progress=40)
            self.assertEqual(log1.log_date, date(2026, 11, 26))
            # Tình huống biên #2: Ghi nhiều lần trong cùng 1 ngày -> ghi đè, không trùng bản ghi
            log2 = services.upsert_daily_log(self.hang, dv1, work_done="Cập nhật chiều", progress=60)
            self.assertEqual(log1.id, log2.id)
            self.assertEqual(DailyLog.objects.filter(task=dv1, log_date=date(2026, 11, 26)).count(), 1)

        # Rollup trung bình cộng: dv1=60%, dv2=0% -> hm=30%, gd=30%, da=30%
        hm.refresh_from_db()
        gd.refresh_from_db()
        da.refresh_from_db()
        self.assertEqual(hm.progress, 30)
        self.assertEqual(gd.progress, 30)
        self.assertEqual(da.progress, 30)

        # Báo xong kèm tệp kết quả
        services.submit_or_complete_task(
            self.hang, dv1, note="Gửi file bàn giao", uploaded_files=[_make_valid_pdf()]
        )
        dv1.refresh_from_db()
        self.assertEqual(dv1.status, Status.PENDING_REVIEW)
        self.assertEqual(dv1.progress, 100)
        att = dv1.attachments.first()
        self.assertIsNotNone(att)
        self.assertTrue(att.is_comment_attachment)
        # Tệp trong trao đổi KHÔNG AI được xóa kể cả Admin
        self.assertFalse(policy.can_delete_attachment(self.admin, att))

        # Trả về bắt buộc nhập lý do
        with self.assertRaises(services.DomainError):
            services.reject_task(self.cuong, dv1, reason="   ")
        services.reject_task(self.cuong, dv1, reason="Thiếu chữ ký xác nhận")
        dv1.refresh_from_db()
        self.assertEqual(dv1.status, Status.IN_PROGRESS)

        # Báo xong lại -> Duyệt -> Đã xong vĩnh viễn (kể cả Admin không đổi ngược được)
        services.submit_or_complete_task(self.hang, dv1, note="Đã bổ sung chữ ký")
        services.approve_task(self.cuong, dv1, note="Đạt yêu cầu")
        dv1.refresh_from_db()
        self.assertEqual(dv1.status, Status.DONE)
        with self.assertRaises(services.DomainError):
            services.update_node(self.admin, dv1, status=Status.IN_PROGRESS)

    # ------------------------------------------------------------------
    # KỊCH BẢN 3 + TÌNH HUỐNG BIÊN #5: Báo vướng mắc không đổi trạng thái & Gỡ vướng
    # ------------------------------------------------------------------
    def test_scenario_3_blocker_without_status_change_and_unblock(self):
        _, _, _, dv1, _ = self._create_base_tree()
        services.start_task(self.hang, dv1)
        services.post_task_comment(
            self.hang, dv1, comment_type=CommentType.BLOCKER, content="Nhà cung cấp chưa xuất hóa đơn"
        )
        dv1.refresh_from_db()
        self.assertEqual(dv1.status, Status.IN_PROGRESS)  # Không ép đổi trạng thái
        self.assertTrue(rules.needs_support(dv1))
        self.assertEqual(
            policy.visible_team_tasks_queryset(self.cuong).filter(rules.needs_support_q()).count(),
            1,
        )

        # Trưởng phòng gỡ vướng
        services.unblock_task(self.cuong, dv1, note="Đã liên hệ kế toán trưởng nhà cung cấp")
        dv1.refresh_from_db()
        self.assertEqual(dv1.blocker_note, "")
        self.assertFalse(rules.needs_support(dv1))
        self.assertFalse(
            TaskComment.objects.filter(task=dv1, comment_type=CommentType.BLOCKER, is_resolved=False).exists()
        )

    # ------------------------------------------------------------------
    # KỊCH BẢN 4 + TÌNH HUỐNG BIÊN #4 & #8: Nghiệm thu cha, Giai đoạn lưu trữ, Trưởng phòng tự làm
    # ------------------------------------------------------------------
    def test_scenario_4_parent_acceptance_archived_phase_and_self_managed_head_task(self):
        da, gd1, hm, dv1, dv2 = self._create_base_tree()
        # Tạo thêm giai đoạn 2 chưa xong rồi lưu trữ (Tình huống biên #4)
        gd2 = services.create_node(
            self.khanh,
            level=Level.PHASE,
            parent=da,
            code="GD-02",
            title="Giai đoạn tạm dừng",
            start_date=self.today,
            due_date=self.today + timedelta(days=10),
        )
        services.archive_node(self.khanh, gd2)

        # Trưởng phòng tự làm đầu việc trong hạng mục mình phụ trách (Tình huống biên #8)
        dv_self = services.create_node(
            self.cuong,
            level=Level.TASK,
            parent=hm,
            code="DV-03",
            title="Trưởng phòng chốt giá trực tiếp",
            owner=self.cuong,
            start_date=self.today,
            due_date=self.today + timedelta(days=3),
        )
        self.assertTrue(policy.is_self_managed_task(self.cuong, dv_self))
        services.start_task(self.cuong, dv_self)
        services.submit_or_complete_task(self.cuong, dv_self, note="Xong trực tiếp")
        dv_self.refresh_from_db()
        self.assertEqual(dv_self.status, Status.DONE)

        # Còn dv1, dv2 chưa xong -> nghiệm thu Hạng mục bị chặn
        with self.assertRaises(services.DomainError):
            services.accept_node(self.cuong, hm)

        # Hoàn tất dv1, dv2 -> nghiệm thu HM -> GD1 -> DA (bất chấp GD2 đang lưu trữ chưa xong!)
        for dv in (dv1, dv2):
            services.start_task(self.hang, dv)
            services.submit_or_complete_task(self.hang, dv)
            services.approve_task(self.cuong, dv)

        # Cha 100% vẫn KHÔNG tự động Đã xong (Đặc tả 2.4)
        hm.refresh_from_db()
        self.assertEqual(hm.progress, 100)
        self.assertEqual(hm.status, Status.IN_PROGRESS)

        services.accept_node(self.cuong, hm)
        services.accept_node(self.khanh, gd1)
        services.accept_node(self.khanh, da)
        da.refresh_from_db()
        self.assertEqual(da.status, Status.DONE)

    # ------------------------------------------------------------------
    # KỊCH BẢN 5 + TÌNH HUỐNG BIÊN #3: Thời hạn 2 chiều Cha - Con
    # ------------------------------------------------------------------
    def test_scenario_5_two_way_date_nesting(self):
        da, gd, hm, dv1, _ = self._create_base_tree()

        # Tạo con vượt hạn cha -> bị chặn
        with self.assertRaises(services.DomainError):
            services.create_node(
                self.cuong,
                level=Level.TASK,
                parent=hm,
                title="Quá hạn cha",
                owner=self.hang,
                start_date=self.today,
                due_date=hm.due_date + timedelta(days=2),
            )

        # Thu hẹp hạn cha làm lọt mục con -> bị chặn
        with self.assertRaises(services.DomainError):
            services.update_node(self.khanh, hm, due_date=dv1.due_date - timedelta(days=1))

        # Ngày bắt đầu > hạn chót -> bị chặn
        with self.assertRaises(services.DomainError):
            services.update_node(self.cuong, dv1, start_date=self.today + timedelta(days=5), due_date=self.today + timedelta(days=2))

    # ------------------------------------------------------------------
    # KỊCH BẢN 6: Lưu trữ & Khôi phục + không rò rỉ tiến độ/sửa
    # ------------------------------------------------------------------
    def test_scenario_6_archive_and_restore(self):
        da, gd1, hm, dv1, _ = self._create_base_tree()
        services.start_task(self.hang, dv1)
        services.upsert_daily_log(self.hang, dv1, work_done="Đạt 80%", progress=80)
        da.refresh_from_db()
        self.assertEqual(da.progress, 40)

        services.archive_node(self.khanh, gd1)
        da.refresh_from_db()
        self.assertEqual(da.progress, 0)  # Giai đoạn lưu trữ bị loại khỏi tiến độ dự án
        self.assertFalse(policy.visible_nodes_queryset(self.hang).filter(pk=dv1.id).exists())

        # Nhánh lưu trữ là chỉ đọc tuyệt đối
        hm.refresh_from_db()
        dv1.refresh_from_db()
        self.assertFalse(policy.can_edit_node(self.cuong, dv1))
        with self.assertRaises(PermissionDenied):
            services.upsert_daily_log(self.hang, dv1, work_done="Cố ghi khi lưu trữ", progress=90)

        # Khôi phục lại hoạt động bình thường
        services.restore_node(self.khanh, gd1)
        da.refresh_from_db()
        self.assertEqual(da.progress, 40)

    # ------------------------------------------------------------------
    # KỊCH BẢN 7 + TÌNH HUỐNG BIÊN #6: Báo cáo tuần & Điều hành kiêm Trưởng phòng
    # ------------------------------------------------------------------
    def test_scenario_7_weekly_reports_and_director_head(self):
        monday, _ = week_bounds_vn(self.today)

        # Điều hành kiêm Trưởng phòng (KhanhNH): đủ 4 tab NHƯNG KHÔNG viết báo cáo tuần
        self.assertEqual(policy.allowed_tabs_for_user(self.khanh), ["tree", "team", "my_tasks", "reports"])
        self.assertFalse(policy.can_write_weekly_report(self.khanh))
        with self.assertRaises(PermissionDenied):
            services.save_weekly_report(self.khanh, week_start=monday, items_data=[{"task_name": "Test"}])

        # Nhân viên & Trưởng phòng cấp nhân viên lập báo cáo tuần hiện tại
        rep = services.save_weekly_report(
            self.hang,
            week_start=monday,
            items_data=[{"task_name": "Khớp công nợ", "result": "Xong", "status": WeeklyStatus.DONE, "issues": ""}],
        )
        self.assertIsNotNone(rep)
        services.save_weekly_report(
            self.cuong,
            week_start=monday,
            items_data=[{"task_name": "Điều phối KTTM", "result": "Ổn", "status": WeeklyStatus.IN_PROGRESS, "issues": ""}],
        )

        # Chặn sửa tuần quá khứ & chặn tạo tuần tương lai
        with self.assertRaises(services.DomainError):
            services.save_weekly_report(self.hang, week_start=monday - timedelta(days=7), items_data=[{"task_name": "Cũ"}])
        with self.assertRaises(services.DomainError):
            services.save_weekly_report(self.hang, week_start=monday + timedelta(days=7), items_data=[{"task_name": "Tương lai"}])

        # Phạm vi xem tổng hợp: CuongNC (Trưởng phòng KTTM) chỉ thấy KTTM, không thấy BCT; Board/Director thấy toàn công ty
        cuong_targets = set(policy.weekly_report_target_users(self.cuong).values_list("username", flat=True))
        self.assertIn("HangNT", cuong_targets)
        self.assertNotIn("LongDN", cuong_targets)
        board_targets = set(policy.weekly_report_target_users(self.board).values_list("username", flat=True))
        self.assertIn("HangNT", board_targets)
        self.assertIn("LongDN", board_targets)
        self.assertNotIn("KhanhNH", board_targets)

    # ------------------------------------------------------------------
    # KỊCH BẢN 8 + TÌNH HUỐNG BIÊN #7: Đổi mật khẩu không đá phiên khác, Đăng xuất, 401 HTMX
    # ------------------------------------------------------------------
    def test_scenario_8_auth_password_change_session_and_htmx_401(self):
        # Thiết bị 1 đăng nhập (không phân biệt hoa/thường + khoảng trắng)
        c1 = Client()
        r_login = c1.post("/login/", {"username": "  hangnt  ", "password": "123456"})
        self.assertEqual(r_login.status_code, 302)
        self.assertEqual(r_login["Location"], "/my-tasks/")

        # Thiết bị 2 đổi mật khẩu ngay trên màn hình đăng nhập
        c2 = Client()
        r_pw = c2.post(
            "/change-password/",
            {
                "username": "HangNT",
                "current_password": "123456",
                "new_password": "newpass2026",
                "confirm_password": "newpass2026",
            },
        )
        self.assertEqual(r_pw.status_code, 302)
        self.assertIn("changed=1", r_pw["Location"])

        # Thiết bị 1 VẪN duy trì phiên hoạt động (Đặc tả 6.3)
        self.assertEqual(c1.get("/my-tasks/").status_code, 200)

        # Đăng nhập lại bằng mật khẩu mới thành công, mật khẩu cũ bị từ chối
        self.assertEqual(c2.post("/login/", {"username": "HangNT", "password": "123456"}).status_code, 200)
        self.assertEqual(c2.post("/login/", {"username": "HangNT", "password": "newpass2026"}).status_code, 302)

        # Đăng xuất thu hồi phiên
        c1.post("/logout/")
        # Tình huống biên #7: HTMX request khi hết phiên trả 401 (không redirect làm mất form!)
        r_htmx = c1.get("/my-tasks/", HTTP_HX_REQUEST="true")
        self.assertEqual(r_htmx.status_code, 401)
        self.assertIn("HX-Trigger", r_htmx.headers)

        # Khóa tài khoản nhân viên -> lập tức thu hồi phiên đang mở ở c2
        self.hang.is_active = False
        self.hang.save()
        self.assertEqual(c2.get("/my-tasks/").status_code, 302)

    # ------------------------------------------------------------------
    # TÌNH HUỐNG BIÊN #9 & #10 + CHỐNG LEAK TỆP & MAGIC BYTES & ADMIN SNAPSHOT
    # ------------------------------------------------------------------
    def test_edge_cases_9_10_file_security_and_admin_delete_snapshot(self):
        da, gd, hm, dv1, _ = self._create_base_tree()

        # Tình huống biên #9: Chờ duyệt quá hạn KHÔNG bị tính Quá hạn
        services.update_node(self.cuong, dv1, start_date=self.today - timedelta(days=5), due_date=self.today - timedelta(days=2))
        services.start_task(self.hang, dv1)
        self.assertTrue(rules.is_overdue(dv1, self.today))
        services.submit_or_complete_task(self.hang, dv1)
        dv1.refresh_from_db()
        self.assertEqual(dv1.status, Status.PENDING_REVIEW)
        self.assertFalse(rules.is_overdue(dv1, self.today))

        # Kiểm tra tệp 2 lớp (Magic Bytes): chặn tệp giả mạo đổi đuôi .pdf & .docx
        fake_pdf = SimpleUploadedFile("virus.pdf", b"MZ\x90\x00not a real pdf", content_type="application/pdf")
        with self.assertRaises(services.DomainError):
            services.add_assignment_attachments(self.cuong, dv1, [fake_pdf])

        # Upload tệp thật hợp lệ & kiểm tra phân quyền tải xuống (Tình huống biên #10)
        atts = services.add_assignment_attachments(self.cuong, dv1, [_make_valid_docx()])
        att = atts[0]

        # LongDN (nhân viên BCT) không có quyền xem đầu việc của HangNT (KTTM) hay tải tệp của dv1!
        c_long = Client()
        c_long.force_login(self.long_bct)
        self.assertEqual(c_long.get(f"/nodes/{dv1.id}/detail/").status_code, 403)
        self.assertEqual(c_long.get(f"/attachments/{att.id}/download/").status_code, 403)

        # HangNT (người làm dv1) tải tệp hợp lệ thành công với X-Content-Type-Options: nosniff
        c_hang = Client()
        c_hang.force_login(self.hang)
        resp_dl = c_hang.get(f"/attachments/{att.id}/download/")
        self.assertEqual(resp_dl.status_code, 200)
        self.assertEqual(resp_dl["X-Content-Type-Options"], "nosniff")
        resp_dl.close()

        # Quản trị hệ thống xóa vĩnh viễn T4 -> sao chụp nhật ký & trao đổi vào AuditLog
        services.post_task_comment(self.hang, dv1, comment_type=CommentType.NOTE, content="Ghi chú trước xóa")
        services.upsert_daily_log(self.cuong, dv1, work_done="Nhật ký trước xóa", progress=95)
        dv1_id = dv1.id
        services.delete_node_permanently(self.admin, dv1)
        audit = AuditLog.objects.filter(entity_type="work_node", entity_id=str(dv1_id), action="delete").first()
        self.assertIsNotNone(audit)
        self.assertEqual(len(audit.before_data["daily_logs"]), 1)
        self.assertGreaterEqual(len(audit.before_data["comments"]), 1)

    # ------------------------------------------------------------------
    # KIỂM TRA RENDER HTTP TOÀN BỘ 4 MÀN HÌNH + SEED_DEMO KHÔNG LỖI 500
    # ------------------------------------------------------------------
    def test_all_screens_render_cleanly_for_all_roles(self):
        call_command("seed_demo")
        for username, urls in [
            ("admin", ["/tree/", "/team/", "/my-tasks/", "/reports/overview/", "/reports/summary/", "/notifications/bell/"]),
            ("DungDN", ["/tree/", "/reports/overview/", "/reports/summary/"]),
            ("KhanhNH", ["/tree/", "/team/", "/my-tasks/", "/reports/overview/", "/reports/summary/"]),
            ("ThanhNX", ["/tree/", "/team/", "/my-tasks/", "/reports/overview/", "/reports/my-weekly/", "/reports/summary/"]),
            ("HangNT", ["/my-tasks/", "/tree/", "/reports/my-weekly/"]),
        ]:
            c = Client()
            u = User.objects.get(username=username)
            c.force_login(u)
            for url in urls:
                r = c.get(url)
                self.assertEqual(r.status_code, 200, f"Lỗi render {url} với {username}: status={r.status_code}")

        # Health & PWA endpoints
        c_pub = Client()
        self.assertEqual(c_pub.get("/health/").status_code, 200)
        self.assertEqual(c_pub.get("/manifest.json").status_code, 200)
        self.assertEqual(c_pub.get("/sw.js").status_code, 200)

    def test_http_end_to_end_workflows_and_role_redirects(self):
        # 1. Nhân viên truy cập /team/ tự động chuyển về trang mặc định /my-tasks/ (Đặc tả 10.1)
        c_hang = Client()
        c_hang.force_login(self.hang)
        r_redir = c_hang.get("/team/")
        self.assertEqual(r_redir.status_code, 302)
        self.assertEqual(r_redir["Location"], "/my-tasks/")

        # 2. Điều hành kiêm Trưởng phòng (KhanhNH) vào /reports/my-weekly/ chuyển về /reports/overview/
        c_khanh = Client()
        c_khanh.force_login(self.khanh)
        r_kh = c_khanh.get("/reports/my-weekly/")
        self.assertEqual(r_kh.status_code, 302)
        self.assertEqual(r_kh["Location"], "/reports/overview/")

        # 3. Luồng HTTP thật: Tạo Dự án -> Giai đoạn -> Hạng mục -> Đầu việc -> Upload lỗi 400 -> Daily log batch -> Weekly POST
        c_board = Client()
        c_board.force_login(self.board)
        r_p = c_board.post(
            "/nodes/create/",
            {
                "level": "1",
                "code": "DA-HTTP",
                "title": "Dự án HTTP Test",
                "owner_id": str(self.khanh.id),
                "start_date": (self.today - timedelta(days=5)).isoformat(),
                "due_date": (self.today + timedelta(days=20)).isoformat(),
            },
            HTTP_HX_REQUEST="true",
        )
        self.assertEqual(r_p.status_code, 200)
        proj = WorkNode.objects.get(code="DA-HTTP")

        # Tạo Giai đoạn & Hạng mục qua HTTP
        self.assertEqual(
            c_khanh.post(
                "/nodes/create/",
                {
                    "level": "2",
                    "parent_id": str(proj.id),
                    "code": "GD-01",
                    "title": "Giai đoạn 1",
                    "start_date": (self.today - timedelta(days=3)).isoformat(),
                    "due_date": (self.today + timedelta(days=15)).isoformat(),
                },
                HTTP_HX_REQUEST="true",
            ).status_code,
            200,
        )
        phase = WorkNode.objects.get(parent=proj, code="GD-01")
        self.assertEqual(
            c_khanh.post(
                "/nodes/create/",
                {
                    "level": "3",
                    "parent_id": str(phase.id),
                    "code": "HM-01",
                    "title": "Hạng mục KTTM",
                    "owner_id": str(self.cuong.id),
                    "department_id": str(self.dept_kttm.id),
                    "start_date": (self.today - timedelta(days=2)).isoformat(),
                    "due_date": (self.today + timedelta(days=10)).isoformat(),
                },
                HTTP_HX_REQUEST="true",
            ).status_code,
            200,
        )
        cat = WorkNode.objects.get(parent=phase, code="HM-01")

        c_cuong = Client()
        c_cuong.force_login(self.cuong)
        self.assertEqual(
            c_cuong.post(
                "/nodes/create/",
                {
                    "level": "4",
                    "parent_id": str(cat.id),
                    "code": "DV-01",
                    "title": "Đầu việc HTTP",
                    "owner_id": str(self.hang.id),
                    "priority": Priority.HIGH,
                    "start_date": self.today.isoformat(),
                    "due_date": (self.today + timedelta(days=5)).isoformat(),
                },
                HTTP_HX_REQUEST="true",
            ).status_code,
            200,
        )
        task = WorkNode.objects.get(parent=cat, code="DV-01")

        # Upload tệp giả mạo qua HTTP phải trả 400 + HX-Trigger JSON thuần ASCII để HTMX parse được tiếng Việt
        fake_pdf = SimpleUploadedFile("fake.pdf", b"not-a-pdf-header", content_type="application/pdf")
        r_bad = c_cuong.post(
            f"/nodes/{task.id}/attachments/upload/",
            {"files": [fake_pdf]},
            HTTP_HX_REQUEST="true",
        )
        self.assertEqual(r_bad.status_code, 400)
        import json as _json
        trigger_data = _json.loads(r_bad.headers["HX-Trigger"])
        self.assertEqual(trigger_data["tagToast"]["type"], "error")
        self.assertIn("giả mạo", trigger_data["tagToast"]["message"])

        # Ghi nhật ký batch JSON qua HTTP
        r_batch = c_hang.post(
            "/my-tasks/daily-logs/batch/",
            data=f'{{"entries":[{{"task_id":{task.id},"work_done":"Hoàn thiện 50%","result":"Tốt","issues":"","progress":50}}]}}',
            content_type="application/json",
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(r_batch.status_code, 200)
        self.assertEqual(r_batch.json()["saved_ids"], [task.id])
        task.refresh_from_db()
        self.assertEqual(task.progress, 50)

        # Báo xong -> Trả về thiếu lý do trả 400 -> Trả về có lý do trả 200
        self.assertEqual(
            c_hang.post(f"/nodes/{task.id}/action/submit/", {"note": "Xong"}, HTTP_HX_REQUEST="true").status_code,
            200,
        )
        self.assertEqual(
            c_cuong.post(f"/nodes/{task.id}/action/reject/", {"note": ""}, HTTP_HX_REQUEST="true").status_code,
            400,
        )
        self.assertEqual(
            c_cuong.post(f"/nodes/{task.id}/action/reject/", {"note": "Cần bổ sung phụ lục"}, HTTP_HX_REQUEST="true").status_code,
            200,
        )

        # Kiểm tra render cả 2 tab Chi tiết công việc (Trao đổi & Lịch sử 4 mốc)
        self.assertEqual(c_cuong.get(f"/nodes/{task.id}/detail/?tab=comments").status_code, 200)
        r_hist = c_cuong.get(f"/nodes/{task.id}/detail/?tab=history")
        self.assertEqual(r_hist.status_code, 200)
        self.assertContains(r_hist, "Ngày giao")
        self.assertContains(r_hist, "Bắt đầu thực tế")

        # Lưu báo cáo tuần qua HTTP
        monday, _ = week_bounds_vn(self.today)
        r_wk = c_hang.post(
            "/reports/my-weekly/",
            {
                "week_start": monday.isoformat(),
                "task_name": ["Báo cáo kiểm thử HTTP"],
                "result": ["Đạt 100%"],
                "status": [WeeklyStatus.DONE],
                "issues": [""],
            },
        )
        self.assertEqual(r_wk.status_code, 302)
        self.assertTrue(WeeklyReport.objects.filter(user=self.hang, week_start=monday).exists())

    def test_in_app_notifications_all_7_kinds_navigation_and_security(self):
        da, gd, hm, dv1, _ = self._create_base_tree()

        # 1. ASSIGNED: KhanhNH (T1 -> /tree/), CuongNC (T3 -> /tree/), HangNT (T4 -> /my-tasks/)
        n_proj = Notification.objects.filter(recipient=self.khanh, node=da, kind=NotificationKind.ASSIGNED).first()
        self.assertIsNotNone(n_proj)
        self.assertEqual(n_proj.target_url, f"/tree/?task={da.id}&tab=history")

        n_task = Notification.objects.filter(recipient=self.hang, node=dv1, kind=NotificationKind.ASSIGNED).first()
        self.assertIsNotNone(n_task)
        self.assertEqual(n_task.target_url, f"/my-tasks/?task={dv1.id}&tab=comments")

        # Không tự thông báo cho chính mình (Trưởng phòng tự tạo việc cho mình)
        before_cuong = Notification.objects.filter(recipient=self.cuong).count()
        dv_self = services.create_node(
            self.cuong,
            level=Level.TASK,
            parent=hm,
            code="DV-SELF",
            title="Trưởng phòng tự làm",
            owner=self.cuong,
            start_date=self.today,
            due_date=self.today + timedelta(days=2),
        )
        self.assertEqual(Notification.objects.filter(recipient=self.cuong).count(), before_cuong)

        # Tách rạch ròi Trao đổi vs Lịch sử: bấm Bắt đầu không kèm lời nhắn -> 0 câu sys rác trong Trao đổi, nhưng có mốc trong Lịch sử
        services.start_task(self.hang, dv1)
        self.assertEqual(TaskComment.objects.filter(task=dv1).count(), 0)
        services.post_task_comment(self.hang, dv1, comment_type=CommentType.NOTE, content="Tin chat riêng chỉ ở tab Trao đổi")
        c_hang_chk = Client()
        c_hang_chk.force_login(self.hang)
        r_cmt = c_hang_chk.get(f"/nodes/{dv1.id}/detail/?tab=comments")
        r_his = c_hang_chk.get(f"/nodes/{dv1.id}/detail/?tab=history")
        self.assertContains(r_cmt, "Tin chat riêng chỉ ở tab Trao đổi")
        self.assertNotContains(r_his, "Tin chat riêng chỉ ở tab Trao đổi")
        self.assertContains(r_his, "Đổi trạng thái")

        # 2. BLOCKER + 6. UNBLOCKED + 7. COMMENT
        services.post_task_comment(self.hang, dv1, comment_type=CommentType.BLOCKER, content="Thiếu chứng chỉ")
        n_blk = Notification.objects.filter(recipient=self.cuong, node=dv1, kind=NotificationKind.BLOCKER).first()
        self.assertIsNotNone(n_blk)
        self.assertEqual(n_blk.target_url, f"/team/?task={dv1.id}&tab=comments")

        services.unblock_task(self.cuong, dv1, note="Đã bổ sung chứng chỉ")
        self.assertTrue(Notification.objects.filter(recipient=self.hang, node=dv1, kind=NotificationKind.UNBLOCKED).exists())

        services.post_task_comment(self.cuong, dv1, comment_type=CommentType.NOTE, content="Kiểm tra lại mục 2")
        self.assertTrue(Notification.objects.filter(recipient=self.hang, node=dv1, kind=NotificationKind.COMMENT).exists())

        # 3. SUBMITTED + 5. REJECTED + 4. APPROVED
        services.submit_or_complete_task(self.hang, dv1, note="Báo xong lần 1")
        n_sub = Notification.objects.filter(recipient=self.cuong, node=dv1, kind=NotificationKind.SUBMITTED).first()
        self.assertIsNotNone(n_sub)
        self.assertEqual(n_sub.target_url, f"/team/?task={dv1.id}&tab=comments")

        services.reject_task(self.cuong, dv1, reason="Thiếu chữ ký")
        self.assertTrue(Notification.objects.filter(recipient=self.hang, node=dv1, kind=NotificationKind.REJECTED).exists())

        services.submit_or_complete_task(self.hang, dv1, note="Báo xong lần 2")
        services.approve_task(self.cuong, dv1, note="Đạt")
        n_app = Notification.objects.filter(recipient=self.hang, node=dv1, kind=NotificationKind.APPROVED).first()
        self.assertIsNotNone(n_app)
        self.assertEqual(n_app.target_url, f"/my-tasks/?filter=done&task={dv1.id}&tab=comments")

        # Chống IDOR: LongDN không mở được thông báo của HangNT (404)
        c_long = Client()
        c_long.force_login(self.long_bct)
        self.assertEqual(c_long.get(f"/notifications/{n_app.id}/open/").status_code, 404)

        # Mở thông báo: tự đánh dấu đã đọc + chuyển hướng đúng link chi tiết
        c_hang = Client()
        c_hang.force_login(self.hang)
        self.assertEqual(c_hang.get("/notifications/list/").status_code, 200)
        self.assertEqual(c_hang.get("/notifications/bell/").status_code, 200)
        r_open = c_hang.get(f"/notifications/{n_app.id}/open/")
        self.assertEqual(r_open.status_code, 302)
        self.assertEqual(r_open["Location"], f"/my-tasks/?filter=done&task={dv1.id}&tab=comments")
        n_app.refresh_from_db()
        self.assertTrue(n_app.is_read)

        # Đánh dấu tất cả đã đọc
        r_all = c_hang.post("/notifications/read-all/", HTTP_HX_REQUEST="true")
        self.assertEqual(r_all.status_code, 200)
        self.assertEqual(Notification.objects.filter(recipient=self.hang, is_read=False).count(), 0)

        # Nếu mục công việc bị Lưu trữ (nhân viên không còn quyền xem) -> điều hướng an toàn với ?notice=unavailable
        services.archive_node(self.khanh, gd)
        r_unavail = c_hang.get(f"/notifications/{n_task.id}/open/")
        self.assertEqual(r_unavail.status_code, 302)
        self.assertIn("notice=unavailable", r_unavail["Location"])
        self.assertIsNotNone(dv_self)

    def test_inline_preview_pdf_xlsx_docx_and_permission_guard(self):
        import openpyxl
        from docx import Document

        _, _, _, dv1, _ = self._create_base_tree()

        # Tạo file Excel thật 2 sheet (có chuỗi chứa thẻ script để kiểm tra chống XSS)
        wb = openpyxl.Workbook()
        ws1 = wb.active
        ws1.title = "TongHop"
        ws1.append(["Hạng mục", "Giá trị"])
        ws1.append(["Thép D20", "<script>alert(1)</script>"])
        ws2 = wb.create_sheet("ChiTiet")
        ws2.append(["Ghi chú sheet 2"])
        xlsx_buf = io.BytesIO()
        wb.save(xlsx_buf)
        xlsx_file = SimpleUploadedFile(
            "bang_tinh.xlsx",
            xlsx_buf.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

        # Tạo file Word thật có tiêu đề, đoạn văn & bảng
        doc = Document()
        doc.add_heading("Biên bản nghiệm thu", level=1)
        doc.add_paragraph("Nội dung kiểm tra thực tế tại công trường.")
        tbl = doc.add_table(rows=1, cols=2)
        tbl.cell(0, 0).text = "Cột A"
        tbl.cell(0, 1).text = "Đạt"
        docx_buf = io.BytesIO()
        doc.save(docx_buf)
        docx_file = SimpleUploadedFile(
            "bien_ban.docx",
            docx_buf.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )

        atts = services.add_assignment_attachments(self.cuong, dv1, [_make_valid_pdf("hd.pdf"), xlsx_file, docx_file])
        att_pdf, att_xlsx, att_docx = atts

        # Chống leak: LongDN (phòng BCT) không thể xem trước tệp của dv1 (phòng KTTM) -> 403
        c_long = Client()
        c_long.force_login(self.long_bct)
        self.assertEqual(c_long.get(f"/attachments/{att_xlsx.id}/view/").status_code, 403)
        self.assertEqual(c_long.get(f"/attachments/{att_pdf.id}/view/").status_code, 403)

        # HangNT (người làm dv1) mở tab xem trực tiếp cả PDF, Excel 2 sheet & Word đều thành công
        c_hang = Client()
        c_hang.force_login(self.hang)

        r_pdf = c_hang.get(f"/attachments/{att_pdf.id}/view/")
        self.assertEqual(r_pdf.status_code, 200)
        self.assertTrue(r_pdf["Content-Disposition"].startswith("inline;"))
        r_pdf.close()

        r_x0 = c_hang.get(f"/attachments/{att_xlsx.id}/view/")
        self.assertEqual(r_x0.status_code, 200)
        self.assertContains(r_x0, "Thép D20")
        self.assertContains(r_x0, "&lt;script&gt;alert(1)&lt;/script&gt;")
        self.assertNotContains(r_x0, "<script>alert(1)</script>")

        r_x1 = c_hang.get(f"/attachments/{att_xlsx.id}/view/?sheet=1")
        self.assertEqual(r_x1.status_code, 200)
        self.assertContains(r_x1, "Ghi chú sheet 2")

        r_doc = c_hang.get(f"/attachments/{att_docx.id}/view/")
        self.assertEqual(r_doc.status_code, 200)
        self.assertContains(r_doc, "Biên bản nghiệm thu")
        self.assertContains(r_doc, "Cột A")

    def test_board_assigns_category_and_task_to_dept_head_workflow(self):
        da, gd, hm_kttm, _, _ = self._create_base_tree()

        # 1. HĐQT (DungDN) tạo được Hạng mục (T3) giao thẳng cho Trưởng phòng BCT (ThanhNX) trong Giai đoạn thuộc Dự án
        hm_bct = services.create_node(
            self.board,
            level=Level.CATEGORY,
            parent=gd,
            code="HM-HDQT-BCT",
            title="Hạng mục do HĐQT giao BCT",
            owner=self.thanh,
            department=self.dept_bct,
            start_date=self.today,
            due_date=self.today + timedelta(days=10),
        )
        self.assertEqual(hm_bct.owner_id, self.thanh.id)
        self.assertTrue(
            Notification.objects.filter(recipient=self.thanh, node=hm_bct, kind=NotificationKind.ASSIGNED).exists()
        )

        # 2. HĐQT KHÔNG được tạo Giai đoạn (T2) (vẫn thuộc Điều hành)
        with self.assertRaises(PermissionDenied):
            services.create_node(
                self.board,
                level=Level.PHASE,
                parent=da,
                code="GD-BAD",
                title="Giai đoạn trái quyền",
                start_date=self.today,
                due_date=self.today + timedelta(days=10),
            )

        # 3. HĐQT KHÔNG được giao Đầu việc (T4) vượt cấp xuống nhân viên thường (LongDN)
        with self.assertRaises(services.DomainError):
            services.create_node(
                self.board,
                level=Level.TASK,
                parent=hm_bct,
                code="DV-SKIP",
                title="Giao vượt cấp",
                owner=self.long_bct,
                start_date=self.today,
                due_date=self.today + timedelta(days=5),
            )

        # 4. HĐQT giao Đầu việc (T4) trực tiếp cho Trưởng phòng BCT (ThanhNX) -> hợp lệ!
        dv_board = services.create_node(
            self.board,
            level=Level.TASK,
            parent=hm_bct,
            code="DV-HDQT-01",
            title="Báo cáo mặt bằng tổng thể cho Chủ tịch",
            owner=self.thanh,
            start_date=self.today,
            due_date=self.today + timedelta(days=5),
            priority=Priority.URGENT,
        )
        self.assertTrue(policy.is_board_assigned_task(dv_board))
        self.assertFalse(policy.is_self_managed_task(self.thanh, dv_board))
        self.assertTrue(
            Notification.objects.filter(recipient=self.thanh, node=dv_board, kind=NotificationKind.ASSIGNED).exists()
        )

        # 5. Trưởng phòng làm xong bấm Báo xong -> sang CHỜ DUYỆT (không tự Đã xong!) & báo Chuông cho HĐQT (DungDN)
        services.start_task(self.thanh, dv_board)
        services.submit_or_complete_task(self.thanh, dv_board, note="Em gửi anh Dũng duyệt mặt bằng.")
        dv_board.refresh_from_db()
        self.assertEqual(dv_board.status, Status.PENDING_REVIEW)
        self.assertTrue(
            Notification.objects.filter(recipient=self.board, node=dv_board, kind=NotificationKind.SUBMITTED).exists()
        )

        # Trưởng phòng KHÔNG tự duyệt được việc do HĐQT giao
        with self.assertRaises(PermissionDenied):
            services.approve_task(self.thanh, dv_board)

        # Trên Báo cáo tổng quan của HĐQT hiện rõ "Chờ HĐQT duyệt"
        c_board = Client()
        c_board.force_login(self.board)
        r_ov = c_board.get("/reports/overview/")
        self.assertEqual(r_ov.status_code, 200)
        self.assertContains(r_ov, "Chờ HĐQT duyệt")
        self.assertContains(r_ov, "DV-HDQT-01")

        # 6. HĐQT (DungDN hoặc thành viên HĐQT khác DungDA) Trả về rồi Duyệt hoàn thành
        services.reject_task(self.board, dv_board, reason="Bổ sung cao độ nền")
        dv_board.refresh_from_db()
        self.assertEqual(dv_board.status, Status.IN_PROGRESS)
        self.assertTrue(
            Notification.objects.filter(recipient=self.thanh, node=dv_board, kind=NotificationKind.REJECTED).exists()
        )

        services.submit_or_complete_task(self.thanh, dv_board, note="Đã bổ sung cao độ nền")
        services.approve_task(self.board, dv_board, note="Duyệt đạt yêu cầu")
        dv_board.refresh_from_db()
        self.assertEqual(dv_board.status, Status.DONE)
        self.assertTrue(
            Notification.objects.filter(recipient=self.thanh, node=dv_board, kind=NotificationKind.APPROVED).exists()
        )

        # Kiểm tra form tạo T4 khi đăng nhập HĐQT chỉ liệt kê đúng Trưởng phòng BCT (không có LongDN)
        r_form = c_board.get(f"/nodes/create-form/?mode=plan&level=4&parent_id={hm_bct.id}")
        self.assertEqual(r_form.status_code, 200)
        self.assertContains(r_form, self.thanh.full_name)
        self.assertNotContains(r_form, self.long_bct.full_name)




