/**
 * Quản lý bảng Báo cáo tuần của tôi (Đặc tả 7.5B & Rút gọn A.5):
 * - Thêm/xóa dòng (luôn giữ tối thiểu 1 dòng), đồng bộ giữa bảng PC và thẻ dọc điện thoại.
 * - Phát hiện thay đổi chưa lưu: bật nút Lưu, chặn chuyển tuần và cảnh báo beforeunload.
 */
(function () {
  "use strict";

  const form = document.getElementById("weeklyReportForm");
  if (!form) return;

  let isDirty = false;
  const saveBtn = document.getElementById("btnSaveWeekly");

  function setDirty(flag) {
    isDirty = flag;
    if (saveBtn) saveBtn.disabled = !flag;
  }

  form.addEventListener("input", () => setDirty(true));
  form.addEventListener("change", () => setDirty(true));

  window.addWeeklyRow = function () {
    const tpl = document.getElementById("weeklyRowTemplate");
    const container = document.getElementById("weeklyRowsContainer");
    if (!tpl || !container) return;
    const clone = tpl.content.cloneNode(true);
    container.appendChild(clone);
    updateRowIndexes();
    setDirty(true);
  };

  window.removeWeeklyRow = function (btn) {
    const container = document.getElementById("weeklyRowsContainer");
    if (!container) return;
    const rows = container.querySelectorAll("[data-weekly-row]");
    if (rows.length <= 1) {
      window.tagToast("warning", "Luôn giữ tối thiểu 1 dòng trong bảng báo cáo.");
      return;
    }
    const row = btn.closest("[data-weekly-row]");
    if (row) row.remove();
    updateRowIndexes();
    setDirty(true);
  };

  function updateRowIndexes() {
    const container = document.getElementById("weeklyRowsContainer");
    if (!container) return;
    container.querySelectorAll("[data-weekly-row]").forEach((row, idx) => {
      const label = row.querySelector("[data-row-index]");
      if (label) label.textContent = String(idx + 1);
    });
  }

  // Chặn chuyển tuần nếu đang có thay đổi chưa lưu (Đặc tả 7.5B)
  document.querySelectorAll("[data-week-nav]").forEach((link) => {
    link.addEventListener("click", (e) => {
      if (isDirty) {
        e.preventDefault();
        window.tagToast("warning", "Bạn có thay đổi chưa lưu. Vui lòng bấm 'Lưu báo cáo' trước khi chuyển tuần.");
      }
    });
  });

  document.body.addEventListener("tagWeeklySaved", () => {
    setDirty(false);
  });

  form.addEventListener("submit", () => {
    // Cho phép submit thường không bị beforeunload chặn
    isDirty = false;
  });

  window.addEventListener("beforeunload", (e) => {
    if (isDirty) {
      e.preventDefault();
      e.returnValue = "";
    }
  });
})();
