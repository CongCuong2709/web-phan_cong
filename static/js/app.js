/**
 * JS dùng chung tối giản cho TAG:
 * - Toast 3 sắc thái (Thành công / Cảnh báo / Lỗi)
 * - Mở/đóng <dialog> đồng bộ URL (?task=ID&tab=...) và chặn Esc khi đang gửi dữ liệu
 * - Lưu trạng thái thu gọn/mở rộng Cây theo userId trong localStorage (Quyết định #8)
 * - Tự nén ảnh chụp công trường > 2 MB về JPEG <= 2048px phía trình duyệt (Quyết định #9)
 */
(function () {
  "use strict";

  const USER_ID = document.body.dataset.userId || "anon";

  // 1. Toast xếp hàng 3 sắc thái chuẩn (Đặc tả 10.2)
  window.tagToast = function (type, message) {
    const stack = document.getElementById("toastStack");
    if (!stack || !message) return;
    const alertCls =
      type === "success"
        ? "alert-success"
        : type === "warning"
          ? "alert-warning"
          : "alert-error";
    const el = document.createElement("div");
    el.className = `alert ${alertCls} shadow-lg text-xs py-2.5 px-3.5 max-w-sm flex items-center justify-between gap-2`;
    el.setAttribute("role", "status");
    const span = document.createElement("span");
    span.textContent = message;
    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "btn btn-ghost btn-xs px-1";
    closeBtn.textContent = "✕";
    closeBtn.onclick = () => el.remove();
    el.appendChild(span);
    el.appendChild(closeBtn);
    stack.appendChild(el);
    setTimeout(() => {
      if (el.parentNode) el.remove();
    }, type === "error" ? 6000 : 3800);
  };

  // Lắng nghe sự kiện từ HX-Trigger của máy chủ
  document.body.addEventListener("tagToast", (e) => {
    if (e.detail) window.tagToast(e.detail.type, e.detail.message);
  });

  document.body.addEventListener("tagCloseModal", (e) => {
    const id = typeof e.detail === "string" ? e.detail : e.detail?.value;
    const dlg = document.getElementById(id || "detailDialog");
    if (dlg && dlg.open) {
      dlg.close();
      if (dlg.id === "detailDialog") clearTaskUrlParams();
    }
  });

  document.body.addEventListener("tagRefresh", () => {
    const refreshHost = document.getElementById("pageRefreshHost");
    if (refreshHost && window.htmx) {
      window.htmx.trigger(refreshHost, "tagDoRefresh");
    }
    const bell = document.getElementById("bellPollHost");
    if (bell && window.htmx) {
      window.htmx.trigger(bell, "tagRefreshBell");
    }
  });

  // Lỗi mạng / 401 hết hạn phiên: KHÔNG tự tải lại trang làm mất dữ liệu đang nhập (Đặc tả 11.7)
  document.body.addEventListener("htmx:sendError", () => {
    window.tagToast("error", "Mất kết nối máy chủ. Dữ liệu đang nhập vẫn được giữ nguyên, hãy thử lại khi có mạng.");
  });
  document.body.addEventListener("htmx:responseError", (e) => {
    const status = e.detail?.xhr?.status;
    if (status >= 500) {
      window.tagToast("error", "Máy chủ gặp sự cố xử lý. Thao tác chưa được lưu, vui lòng thử lại.");
    }
  });

  // 2. Quản lý <dialog> và chặn đóng Esc khi đang gửi dữ liệu (Đặc tả 8.1.5 & 10.2)
  let activeRequests = 0;
  document.body.addEventListener("htmx:beforeRequest", () => { activeRequests++; });
  document.body.addEventListener("htmx:afterRequest", () => { activeRequests = Math.max(0, activeRequests - 1); });

  ["createDialog", "detailDialog"].forEach((dlgId) => {
    const dlg = document.getElementById(dlgId);
    if (!dlg) return;
    dlg.addEventListener("cancel", (ev) => {
      if (activeRequests > 0) {
        ev.preventDefault();
        window.tagToast("warning", "Đang gửi dữ liệu lên máy chủ, vui lòng chờ hoàn tất.");
        return;
      }
      if (dlgId === "detailDialog") clearTaskUrlParams();
    });
  });

  function setTaskUrlParams(nodeId, tab) {
    const url = new URL(window.location.href);
    url.searchParams.set("task", String(nodeId));
    if (tab) url.searchParams.set("tab", tab);
    window.history.replaceState({}, "", url.toString());
  }

  function clearTaskUrlParams() {
    const url = new URL(window.location.href);
    if (url.searchParams.has("task") || url.searchParams.has("tab")) {
      url.searchParams.delete("task");
      url.searchParams.delete("tab");
      window.history.replaceState({}, "", url.toString());
    }
  }

  window.openDetailModal = function (nodeId, tab, action) {
    const dlg = document.getElementById("detailDialog");
    const body = document.getElementById("detailDialogBody");
    if (!dlg || !body || !window.htmx) return;
    const qs = new URLSearchParams();
    if (tab) qs.set("tab", tab);
    if (action) qs.set("action", action);
    setTaskUrlParams(nodeId, tab || "comments");
    body.innerHTML = '<div class="p-8 text-center text-xs opacity-70">Đang tải thông tin...</div>';
    if (!dlg.open) dlg.showModal();
    window.htmx.ajax("GET", `/nodes/${nodeId}/detail/?${qs.toString()}`, { target: "#detailDialogBody", swap: "innerHTML" });
  };

  window.closeDetailModal = function () {
    if (activeRequests > 0) return;
    const dlg = document.getElementById("detailDialog");
    if (dlg && dlg.open) dlg.close();
    clearTaskUrlParams();
  };

  window.openCreateModal = function (mode) {
    const dlg = document.getElementById("createDialog");
    const body = document.getElementById("createDialogBody");
    if (!dlg || !body || !window.htmx) return;
    body.innerHTML = '<div class="p-8 text-center text-xs opacity-70">Đang tải biểu mẫu...</div>';
    if (!dlg.open) dlg.showModal();
    const m = mode || "plan";
    window.htmx.ajax("GET", `/nodes/create-form/?mode=${encodeURIComponent(m)}`, { target: "#createDialogBody", swap: "innerHTML" });
  };

  window.closeCreateModal = function () {
    if (activeRequests > 0) return;
    const dlg = document.getElementById("createDialog");
    if (dlg && dlg.open) dlg.close();
  };

  // Tự mở hộp thoại chi tiết nếu đường dẫn chia sẻ có ?task=ID (Đặc tả 10.1) & báo nếu mục từ thông báo không còn khả dụng
  document.addEventListener("DOMContentLoaded", () => {
    const url = new URL(window.location.href);
    const taskId = url.searchParams.get("task");
    const tab = url.searchParams.get("tab") || "comments";
    if (taskId && /^\d+$/.test(taskId)) {
      window.openDetailModal(taskId, tab);
    }
    if (url.searchParams.get("notice") === "unavailable") {
      window.tagToast("warning", "Mục công việc này đã được lưu trữ, đã xóa hoặc không còn trong phạm vi truy cập của bạn.");
      url.searchParams.delete("notice");
      window.history.replaceState({}, "", url.toString());
    }
    applyTreeCollapseState();

    // Đóng hộp thả xuống Chuông khi bấm ra ngoài
    document.addEventListener("click", (ev) => {
      const bell = document.getElementById("bellDropdown");
      if (bell && bell.open && !bell.contains(ev.target)) {
        bell.open = false;
      }
    });

    // Đăng ký Service Worker PWA nếu chạy HTTPS hoặc localhost
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    }
  });

  // 3. Lưu trạng thái thu gọn/mở rộng Cây theo userId trong localStorage (Quyết định #8)
  const TREE_COLLAPSE_KEY = `tag:tree-collapsed:v1:${USER_ID}`;

  function getCollapsedSet() {
    try {
      const raw = localStorage.getItem(TREE_COLLAPSE_KEY);
      return new Set(raw ? JSON.parse(raw) : []);
    } catch {
      return new Set();
    }
  }

  function saveCollapsedSet(set) {
    try {
      localStorage.setItem(TREE_COLLAPSE_KEY, JSON.stringify(Array.from(set)));
    } catch {}
  }

  function applyTreeCollapseState() {
    const rows = document.querySelectorAll("[data-tree-row]");
    if (!rows.length) return;
    const collapsed = getCollapsedSet();
    const hiddenParents = new Set();

    rows.forEach((row) => {
      const id = row.dataset.nodeId;
      const parentId = row.dataset.parentId;
      const projectId = row.dataset.projectId;
      const phaseId = row.dataset.phaseId;
      const isHidden =
        (parentId && (collapsed.has(parentId) || hiddenParents.has(parentId))) ||
        (phaseId && collapsed.has(phaseId)) ||
        (projectId && collapsed.has(projectId));

      row.classList.toggle("hidden", Boolean(isHidden));
      if (isHidden) hiddenParents.add(id);

      const toggleBtn = row.querySelector("[data-collapse-btn]");
      if (toggleBtn) {
        toggleBtn.textContent = collapsed.has(id) ? "▸" : "▾";
      }
    });
  }

  window.toggleTreeNode = function (ev, nodeId) {
    ev.stopPropagation();
    const collapsed = getCollapsedSet();
    const key = String(nodeId);
    if (collapsed.has(key)) collapsed.delete(key);
    else collapsed.add(key);
    saveCollapsedSet(collapsed);
    applyTreeCollapseState();
  };

  window.toggleCollapseAllT34 = function () {
    const collapsed = getCollapsedSet();
    const t2Rows = Array.from(document.querySelectorAll('[data-tree-row][data-level="2"]'));
    const allCollapsed = t2Rows.length > 0 && t2Rows.every((r) => collapsed.has(r.dataset.nodeId));
    if (allCollapsed) {
      collapsed.clear();
    } else {
      t2Rows.forEach((r) => collapsed.add(r.dataset.nodeId));
    }
    saveCollapsedSet(collapsed);
    applyTreeCollapseState();
  };

  document.body.addEventListener("htmx:afterSwap", (e) => {
    if (e.detail?.target?.id === "pageRefreshHost") {
      applyTreeCollapseState();
    }
  });

  // 4. Tự nén ảnh chụp công trường > 2 MB sang JPEG <= 2048px (giữ nguyên PDF/Office — Quyết định #9)
  const MAX_RAW_IMAGE_BYTES = 2 * 1024 * 1024;
  const MAX_IMAGE_DIM = 2048;

  async function compressImageIfNeeded(file) {
    if (!file || !file.type || !file.type.startsWith("image/")) return file;
    if (file.type === "image/gif" || file.size <= MAX_RAW_IMAGE_BYTES) return file;
    try {
      const bitmap = await createImageBitmap(file);
      let { width, height } = bitmap;
      if (width > MAX_IMAGE_DIM || height > MAX_IMAGE_DIM) {
        const ratio = Math.min(MAX_IMAGE_DIM / width, MAX_IMAGE_DIM / height);
        width = Math.round(width * ratio);
        height = Math.round(height * ratio);
      }
      const canvas = document.createElement("canvas");
      canvas.width = width;
      canvas.height = height;
      const ctx = canvas.getContext("2d");
      ctx.drawImage(bitmap, 0, 0, width, height);
      bitmap.close();
      const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.84));
      if (!blob || blob.size >= file.size) return file;
      const baseName = file.name.replace(/\.[^.]+$/, "");
      return new File([blob], `${baseName}.jpg`, { type: "image/jpeg", lastModified: Date.now() });
    } catch {
      return file;
    }
  }

  document.addEventListener("change", async (e) => {
    const input = e.target;
    if (!input || input.tagName !== "INPUT" || input.type !== "file" || !input.dataset.compressPhotos) return;
    if (!input.files || !input.files.length) return;
    const dt = new DataTransfer();
    let compressedAny = false;
    for (const f of Array.from(input.files)) {
      const out = await compressImageIfNeeded(f);
      if (out !== f) compressedAny = true;
      dt.items.add(out);
    }
    if (compressedAny) {
      input.files = dt.files;
      window.tagToast("success", "Đã nén nhẹ ảnh chụp công trường để tải nhanh hơn.");
    }
  });
})();
