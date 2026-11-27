"""Danh sách cơ cấu nhân sự thật của TAG để nạp qua lệnh seed_clean."""

from core.constants import Role

DEFAULT_ACCOUNTS_PASSWORD = "123456"

# Mỗi phần tử: username, full_name, role, job_title, departments=[(code, is_head), ...]
REAL_ACCOUNTS_ROSTER = [
    {
        "username": "admin",
        "full_name": "Quản trị hệ thống",
        "role": Role.ADMIN,
        "job_title": "",
        "departments": [
            ("HDQT", False),
            ("DH", False),
            ("QLDA", False),
            ("KTTM", False),
            ("NS", False),
            ("BCT", False),
        ],
    },
    {
        "username": "DungDN",
        "full_name": "Đoàn Ngọc Dũng",
        "role": Role.BOARD,
        "job_title": "Thành viên",
        "departments": [("HDQT", False)],
    },
    {
        "username": "DungDA",
        "full_name": "Đỗ Anh Dũng",
        "role": Role.BOARD,
        "job_title": "Thành viên",
        "departments": [("HDQT", False)],
    },
    {
        "username": "KhanhNH",
        "full_name": "Nguyễn Huy Khánh",
        "role": Role.DIRECTOR,
        "job_title": "",
        "departments": [("DH", False), ("QLDA", True)],
    },
    {
        "username": "HaLT",
        "full_name": "Luyện Thanh Hà",
        "role": Role.EMPLOYEE,
        "job_title": "",
        "departments": [("QLDA", False)],
    },
    {
        "username": "HongNN",
        "full_name": "Nguyễn Ngọc Hồng",
        "role": Role.EMPLOYEE,
        "job_title": "",
        "departments": [("QLDA", False)],
    },
    {
        "username": "HungNV",
        "full_name": "Nguyễn Văn Hùng",
        "role": Role.EMPLOYEE,
        "job_title": "",
        "departments": [("QLDA", False)],
    },
    {
        "username": "HangNT",
        "full_name": "Nguyễn Thị Hằng",
        "role": Role.EMPLOYEE,
        "job_title": "Kế toán",
        "departments": [("KTTM", False)],
    },
    {
        "username": "CuongNC",
        "full_name": "Nguyễn Cao Cường",
        "role": Role.EMPLOYEE,
        "job_title": "Thu mua",
        "departments": [("KTTM", True)],
    },
    {
        "username": "TuBQ",
        "full_name": "Bùi Quang Tú",
        "role": Role.EMPLOYEE,
        "job_title": "Thu mua",
        "departments": [("KTTM", False)],
    },
    {
        "username": "NamNH",
        "full_name": "Nguyễn Hoài Nam",
        "role": Role.EMPLOYEE,
        "job_title": "Nhân sự",
        "departments": [("NS", True)],
    },
    {
        "username": "NguyetDTA",
        "full_name": "Đỗ Thị Ánh Nguyệt",
        "role": Role.EMPLOYEE,
        "job_title": "HCNS",
        "departments": [("NS", False)],
    },
    {
        "username": "NhiNT",
        "full_name": "Nguyễn Thảo Nhi",
        "role": Role.EMPLOYEE,
        "job_title": "HCNS",
        "departments": [("NS", False)],
    },
    {
        "username": "ThanhNX",
        "full_name": "Nguyễn Xuân Thành",
        "role": Role.EMPLOYEE,
        "job_title": "Ban chỉ huy",
        "departments": [("BCT", True)],
    },
    {
        "username": "HaiNS",
        "full_name": "Nguyễn Sơn Hải",
        "role": Role.EMPLOYEE,
        "job_title": "Thủ kho",
        "departments": [("BCT", False)],
    },
    {
        "username": "LongDN",
        "full_name": "Đỗ Ngọc Long",
        "role": Role.EMPLOYEE,
        "job_title": "Ban chỉ huy công trường",
        "departments": [("BCT", False)],
    },
    {
        "username": "ThaoNV",
        "full_name": "Nguyễn Văn Thảo",
        "role": Role.EMPLOYEE,
        "job_title": "Ban chỉ huy công trường",
        "departments": [("BCT", False)],
    },
    {
        "username": "NgocVT",
        "full_name": "Vũ Thị Ngọc",
        "role": Role.EMPLOYEE,
        "job_title": "Kế toán",
        "departments": [("BCT", False)],
    },
]
