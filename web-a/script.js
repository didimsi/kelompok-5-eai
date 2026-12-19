
const API_URL = "http://localhost:8001";

let currentUser = null;
let assets = [];
let loans = [];

const $ = (id) => document.getElementById(id);

const statusLabels = {
    pending: "Menunggu",
    approved: "Disetujui",
    rejected: "Ditolak",
    cancelled: "Dibatalkan",
    handed_over: "Diserahkan"
};


// ===============================
// API REQUEST
// ===============================

async function api(endpoint, options = {}) {
    const token = sessionStorage.getItem("lab_token");

    const headers = {
        "Content-Type": "application/json",
        ...options.headers
    };

    if (token) {
        headers.Authorization = `Bearer ${token}`;
    }

    const response = await fetch(API_URL + endpoint, {
        ...options,
        headers
    });

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
        if (response.status === 401 && token) {
            sessionStorage.removeItem("lab_token");

            if (!$("loginForm")) {
                window.location.href = "index.html";
            }
        }

        throw new Error(
            typeof data.detail === "string"
                ? data.detail
                : `Request gagal (${response.status})`
        );
    }

    return data;
}


// ===============================
// HELPER
// ===============================

function setText(id, value) {
    if ($(id)) {
        $(id).textContent = value;
    }
}


function showMessage(id, message, success = true) {
    const element = $(id);

    if (element) {
        element.textContent = message;
        element.style.color = success
            ? "#16a34a"
            : "#dc2626";
    }
}


function formatDate(value) {
    if (!value) return "-";

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) return "-";

    return date.toLocaleString("id-ID");
}


function makeCell(row, value) {
    const cell = row.insertCell();
    cell.textContent = value ?? "-";
    return cell;
}


function tableMessage(table, message, columns = 7) {
    table.replaceChildren();

    const row = table.insertRow();
    const cell = row.insertCell();

    cell.colSpan = columns;
    cell.textContent = message;
}


function statusBadge(status) {
    const badge = document.createElement("span");

    badge.className = "status";

    if (statusLabels[status]) {
        badge.classList.add(`status-${status}`);
    }

    badge.textContent = statusLabels[status] || status;

    return badge;
}


function assetName(assetId) {
    const asset = assets.find(
        item => item.id === Number(assetId)
    );

    return asset ? asset.name : `Alat #${assetId}`;
}


// ===============================
// LOGIN
// ===============================

function setupLogin() {
    const form = $("loginForm");

    form.addEventListener("submit", async (event) => {
        event.preventDefault();

        const button = form.querySelector(
            'button[type="submit"]'
        );

        const studentId = $("studentId").value.trim();
        const password = $("password").value;

        button.disabled = true;
        button.textContent = "Memproses...";

        try {
            const result = await api("/auth/login", {
                method: "POST",
                body: JSON.stringify({
                    student_id: studentId,
                    password: password
                })
            });

            sessionStorage.setItem(
                "lab_token",
                result.access_token
            );

            window.location.href = "dashboard.html";

        } catch (error) {
            showMessage(
                "loginMessage",
                error.message,
                false
            );

        } finally {
            button.disabled = false;
            button.textContent = "Masuk";
        }
    });
}


// ===============================
// CEK SESSION
// ===============================

async function checkSession() {
    const token = sessionStorage.getItem("lab_token");

    if (!token) {
        window.location.href = "index.html";
        return false;
    }

    try {
        currentUser = await api("/auth/me");

        setText("userName", currentUser.student_name);
        setText("userNim", currentUser.student_id);

        if ($("studentId")) {
            $("studentId").value = currentUser.student_id;
            $("studentId").readOnly = true;
        }

        if ($("studentName")) {
            $("studentName").value = currentUser.student_name;
            $("studentName").readOnly = true;
        }

        return true;

    } catch (error) {
        sessionStorage.removeItem("lab_token");
        window.location.href = "index.html";
        return false;
    }
}


// ===============================
// LOGOUT
// ===============================

function setupLogout() {
    if (!$("logoutBtn")) return;

    $("logoutBtn").addEventListener("click", async () => {
        try {
            await api("/auth/logout", {
                method: "POST"
            });
        } catch (error) {
            console.error(error);
        }

        sessionStorage.removeItem("lab_token");
        window.location.href = "index.html";
    });
}


// ===============================
// DATA INVENTARIS
// ===============================

async function loadAssets(render = false) {
    assets = await api("/assets");

    if (render) {
        renderAssets();
        populateAssetSelect();
    }

    setText("totalAssets", assets.length);

    const totalStock = assets.reduce(
        (total, asset) =>
            total + Number(asset.available_stock || 0),
        0
    );

    setText("availableStock", totalStock);
}


function renderAssets() {
    const table = $("assetTable");

    if (!table) return;

    const search = (
        $("searchAsset")?.value || ""
    ).toLowerCase();

    const filtered = assets.filter(asset => {
        return [
            asset.name,
            asset.asset_code,
            asset.category
        ].some(value =>
            String(value || "")
                .toLowerCase()
                .includes(search)
        );
    });

    table.replaceChildren();

    if (!filtered.length) {
        tableMessage(table, "Alat tidak ditemukan.");
        return;
    }

    filtered.forEach(asset => {
        const row = table.insertRow();

        makeCell(row, asset.asset_code);
        makeCell(row, asset.name);
        makeCell(row, asset.category);
        makeCell(row, asset.available_stock);
        makeCell(row, asset.condition);
        makeCell(row, asset.location);

        const actionCell = row.insertCell();
        const button = document.createElement("button");

        button.className = "btn-small";
        button.textContent = "Pinjam";
        button.disabled = asset.available_stock <= 0;

        button.addEventListener("click", () => {
            $("assetId").value = asset.id;

            $("quantity").max = asset.available_stock;
            $("quantity").value = 1;

            $("loanSection").scrollIntoView({
                behavior: "smooth"
            });
        });

        actionCell.appendChild(button);
    });
}


function populateAssetSelect() {
    const select = $("assetId");

    if (!select) return;

    const selected = select.value;

    select.replaceChildren(
        new Option("Pilih alat laboratorium", "")
    );

    assets.forEach(asset => {
        const option = new Option(
            `${asset.name} (Stok: ${asset.available_stock})`,
            asset.id
        );

        option.disabled = asset.available_stock <= 0;
        select.appendChild(option);
    });

    select.value = selected;

    const selectedAsset = assets.find(
        asset => asset.id === Number(select.value)
    );

    if (selectedAsset) {
        $("quantity").max = selectedAsset.available_stock;
    } else {
        $("quantity").removeAttribute("max");
    }
}


// ===============================
// PENGAJUAN PEMINJAMAN
// ===============================

function setupLoanForm() {
    const form = $("loanForm");

    if (!form) return;

    $("assetId").addEventListener("change", () => {
        const asset = assets.find(
            item => item.id === Number($("assetId").value)
        );

        if (asset) {
            $("quantity").max = asset.available_stock;
        } else {
            $("quantity").removeAttribute("max");
        }

        $("quantity").value = 1;
    });

    form.addEventListener("submit", async (event) => {
        event.preventDefault();

        const button = form.querySelector(
            'button[type="submit"]'
        );

        const assetId = Number($("assetId").value);
        const quantity = Number($("quantity").value);

        const selectedAsset = assets.find(
            item => item.id === assetId
        );

        if (!selectedAsset || quantity < 1 ||
            quantity > selectedAsset.available_stock) {

            showMessage(
                "loanMessage",
                "Jumlah peminjaman melebihi stok tersedia.",
                false
            );

            return;
        }

        button.disabled = true;

        try {
            const result = await api("/loans", {
                method: "POST",

                body: JSON.stringify({
                    student_id: currentUser.student_id,
                    student_name: currentUser.student_name,
                    asset_id: assetId,
                    quantity: quantity,
                    purpose: $("purpose").value.trim()
                })
            });

            showMessage(
                "loanMessage",
                `Pengajuan #${result.id} berhasil dibuat.`
            );

            $("assetId").value = "";
            $("quantity").value = 1;
            $("quantity").removeAttribute("max");
            $("purpose").value = "";

            await loadLoans();

        } catch (error) {
            showMessage(
                "loanMessage",
                error.message,
                false
            );

        } finally {
            button.disabled = false;
        }
    });
}


// ===============================
// DATA PEMINJAMAN
// ===============================

async function loadLoans() {
    const data = await api("/loans");

    loans = data.filter(loan =>
        String(loan.student_id) ===
        String(currentUser.student_id)
    );

    setText("totalLoans", loans.length);

    setText(
        "pendingLoans",
        loans.filter(loan => loan.status === "pending").length
    );

    setText(
        "approvedLoans",
        loans.filter(loan => loan.status === "approved").length
    );

    renderLoans();
}


function renderLoans() {
    const table = $("loanTable");

    if (!table) return;

    const filter = $("statusFilter")?.value || "all";

    const filtered = loans.filter(loan =>
        filter === "all" || loan.status === filter
    );

    table.replaceChildren();

    if (!filtered.length) {
        tableMessage(table, "Belum ada data peminjaman.");
        return;
    }

    filtered.forEach(loan => {
        const row = table.insertRow();

        makeCell(row, `#${loan.id}`);
        makeCell(row, assetName(loan.asset_id));
        makeCell(row, loan.quantity);
        makeCell(row, loan.purpose);
        makeCell(row, formatDate(loan.created_at));

        const statusCell = row.insertCell();
        statusCell.appendChild(statusBadge(loan.status));

        const actionCell = row.insertCell();
        const link = document.createElement("a");

        link.className = "btn-small";
        link.href = `detail.html?id=${loan.id}`;
        link.textContent = "Detail";

        actionCell.appendChild(link);
    });
}


// ===============================
// DETAIL PEMINJAMAN
// ===============================

async function loadLoanDetail() {
    const params = new URLSearchParams(
        window.location.search
    );

    const id = Number(params.get("id"));

    if (!Number.isInteger(id) || id < 1) {
        throw new Error("ID peminjaman tidak valid.");
    }

    const loan = await api(`/loans/${id}`);

    if (
        String(loan.student_id) !==
        String(currentUser.student_id)
    ) {
        throw new Error("Peminjaman tidak ditemukan.");
    }

    const detail = $("loanDetail");

    detail.replaceChildren();

    const fields = [
        ["ID Peminjaman", `#${loan.id}`],
        ["NIM", loan.student_id],
        ["Nama Mahasiswa", loan.student_name],
        ["Nama Alat", assetName(loan.asset_id)],
        ["Jumlah", loan.quantity],
        ["Tujuan Peminjaman", loan.purpose],
        ["Tanggal Pengajuan", formatDate(loan.created_at)],
        ["Status", statusLabels[loan.status] || loan.status]
    ];

    fields.forEach(([label, value]) => {
        const item = document.createElement("div");
        item.className = "detail-item";

        const title = document.createElement("label");
        title.textContent = label;

        const text = document.createElement("p");
        text.textContent = value ?? "-";

        item.append(title, text);
        detail.appendChild(item);
    });

    $("detailStatus").replaceChildren(
        statusBadge(loan.status)
    );

    const cancelButton = $("cancelLoanBtn");

    cancelButton.hidden = ![
        "pending",
        "approved"
    ].includes(loan.status);

    cancelButton.onclick = async () => {
        const confirmation = confirm(
            "Apakah kamu yakin ingin membatalkan peminjaman?"
        );

        if (!confirmation) return;

        cancelButton.disabled = true;

        try {
            const result = await api(
                `/loans/${id}/cancel`,
                { method: "PUT" }
            );

            showMessage(
                "detailMessage",
                result.message
            );

            await loadLoanDetail();

        } catch (error) {
            showMessage(
                "detailMessage",
                error.message,
                false
            );

        } finally {
            cancelButton.disabled = false;
        }
    };
}


// ===============================
// AUTO REFRESH
// ===============================

function startPolling(task) {
    let running = false;

    async function refresh() {
        if (running) return;

        running = true;

        try {
            await task();
        } catch (error) {
            console.error(error);
        } finally {
            running = false;
        }
    }

    setInterval(refresh, 5000);
}


// ===============================
// INISIALISASI HALAMAN
// ===============================

document.addEventListener("DOMContentLoaded", async () => {

    if ($("loginForm")) {
        setupLogin();
        return;
    }

    const loggedIn = await checkSession();

    if (!loggedIn) return;

    setupLogout();

    // DASHBOARD
    if ($("assetTable")) {
        $("searchAsset").addEventListener(
            "input",
            renderAssets
        );

        setupLoanForm();

        const refreshDashboard = async () => {
            await loadAssets(true);
            await loadLoans();
        };

        try {
            await refreshDashboard();
        } catch (error) {
            tableMessage(
                $("assetTable"),
                error.message
            );
        }

        startPolling(refreshDashboard);
    }

    // HALAMAN RIWAYAT
    if ($("loanTable")) {
        $("statusFilter").addEventListener(
            "change",
            renderLoans
        );

        try {
            await loadAssets().catch(console.error);
            await loadLoans();
        } catch (error) {
            tableMessage(
                $("loanTable"),
                error.message
            );
        }

        startPolling(loadLoans);
    }

    // HALAMAN DETAIL
    if ($("loanDetail")) {
        try {
            await loadAssets().catch(console.error);
            await loadLoanDetail();

            startPolling(loadLoanDetail);

        } catch (error) {
            $("loanDetail").textContent = error.message;
        }
    }
});
