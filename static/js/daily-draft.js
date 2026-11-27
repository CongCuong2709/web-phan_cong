/**
 * Bảo vệ bản nháp Nhật ký hằng ngày trên màn hình Việc của tôi (Đặc tả 7.4 & Rút gọn B.4):
 * - Khóa localStorage theo đúng cặp (userId, todayVN) -> không leak giữa các user hoặc sang ngày hôm sau.
 * - Tự động dọn bản nháp của các ngày cũ khi mở trang.
 * - Không bao giờ điền sẵn chỉ thị giao việc vào ô Mô tả công việc hôm nay.
 * - Cảnh báo beforeunload khi còn nháp chưa lưu; lưu hàng loạt chỉ xóa nháp máy chủ xác nhận thành công.
 */
(function () {
  "use strict";

  const root = document.getElementById("myTasksRoot");
  if (!root) return;

  const USER_ID = root.dataset.userId || "anon";
  const TODAY_VN = root.dataset.todayVn || "";
  const PREFIX = `tag:daily-draft:v1:${USER_ID}:`;
  const STORAGE_KEY = `${PREFIX}${TODAY_VN}`;

  // Dọn bản nháp các ngày cũ của chính người dùng này
  try {
    Object.keys(localStorage).forEach((k) => {
      if (k.startsWith(PREFIX) && k !== STORAGE_KEY) {
        localStorage.removeItem(k);
      }
    });
  } catch {}

  function loadDrafts() {
    try {
      return JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
    } catch {
      return {};
    }
  }

  function saveDrafts(map) {
    try {
      if (!Object.keys(map).length) localStorage.removeItem(STORAGE_KEY);
      else localStorage.setItem(STORAGE_KEY, JSON.stringify(map));
    } catch {}
    updateDraftToolbar(map);
  }

  function updateDraftToolbar(map) {
    const bar = document.getElementById("draftToolbar");
    const countEl = document.getElementById("draftCountText");
    const warnEl = document.getElementById("draftMissingWarn");
    if (!bar) return;

    const entries = Object.values(map);
    const total = entries.length;
    const missingDesc = entries.filter((e) => !(e.work_done || "").trim()).length;

    bar.classList.toggle("hidden", total === 0);
    if (countEl) countEl.textContent = `${total} nhật ký đang soạn chưa lưu`;
    if (warnEl) {
      warnEl.classList.toggle("hidden", missingDesc === 0);
      warnEl.textContent = `(${missingDesc} mục thiếu mô tả)`;
    }
  }

  function hydrateFormsFromDrafts() {
    const map = loadDrafts();
    document.querySelectorAll("[data-daily-form]").forEach((form) => {
      const taskId = form.dataset.taskId;
      const draft = map[taskId];
      if (!draft) return;
      const workEl = form.querySelector('[name="work_done"]');
      const resEl = form.querySelector('[name="result"]');
      const issEl = form.querySelector('[name="issues"]');
      const progEl = form.querySelector('[name="progress"]');
      const progOut = form.querySelector("[data-progress-readout]");
      if (workEl) workEl.value = draft.work_done || "";
      if (resEl) resEl.value = draft.result || "";
      if (issEl) issEl.value = draft.issues || "";
      if (progEl && draft.progress !== undefined) {
        progEl.value = draft.progress;
        if (progOut) progOut.textContent = `${draft.progress}%`;
      }
      // Nếu nháp có kết quả/vướng mắc, mở sẵn phần phụ
      if ((draft.result || "").trim() || (draft.issues || "").trim()) {
        const extras = form.querySelector("[data-log-extras]");
        if (extras) extras.classList.remove("hidden");
      }
      // Tự mở khung nhật ký có nháp đang dở
      const panel = document.getElementById(`logPanel-${taskId}`);
      if (panel) panel.classList.remove("hidden");
    });
    updateDraftToolbar(map);
  }

  function bindFormInputs() {
    document.querySelectorAll("[data-daily-form]").forEach((form) => {
      if (form.dataset.bound === "1") return;
      form.dataset.bound = "1";
      const taskId = form.dataset.taskId;

      const onInput = () => {
        const workDone = form.querySelector('[name="work_done"]')?.value || "";
        const result = form.querySelector('[name="result"]')?.value || "";
        const issues = form.querySelector('[name="issues"]')?.value || "";
        const progress = Number(form.querySelector('[name="progress"]')?.value || 0);
        const progOut = form.querySelector("[data-progress-readout]");
        if (progOut) progOut.textContent = `${progress}%`;

        const map = loadDrafts();
        map[taskId] = { task_id: Number(taskId), work_done: workDone, result, issues, progress };
        saveDrafts(map);
      };

      form.addEventListener("input", onInput);
    });
  }

  window.toggleLogPanel = function (taskId) {
    const panel = document.getElementById(`logPanel-${taskId}`);
    if (panel) panel.classList.toggle("hidden");
  };

  window.toggleLogExtras = function (taskId, btn) {
    const extras = document.getElementById(`logExtras-${taskId}`);
    if (extras) {
      extras.classList.remove("hidden");
      if (btn) btn.classList.add("hidden");
    }
  };

  window.discardAllDrafts = function () {
    if (!window.confirm("Bạn chắc chắn muốn bỏ toàn bộ bản nháp nhật ký hôm nay chưa lưu?")) return;
    saveDrafts({});
    window.location.reload();
  };

  window.saveAllDailyDrafts = async function () {
    const map = loadDrafts();
    const entries = Object.values(map);
    if (!entries.length) return;

    const missing = entries.filter((e) => !(e.work_done || "").trim());
    if (missing.length > 0) {
      window.tagToast("error", `Có ${missing.length} nháp chưa nhập mô tả công việc hôm nay. Vui lòng điền đủ trước khi lưu.`);
      return;
    }

    const btn = document.getElementById("btnSaveAllDrafts");
    if (btn) btn.disabled = true;

    const csrf = document.body.dataset.csrfToken || "";
    try {
      const resp = await fetch("/my-tasks/daily-logs/batch/", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrf,
          "X-Requested-With": "XMLHttpRequest",
        },
        body: JSON.stringify({ entries }),
      });

      if (resp.status === 401) {
        window.tagToast("error", "Phiên đăng nhập đã hết hạn. Nháp vẫn được giữ nguyên — hãy đăng nhập lại ở tab mới rồi bấm lưu lại.");
        return;
      }

      const data = await resp.json();
      const remaining = loadDrafts();
      (data.saved_ids || []).forEach((id) => { delete remaining[String(id)]; });
      saveDrafts(remaining);

      if (data.saved_ids?.length) {
        window.tagToast("success", `Đã lưu thành công ${data.saved_ids.length} nhật ký hôm nay.`);
      }
      if (data.errors?.length) {
        window.tagToast("error", data.errors[0].error || "Một số nhật ký lưu không thành công.");
      }
      if (data.saved_ids?.length && window.htmx) {
        document.body.dispatchEvent(new CustomEvent("tagRefresh"));
      }
    } catch {
      window.tagToast("error", "Mất kết nối khi lưu nhật ký. Bản nháp vẫn được giữ an toàn.");
    } finally {
      if (btn) btn.disabled = false;
    }
  };

  // Xóa nháp của đầu việc đã được máy chủ xác nhận lưu đơn lẻ
  document.body.addEventListener("tagDraftSaved", (e) => {
    const ids = e.detail?.taskIds || [];
    if (!ids.length) return;
    const map = loadDrafts();
    ids.forEach((id) => { delete map[String(id)]; });
    saveDrafts(map);
  });

  // Cảnh báo trình duyệt nếu đóng trang khi vẫn còn nháp chưa lưu (Đặc tả 7.4)
  window.addEventListener("beforeunload", (e) => {
    if (Object.keys(loadDrafts()).length > 0) {
      e.preventDefault();
      e.returnValue = "";
    }
  });

  document.addEventListener("DOMContentLoaded", () => {
    bindFormInputs();
    hydrateFormsFromDrafts();
  });

  document.body.addEventListener("htmx:afterSwap", (e) => {
    if (e.detail?.target?.id === "pageRefreshHost") {
      bindFormInputs();
      hydrateFormsFromDrafts();
    }
  });
})();
