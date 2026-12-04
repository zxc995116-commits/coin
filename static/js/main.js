document.addEventListener("DOMContentLoaded", () => {
    setupUploadForm();
    setupRecordDeleteModal();
    setupDetectionRemoval();
});

function setupUploadForm() {
    const form = document.getElementById("uploadForm");
    if (!form) return;

    const input = document.getElementById("imageInput");
    const zone = document.getElementById("uploadZone");
    const preview = document.getElementById("imagePreview");
    const fileName = document.getElementById("fileName");
    const clearButton = document.getElementById("clearImage");
    const errorBox = document.getElementById("uploadError");
    const submitButton = document.getElementById("submitBtn");

    const maxSize = 10 * 1024 * 1024;
    const allowedTypes = ["image/jpeg", "image/png"];
    const allowedExtension = /\.(jpe?g|png)$/i;
    let previewUrl = null;

    function showError(message) {
        errorBox.textContent = message;
        errorBox.classList.remove("d-none");
        if (submitButton) submitButton.disabled = true;
    }

    function clearError() {
        errorBox.textContent = "";
        errorBox.classList.add("d-none");
        if (submitButton) submitButton.disabled = false;
    }

    function releasePreview() {
        if (previewUrl) {
            URL.revokeObjectURL(previewUrl);
            previewUrl = null;
        }
    }

    function resetPreview() {
        releasePreview();
        preview.src = "";
        preview.classList.add("d-none");
        clearButton.classList.add("d-none");
        fileName.textContent = "尚未選擇檔案";
    }

    function formatSize(bytes) {
        if (bytes < 1024) return bytes + " B";
        if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
        return (bytes / (1024 * 1024)).toFixed(2) + " MB";
    }

    function handleFile(file) {
        clearError();
        releasePreview();

        if (!file) {
            resetPreview();
            return;
        }

        const typeOk = !file.type || allowedTypes.includes(file.type);
        if (!allowedExtension.test(file.name) || !typeOk) {
            resetPreview();
            showError("僅支援 JPG、JPEG、PNG 格式的圖片。");
            return;
        }

        if (file.size === 0) {
            resetPreview();
            showError("檔案內容是空的，請重新選擇。");
            return;
        }

        if (file.size > maxSize) {
            resetPreview();
            showError("圖片檔案過大，上限為 10 MB。");
            return;
        }

        fileName.textContent = `${file.name}（${formatSize(file.size)}）`;
        previewUrl = URL.createObjectURL(file);
        preview.src = previewUrl;
        preview.classList.remove("d-none");
        clearButton.classList.remove("d-none");
    }

    input.addEventListener("change", (event) => {
        handleFile(event.target.files[0]);
    });

    zone.addEventListener("click", (event) => {
        const isInteractive = event.target.closest("input, button, a");
        if (!isInteractive) input.click();
    });

    zone.addEventListener("dragover", (event) => {
        event.preventDefault();
        zone.classList.add("drag-over");
    });

    zone.addEventListener("dragleave", () => {
        zone.classList.remove("drag-over");
    });

    zone.addEventListener("drop", (event) => {
        event.preventDefault();
        zone.classList.remove("drag-over");
        const file = event.dataTransfer.files[0];
        if (!file) return;

        input.files = event.dataTransfer.files;
        handleFile(file);
    });

    clearButton.addEventListener("click", (event) => {
        event.stopPropagation();
        input.value = "";
        resetPreview();
        clearError();
        input.click();
    });

    form.addEventListener("submit", (event) => {
        if (!input.files || input.files.length === 0) {
            event.preventDefault();
            showError("請先選擇一張硬幣圖片。");
            return;
        }

        if (!errorBox.classList.contains("d-none")) {
            event.preventDefault();
        }
    });
}

function setupRecordDeleteModal() {
    const modalElement = document.getElementById("deleteRecordModal");
    if (!modalElement) return;

    const modal = bootstrap.Modal.getOrCreateInstance(modalElement);
    const confirmForm = document.getElementById("deleteRecordForm");
    const nameElement = document.getElementById("deleteRecordName");
    const summaryElement = document.getElementById("deleteRecordSummary");

    document.querySelectorAll(".open-delete-modal").forEach((button) => {
        button.addEventListener("click", () => {
            const sourceAction = button.dataset.deleteAction;
            if (!sourceAction) return;
            confirmForm.action = sourceAction;
            nameElement.textContent = `紀錄 #${button.dataset.recordId || ""}`;
            summaryElement.textContent = button.dataset.recordSummary || "";
            modal.show();
        });
    });
}

function setupDetectionRemoval() {
    const form = document.getElementById("detectionCorrectionForm");
    if (!form) return;

    const checks = Array.from(form.querySelectorAll(".row-remove-check"));
    if (checks.length === 0) return;

    const summary = document.getElementById("removeSummary");
    const countElement = document.getElementById("removeCount");
    const undoAllButton = document.getElementById("undoAllRemovals");

    function updateRow(check) {
        const row = check.closest("tr");
        const label = form.querySelector(`label[for="${check.id}"]`);
        const select = row ? row.querySelector("select") : null;
        if (row) row.classList.toggle("is-removing", check.checked);
        if (select) select.disabled = check.checked;

        if (label) {
            const icon = label.querySelector("i");
            const text = label.querySelector("span");
            if (icon) icon.className = check.checked ? "bi bi-arrow-counterclockwise me-1" : "bi bi-trash me-1";
            if (text) text.textContent = check.checked ? "復原" : "移除";
            label.classList.toggle("btn-outline-danger", !check.checked);
            label.classList.toggle("btn-outline-secondary", check.checked);
            label.setAttribute("aria-label", check.checked ? "取消移除這枚硬幣" : "移除這枚硬幣");
        }
    }

    function updateSummary() {
        const count = checks.filter((check) => check.checked).length;
        checks.forEach(updateRow);
        if (summary) {
            summary.classList.toggle("d-none", count === 0);
            summary.classList.toggle("d-flex", count > 0);
        }
        if (countElement) countElement.textContent = String(count);
    }

    checks.forEach((check) => check.addEventListener("change", updateSummary));
    if (undoAllButton) {
        undoAllButton.addEventListener("click", () => {
            checks.forEach((check) => {
                check.checked = false;
            });
            updateSummary();
        });
    }
    updateSummary();
}
