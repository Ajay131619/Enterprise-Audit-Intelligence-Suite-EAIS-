const API = "http://localhost:5000/api";

let auditResult = null;
let currentFilter = "all";
let currentPage = 1;
const rowsPerPage = 10;

const $ = id => document.getElementById(id);

document.querySelectorAll(".nav-item").forEach(btn => {
    btn.addEventListener("click", () => showPage(btn.dataset.page));
});

function showPage(page) {
    document.querySelectorAll(".page").forEach(p => p.classList.remove("active-page"));
    document.querySelectorAll(".nav-item").forEach(n => n.classList.remove("active"));

    const nav = document.querySelector(`[data-page="${page}"]`);
    if (nav) nav.classList.add("active");

    if (page === "dashboard") {
        $("dashboardPage").classList.add("active-page");
        $("pageTitle").textContent = "Dashboard";
    } else if (page === "audit") {
        $("auditPage").classList.add("active-page");
        $("pageTitle").textContent = "Rate & Ledger Audit";
    } else if (page === "rates") {
        $("ratesPage").classList.add("active-page");
        $("pageTitle").textContent = "Gold & Silver Rates";
        loadRates();
    } else {
        $("otherPage").classList.add("active-page");
        $("otherTitle").textContent = page.charAt(0).toUpperCase() + page.slice(1) + " Audit";
        $("pageTitle").textContent = $("otherTitle").textContent;
    }
}

$("fileInput").addEventListener("change", e => {
    const file = e.target.files[0];
    if (file) $("selectedFile").textContent = `✓ ${file.name} selected`;
});

$("dropZone").addEventListener("dragover", e => {
    e.preventDefault();
    $("dropZone").classList.add("dragging");
});

$("dropZone").addEventListener("dragleave", () => $("dropZone").classList.remove("dragging"));

$("dropZone").addEventListener("drop", e => {
    e.preventDefault();
    $("dropZone").classList.remove("dragging");
    const file = e.dataTransfer.files[0];
    if (file) {
        $("selectedFile").textContent = `✓ ${file.name} selected`;
        const dt = new DataTransfer();
        dt.items.add(file);
        $("fileInput").files = dt.files;
    }
});

async function runValidation() {
    const file = $("fileInput").files[0];

    if (!file) {
        $("status").textContent = "Please select an Excel or CSV file first.";
        $("status").style.color = "#e5484d";
        return;
    }

    $("loadingPanel").classList.add("show");
    $("results").classList.add("hidden");

    let progress = 0;
    const progressTimer = setInterval(() => {
        progress = Math.min(progress + 8, 90);
        $("progressBar").style.width = progress + "%";
        $("progressPercent").textContent = progress + "%";
    }, 150);

    const form = new FormData();
    form.append("file", file);

    try {
        $("loadingText").textContent = "Uploading transaction data...";
        const response = await fetch(`${API}/audit/validate`, {
            method: "POST",
            body: form
        });

        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "Audit failed.");

        clearInterval(progressTimer);
        $("progressBar").style.width = "100%";
        $("progressPercent").textContent = "100%";
        $("loadingText").textContent = "Audit completed successfully ✓";

        auditResult = data;

        setTimeout(() => {
            $("loadingPanel").classList.remove("show");
            renderResult();
        }, 500);

    } catch (error) {
        clearInterval(progressTimer);
        $("loadingPanel").classList.remove("show");
        $("status").textContent = `Error: ${error.message}`;
        $("status").style.color = "#e5484d";
    }
}

async function loadLatest() {
    try {
        const response = await fetch(`${API}/audit/latest`);
        const data = await response.json();

        if (!response.ok) throw new Error(data.error || "No saved result.");

        auditResult = data;
        renderResult();
        $("status").textContent = "✓ Latest audit result restored.";
        $("status").style.color = "#0d8754";
    } catch (error) {
        $("status").textContent = error.message;
        $("status").style.color = "#e5484d";
    }
}

function renderResult() {
    const s = auditResult.summary;

    $("auditId").textContent = auditResult.auditId;
    $("productAverage").textContent = s.productAverageRates.toLocaleString();
    $("totalRows").textContent = s.totalRows.toLocaleString();
    $("errorRows").textContent = s.errorRows.toLocaleString();
    $("ledgerMismatch").textContent = s.salesLedgerMismatch.toLocaleString();
    $("rangeDeviations").textContent = s.rangeDeviations.toLocaleString();
    $("invalidUom").textContent = s.invalidUom.toLocaleString();
    $("compliance").textContent = `${s.compliance}%`;
    $("compliance2").textContent = `${s.compliance}%`;
    $("lastRun").textContent = `● ${new Date().toLocaleString()}`;

    $("results").classList.remove("hidden");
    currentFilter = "all";
    currentPage = 1;
    renderTable();
}

function getFilteredRows() {
    const query = $("searchInput").value.toLowerCase().trim();

    return (auditResult?.records || []).filter(row => {
        const types = String(row.type || "").split(",");
        const message = String(row.message || "");

        const filterMatch =
            currentFilter === "all" ||
            (currentFilter === "error" && message.trim() !== "") ||
            types.includes(currentFilter);

        const text = Object.values(row).join(" ").toLowerCase();
        return filterMatch && text.includes(query);
    });
}

function renderTable() {
    const rows = getFilteredRows();
    const start = (currentPage - 1) * rowsPerPage;
    const visible = rows.slice(start, start + rowsPerPage);

    $("exceptionTable").innerHTML = visible.map(row => `
        <tr>
            <td>${escapeHtml(row.sno)}</td>
            <td>${escapeHtml(row.date)}</td>
            <td>${escapeHtml(row.voucher)}</td>
            <td>${escapeHtml(row.party)}</td>
            <td>${escapeHtml(row.account)}</td>
            <td>${escapeHtml(row.product)}</td>
            <td>${escapeHtml(row.uom)}</td>
            <td>${escapeHtml(row.qty)}</td>
            <td>${escapeHtml(row.rate)}</td>
            <td>${escapeHtml(row.pan || "—")}</td>
            <td class="message">${escapeHtml(row.message)}</td>
        </tr>
    `).join("");

    const total = rows.length;
    const startShown = total ? start + 1 : 0;
    const endShown = Math.min(start + rowsPerPage, total);

    $("recordCount").textContent =
        `Showing ${currentFilter === "all" ? "all rows" : currentFilter} — ${total.toLocaleString()} records found`;

    $("paginationInfo").textContent =
        `Showing ${startShown}–${endShown} of ${total.toLocaleString()}`;
}

$("searchInput").addEventListener("input", () => {
    currentPage = 1;
    renderTable();
});

function setFilter(filter, button) {
    currentFilter = filter;
    currentPage = 1;

    document.querySelectorAll(".filter-btn").forEach(b => b.classList.remove("active"));
    if (button) button.classList.add("active");

    renderTable();
}

function nextPage() {
    const totalPages = Math.ceil(getFilteredRows().length / rowsPerPage);
    if (currentPage < totalPages) {
        currentPage++;
        renderTable();
    }
}

function previousPage() {
    if (currentPage > 1) {
        currentPage--;
        renderTable();
    }
}

async function loadRates() {
    try {
        const response = await fetch(`${API}/rates`);
        const rates = await response.json();

        $("ratesTable").innerHTML = rates.map((r, i) => `
            <tr data-index="${i}">
                <td>${escapeHtml(r.product)}</td>
                <td><input class="min-rate" type="number" value="${r.minRate}"></td>
                <td><input class="max-rate" type="number" value="${r.maxRate}"></td>
            </tr>
        `).join("");
    } catch (error) {
        $("ratesTable").innerHTML = `<tr><td colspan="3">Backend unavailable. Start Flask first.</td></tr>`;
    }
}

async function saveRates() {
    const rows = [...document.querySelectorAll("#ratesTable tr")];

    const rates = rows.map(row => ({
        product: row.children[0].textContent.trim(),
        minRate: Number(row.querySelector(".min-rate").value),
        maxRate: Number(row.querySelector(".max-rate").value)
    }));

    const response = await fetch(`${API}/rates`, {
        method: "PUT",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(rates)
    });

    const data = await response.json();

    if (!response.ok) {
        alert(data.error || "Unable to save rates.");
        return;
    }

    alert("Rates saved successfully.");
}

function downloadFile(endpoint) {
    window.open(`${API}${endpoint}`, "_blank");
}

function escapeHtml(value) {
    return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}
