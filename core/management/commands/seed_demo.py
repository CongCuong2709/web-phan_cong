"""Lệnh seed_demo: Khởi tạo tổ chức thật + dự án mẫu 4 tầng dịch mốc ngày theo hôm nay (Đặc tả 12.1)."""

from datetime import timedelta

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction

from core import services
from core.constants import CommentType, Level, Priority, WeeklyStatus
from core.dates import today_vn, week_bounds_vn
from core.models import Department, User, WorkNode


class Command(BaseCommand):
    help = "Khởi tạo tổ chức TAG kèm dự án mẫu 4 tầng dịch ngày tự động theo ngày hiện tại."

    @transaction.atomic
    def handle(self, *args, **options):
        call_command("seed_clean")

        if WorkNode.objects.filter(code="DA-01", parent__isnull=True).exists():
            self.stdout.write(self.style.WARNING("Dự án mẫu DA-01 đã tồn tại — bỏ qua bước tạo trùng."))
            return

        today = today_vn()
        board = User.objects.get(username__iexact="DungDN")
        khanh = User.objects.get(username__iexact="KhanhNH")
        ha = User.objects.get(username__iexact="HaLT")
        cuong = User.objects.get(username__iexact="CuongNC")
        hang = User.objects.get(username__iexact="HangNT")
        tu = User.objects.get(username__iexact="TuBQ")
        nam = User.objects.get(username__iexact="NamNH")
        nguyet = User.objects.get(username__iexact="NguyetDTA")
        thanh = User.objects.get(username__iexact="ThanhNX")
        long_bct = User.objects.get(username__iexact="LongDN")
        hai_bct = User.objects.get(username__iexact="HaiNS")

        dept_qlda = Department.objects.get(code="QLDA")
        dept_kttm = Department.objects.get(code="KTTM")
        dept_ns = Department.objects.get(code="NS")
        dept_bct = Department.objects.get(code="BCT")

        # T1: Dự án chính
        da1 = services.create_node(
            board,
            level=Level.PROJECT,
            parent=None,
            code="DA-01",
            title="Nhà xưởng Khu Công nghiệp Long Hậu",
            description="Xây lắp phần móng, kết cấu thép và bàn giao vận hành giai đoạn 1.",
            owner=khanh,
            start_date=today - timedelta(days=20),
            due_date=today + timedelta(days=40),
        )

        # T2: Giai đoạn 1 đang triển khai
        gd1 = services.create_node(
            khanh,
            level=Level.PHASE,
            parent=da1,
            code="GD-01",
            title="Thi công phần móng & hạ tầng kỹ thuật",
            description="Triển khai đài móng trục A-D, mua sắm thép bê tông và nhân sự hiện trường.",
            start_date=today - timedelta(days=18),
            due_date=today + timedelta(days=12),
            exec_note="Ưu tiên đổ bê tông đài móng trục A-D trước đợt mưa cuối tuần.",
        )

        # T2: Giai đoạn 2 bắt đầu tháng sau (kiểm thử hiển thị ngoài tháng)
        services.create_node(
            khanh,
            level=Level.PHASE,
            parent=da1,
            code="GD-02",
            title="Lắp dựng khung kết cấu thép & mái",
            description="Gia công và lắp dựng khung kèo thép tiền chế.",
            start_date=today + timedelta(days=15),
            due_date=today + timedelta(days=38),
        )

        # T3: Các hạng mục theo phòng ban
        hm_qlda = services.create_node(
            khanh,
            level=Level.CATEGORY,
            parent=gd1,
            code="HM-QLDA",
            title="Điều phối hồ sơ thiết kế & tiến độ tổng",
            owner=khanh,
            department=dept_qlda,
            start_date=today - timedelta(days=16),
            due_date=today + timedelta(days=8),
        )
        hm_bct = services.create_node(
            khanh,
            level=Level.CATEGORY,
            parent=gd1,
            code="HM-BCT",
            title="Thi công đài móng trục A-D",
            owner=thanh,
            department=dept_bct,
            start_date=today - timedelta(days=15),
            due_date=today + timedelta(days=10),
        )
        hm_kttm = services.create_node(
            khanh,
            level=Level.CATEGORY,
            parent=gd1,
            code="HM-KTTM",
            title="Cung ứng vật tư thép & bê tông thương phẩm",
            owner=cuong,
            department=dept_kttm,
            start_date=today - timedelta(days=17),
            due_date=today + timedelta(days=9),
        )
        hm_ns = services.create_node(
            khanh,
            level=Level.CATEGORY,
            parent=gd1,
            code="HM-NS",
            title="Hồ sơ an toàn lao động & nhân sự công trường",
            owner=nam,
            department=dept_ns,
            start_date=today - timedelta(days=14),
            due_date=today + timedelta(days=6),
        )

        # T4: Đầu việc đa dạng trạng thái thực tế
        dv_qlda = services.create_node(
            khanh,
            level=Level.TASK,
            parent=hm_qlda,
            code="DV-01",
            title="Rà soát bản vẽ shopdrawing đài móng trục A-D",
            description="Kiểm tra thống kê thép và cao độ bulông neo trước khi duyệt thi công.",
            owner=ha,
            start_date=today - timedelta(days=12),
            due_date=today + timedelta(days=2),
            priority=Priority.HIGH,
        )
        services.start_task(ha, dv_qlda, note="Đã nhận bộ bản vẽ từ thiết kế.")
        services.upsert_daily_log(
            ha,
            dv_qlda,
            work_done="Rà soát xong trục A-B, đang kiểm tra chi tiết trục C-D.",
            result="Phát hiện 2 điểm lệch cao độ bulông neo đã báo thiết kế chỉnh.",
            progress=75,
            log_date=today,
        )

        # Đầu việc BCT có vướng mắc (trạng thái vẫn Đang làm — Tình huống biên #5)
        dv_bct1 = services.create_node(
            thanh,
            level=Level.TASK,
            parent=hm_bct,
            code="DV-01",
            title="Nghiệm thu cốt thép đài móng trục A-B",
            description="Phối hợp TVGS nghiệm thu lồng thép trước khi đổ bê tông M300.",
            owner=long_bct,
            start_date=today - timedelta(days=10),
            due_date=today - timedelta(days=2),  # Quá hạn
            priority=Priority.URGENT,
        )
        services.start_task(long_bct, dv_bct1)
        services.upsert_daily_log(
            long_bct,
            dv_bct1,
            work_done="Hoàn thiện buộc thép và kê con kê toàn bộ đài móng trục A-B.",
            progress=65,
            log_date=today,
        )
        services.post_task_comment(
            long_bct,
            dv_bct1,
            comment_type=CommentType.BLOCKER,
            content="Tư vấn giám sát yêu cầu bổ sung chứng chỉ kéo thép lô D20 trước khi ký đổ bê tông.",
        )

        # Đầu việc Trưởng phòng BCT tự làm
        dv_bct2 = services.create_node(
            thanh,
            level=Level.TASK,
            parent=hm_bct,
            code="DV-02",
            title="Chốt lịch xe bơm bê tông M300 đợt 2",
            description="Xác nhận giờ xuất trạm trộn và xe bơm cần dự phòng.",
            owner=thanh,
            start_date=today - timedelta(days=4),
            due_date=today,
            priority=Priority.HIGH,
        )
        services.start_task(thanh, dv_bct2)
        services.upsert_daily_log(
            thanh, dv_bct2, work_done="Đã chốt lịch 06:00 sáng mai với trạm trộn.", progress=80, log_date=today
        )

        # Đầu việc BCT chưa bắt đầu
        services.create_node(
            thanh,
            level=Level.TASK,
            parent=hm_bct,
            code="DV-03",
            title="Kiểm kê vật tư tiêu hao kho công trường tuần này",
            description="Đối chiếu xuất nhập tôn ván khuôn, que hàn, đĩa cắt.",
            owner=hai_bct,
            start_date=today,
            due_date=today + timedelta(days=5),
            priority=Priority.NORMAL,
        )

        # Đầu việc KTTM đang Chờ duyệt dù đã qua hạn (Ngoại lệ công bằng #9)
        dv_kttm1 = services.create_node(
            cuong,
            level=Level.TASK,
            parent=hm_kttm,
            code="DV-01",
            title="Đối chiếu công nợ nhà cung cấp thép đợt 1",
            description="Khớp phiếu cân điện tử với hóa đơn VAT đợt 1.",
            owner=hang,
            start_date=today - timedelta(days=12),
            due_date=today - timedelta(days=3),
            priority=Priority.HIGH,
        )
        services.start_task(hang, dv_kttm1)
        services.submit_or_complete_task(
            hang, dv_kttm1, note="Đã đối chiếu khớp 100% số liệu, gửi anh Cường duyệt."
        )

        # Đầu việc KTTM quá hạn đang làm
        dv_kttm2 = services.create_node(
            cuong,
            level=Level.TASK,
            parent=hm_kttm,
            code="DV-02",
            title="Trình ký phụ lục hợp đồng bê tông thương phẩm",
            description="Cập nhật đơn giá bơm cần và điều khoản thanh toán 15 ngày.",
            owner=tu,
            start_date=today - timedelta(days=9),
            due_date=today - timedelta(days=1),
            priority=Priority.HIGH,
        )
        services.start_task(tu, dv_kttm2)
        services.upsert_daily_log(
            tu, dv_kttm2, work_done="Đã thương thảo xong đơn giá bơm cần, đang hoàn thiện bản in.", progress=50, log_date=today
        )

        # Đầu việc NS đã hoàn tất
        dv_ns1 = services.create_node(
            nam,
            level=Level.TASK,
            parent=hm_ns,
            code="DV-01",
            title="Hoàn thiện hồ sơ huấn luyện an toàn lao động đợt 1",
            description="Thu đủ chứng chỉ ATLĐ và bảo hiểm tai nạn cho tổ đội thi công.",
            owner=nguyet,
            start_date=today - timedelta(days=12),
            due_date=today - timedelta(days=2),
            priority=Priority.NORMAL,
        )
        services.start_task(nguyet, dv_ns1)
        services.submit_or_complete_task(nguyet, dv_ns1, note="Đã hoàn thiện đủ 24 hồ sơ công nhân.")
        services.approve_task(nam, dv_ns1, note="Hồ sơ đầy đủ, đạt yêu cầu.")

        # Báo cáo tuần mẫu cho tuần hiện tại
        monday, _ = week_bounds_vn(today)
        services.save_weekly_report(
            hang,
            week_start=monday,
            items_data=[
                {
                    "task_name": "Đối chiếu công nợ nhà cung cấp thép đợt 1",
                    "result": "Khớp 100% phiếu cân điện tử và hóa đơn VAT, đã gửi chờ duyệt",
                    "status": WeeklyStatus.DONE,
                    "issues": "",
                },
                {
                    "task_name": "Lập kế hoạch dòng tiền thanh toán vật tư đầu tháng tới",
                    "result": "Đã tổng hợp 80% đề nghị thanh toán từ các bộ phận",
                    "status": WeeklyStatus.IN_PROGRESS,
                    "issues": "Chờ BCT chốt khối lượng bê tông đợt 2",
                },
            ],
        )
        services.save_weekly_report(
            thanh,
            week_start=monday,
            items_data=[
                {
                    "task_name": "Điều phối thi công cốt thép đài móng trục A-D",
                    "result": "Hoàn thành trục A-B, trục C-D đạt 60%",
                    "status": WeeklyStatus.BLOCKED,
                    "issues": "Cần phòng KTTM gấp chứng chỉ kéo thép lô D20 để TVGS ký nghiệm thu",
                }
            ],
        )

        self.stdout.write(
            self.style.SUCCESS("Đã khởi tạo đầy đủ dữ liệu mẫu 4 tầng, nhật ký hôm nay và báo cáo tuần!")
        )
