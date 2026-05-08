/** @odoo-module **/
import { patch } from "@web/core/utils/patch";
import { SelectionField } from "@web/views/fields/selection/selection_field";
import { IntegerField } from "@web/views/fields/integer/integer_field";
import { useInputField } from "@web/views/fields/input_field_hook";
import { ListRenderer } from "@web/views/list/list_renderer";
import { ListController } from "@web/views/list/list_controller";
import { useService } from "@web/core/utils/hooks"; // <-- ĐÃ UNCOMMENT VÀ THÊM DÒNG NÀY ĐỂ FIX LỖI

function getDayNameVN(date) {
    const weekday = date.getDay();
    return weekday === 0 ? "CN" : `T${weekday + 1}`;
}


function updateDayColumns(month, year) {
    const daysInMonth = new Date(year, month, 0).getDate();
    for (let i = 1; i <= 31; i++) {
        const dayField = `day_${i}`;
        const th = document.querySelector(`th[data-name="${dayField}"]`);
        const tds = document.querySelectorAll(`td[name="${dayField}"]`);
        if (i <= daysInMonth) {
            const date = new Date(year, month - 1, i);
            const label = `${String(i).padStart(2, '0')}/${String(month).padStart(2, '0')}/${year} (${getDayNameVN(date)})`;

            if (th) {
                th.textContent = label;
                th.classList.remove("d-none");
            }

            tds.forEach(td => td.classList.remove("d-none"));
        } else {
            if (th) {
                th.textContent = '';
                th.classList.add("d-none");
            }

            tds.forEach(td => td.classList.add("d-none"));
        }
    }
}

patch(SelectionField.prototype, {
    async setup() {
        await super.setup(...arguments);

        const record = this.props.record;
        const modelName = record.model?.config?.resModel;
        const fieldName = this.props.name;

        if (fieldName === "month" && modelName === "shift.assignment.sheet") {
            const month = parseInt(record.data.month, 10);
            const year = parseInt(record.data.year, 10);

            if (month && year) {
                if (month && year) {
                    setTimeout(() => {
                        updateDayColumns(month, year);
                    }, 10); // delay nhỏ để đợi DOM render
                }
            } else {
                console.warn("⚠️ setup: Thiếu tháng/năm khi khởi tạo field.");
            }
        }
    },

    async onChange(ev) {
        await super.onChange(ev);
        const record = this.props.record;
        const modelName = record.model?.config?.resModel;
        const fieldName = this.props.name;

        if (fieldName === "month" && modelName === "shift.assignment.sheet") {
            // ✅ Lấy giá trị mới từ DOM, an toàn hơn
            const monthInput = document.querySelector(".month-field select");
            const yearInput = document.querySelector(".year-field input");

            if (!monthInput || !yearInput) {
                console.warn("⛔ Không tìm thấy input tháng/năm");
                return;
            }
            let monthRaw = String(monthInput.value || "").trim();
            let yearRaw = String(yearInput.value || "").trim();
            if (!monthRaw || monthRaw === "false" || !yearRaw) {
                console.warn("⛔ Tháng/năm chưa hợp lệ:", monthRaw, yearRaw);
                return;
            }
            if (yearRaw.includes(".")) {
                yearRaw = yearRaw.replace(".", "");
            }
            const month = Number(monthRaw.match(/\d+/)?.[0]);
            const year = parseInt(yearRaw, 10);

            if (!month || !year) {
                console.warn("⛔ Dữ liệu tháng/năm không hợp lệ:", month, year);
                return;
            }

            updateDayColumns(month, year);
        }

    },
});

patch(IntegerField.prototype, {
    setup() {
        super.setup();
        const record = this.props.record;
        const fieldName = this.props.name;
        const modelName = record.model?.config?.resModel;

        if (fieldName === "year" && modelName === "shift.assignment.sheet") {
            const self = this;
            // Patch hook useInputField để theo dõi thay đổi
            useInputField({
                getValue: () => self.formattedValue,
                refName: "numpadDecimal",
                parse: (v) => {
                    const sanitized = String(v).replace(/[^\d]/g, "");
                    const parsed = parseInt(sanitized, 10);
                    const month = parseInt(record.data.month, 10);
                    const year = parsed;

                    if (month && year) {
                        setTimeout(() => updateDayColumns(month, year), 0);
                    }
                    return parsed;
                },
            });
        }
    },
});



function updateShiftSummaryListView(counts) {
    if (!counts || !counts.morning || !counts.afternoon || !counts.full) {
        console.error("Lỗi: Dữ liệu đếm ca không hợp lệ", counts);
        return;
    }

    // lấy tất cả các bảng trong vùng renderer (gồm clone của plugin sticky)
    // nếu bạn muốn giới hạn trong rootRef, thay selector document bằng rootEl
    const tables = Array.from(document.querySelectorAll(".o_list_renderer table.o_list_table"));

    if (!tables.length) {
        console.warn("Không tìm thấy bất kỳ table.o_list_table nào để chèn summary.");
        return;
    }

    // helper: tạo/ cập nhật tfoot cho một table cụ thể
    const ensureTfootForTable = (table) => {
        let tfoot = table.querySelector("tfoot.shift-summary-tfoot");
        if (!tfoot) {
            tfoot = document.createElement("tfoot");
            tfoot.classList.add("shift-summary-tfoot");
            table.appendChild(tfoot);
        }
        return tfoot;
    };

    // helper: đo widths của từng cột dựa vào header th (sử dụng th visible trong table đó)
    const getHeaderColWidths = (table) => {
        const headerRow = table.querySelector("thead tr.o_list_header_rows") || table.querySelector("thead tr");
        if (!headerRow) {
            // fallback: lấy first tr trong thead
            const first = table.querySelector("thead tr");
            if (!first) return [];
        }
        const ths = Array.from(table.querySelectorAll("thead th"));
        // map widths (clientWidth) — dùng min-width để đảm bảo chữ không wrap
        return ths.map(th => th.getBoundingClientRect().width);
    };

    // helper: build or update a summary row inside given tfoot with exact column count
    const upsertSummaryRow = (tfoot, className, label, data, colWidths) => {
        // remove old row with same class if column count changed? We'll reuse row if exist
        let row = tfoot.querySelector(`tr.${className}`);
        const totalHeaderCols = colWidths.length;
        if (!row) {
            row = document.createElement("tr");
            row.className = className;
            // Build columns:
            // We need same number of TDs as header ths.
            // In your list view first N columns are non-day columns (checkbox + 5 cols),
            // then 31 day columns (data-name="day_i"). To be safe, create exactly totalHeaderCols cells.
            for (let ci = 0; ci < totalHeaderCols; ci++) {
                const td = document.createElement("td");
                // center align day columns by default; left for first column label
                td.style.padding = "4px 6px";
                td.style.verticalAlign = "middle";
                row.appendChild(td);
            }
            tfoot.appendChild(row);
        }
        // Fill values: we need to know which header cell corresponds to which day.
        // We'll match header ths: if th has data-name="day_N" then fill that TD with data.day_N
        const headerThs = Array.from(row.parentElement.parentElement.querySelectorAll("thead th"));
        // If headerThs length !== row.cells length, try to adjust by rebuilding row
        if (headerThs.length !== row.cells.length) {
            // rebuild row to match headerThs length
            row.remove();
            row = document.createElement("tr");
            row.className = className;
            for (let ci = 0; ci < headerThs.length; ci++) {
                const td = document.createElement("td");
                td.style.padding = "4px 6px";
                td.style.verticalAlign = "middle";
                row.appendChild(td);
            }
            tfoot.appendChild(row);
        }

        // populate cells: if header th has data-name "day_X" -> set value; if first few columns (no data-name) -> label or empty
        const ths = headerThs;
        for (let ci = 0; ci < ths.length; ci++) {
            const th = ths[ci];
            const cell = row.cells[ci];
            // clear first
            cell.textContent = "";
            cell.removeAttribute("data-name");
            cell.style.textAlign = "";
            if (ci === 5) {
                if (className.includes("morning") || className.includes("afternoon") || className.includes("full")) {
                    cell.innerHTML = `<strong>${label}</strong>`;
                    cell.style.textAlign = "left";
                }
                continue;
            }
            const dataName = th.getAttribute("data-name") || th.getAttribute("name") || "";
            if (dataName && dataName.startsWith("day_")) {
                // fill corresponding day value
                const val = data[dataName] !== undefined ? data[dataName] : "";
                cell.textContent = val;
                cell.setAttribute("data-name", dataName);
                cell.style.textAlign = "center";
            } else {
                // not a day column -> leave blank (or you can merge label cell across these via colspan logic)
                cell.textContent = "";
            }
        }

        // finally sync widths (optional but makes alignment exact)
        if (colWidths && colWidths.length === row.cells.length) {
            for (let ci = 0; ci < colWidths.length; ci++) {
                const w = colWidths[ci];
                const c = row.cells[ci];
                if (w && c) {
                    c.style.boxSizing = "border-box";
                    c.style.minWidth = `${Math.round(w)}px`;
                    c.style.maxWidth = `${Math.round(w)}px`;
                    c.style.width = `${Math.round(w)}px`;
                    // avoid wrapping
                    c.style.whiteSpace = "nowrap";
                }
            }
        }
    };

    // For each table: compute header widths and update tfoot rows
    tables.forEach(table => {
        try {
            const tfoot = ensureTfootForTable(table);
            const colWidths = getHeaderColWidths(table);

            // build data shaped by keys data.day_1 ... day_31
            const morningData = {};
            const afternoonData = {};
            const fullData = {};
            for (let d = 1; d <= 31; d++) {
                const key = `day_${d}`;
                morningData[`day_${d}`] = counts.morning && counts.morning[`day_${d}`] != null ? counts.morning[`day_${d}`] : "";
                afternoonData[`day_${d}`] = counts.afternoon && counts.afternoon[`day_${d}`] != null ? counts.afternoon[`day_${d}`] : "";
                fullData[key] = counts.full?.[key] ?? "";
            }

            upsertSummaryRow(tfoot, "shift-summary-row-morning", "Ca Sáng", morningData, colWidths);
            upsertSummaryRow(tfoot, "shift-summary-row-afternoon", "Ca Chiều", afternoonData, colWidths);
            upsertSummaryRow(tfoot, "shift-summary-row-full", "Ca Full", fullData, colWidths);
        } catch (err) {
            console.error("❌ Lỗi khi cập nhật tfoot cho table:", err);
        }
    });

    // --- OBSERVER: nếu plugin sticky tạo bảng clone sau khi hàm này chạy,
    //     quan sát DOM và update cho table mới xuất hiện ---
    const renderer = document.querySelector(".o_list_renderer");
    if (!renderer.__shift_summary_observer_registered) {
        const mo = new MutationObserver((mutations) => {
            let foundNew = false;
            mutations.forEach(m => {
                if (m.addedNodes && m.addedNodes.length) {
                    m.addedNodes.forEach(node => {
                        if (node.nodeType === 1) {
                            if (node.querySelector && node.querySelector("table.o_list_table")) {
                                foundNew = true;
                            }
                            if (node.matches && node.matches("table.o_list_table")) {
                                foundNew = true;
                            }
                        }
                    });
                }
            });
            if (foundNew) {
                // small delay để bảng clone được render hoàn chỉnh
                setTimeout(() => updateShiftSummaryListView(counts), 100);
            }
        });
        mo.observe(renderer, { childList: true, subtree: true });
        renderer.__shift_summary_observer_registered = true;
        // optional: disconnect after some time to avoid permanent observer; keep simple and persistent here
    }

    // Done
}



// === Hàm update cho ListView ===
function updateDayColumnsListView(month, year) {
    if (!month || !year) return;
    const daysInMonth = new Date(year, month, 0).getDate();

    for (let i = 1; i <= 31; i++) {
        const dayField = `day_${i}`;
        const th = document.querySelector(`th[data-name="${dayField}"]`);
        const tds = document.querySelectorAll(`td[data-name="${dayField}"]`);
        if (!th) continue;
        if (i <= daysInMonth) {
            const date = new Date(year, month - 1, i);
            th.textContent = `${String(i).padStart(2,'0')}/${String(month).padStart(2,'0')}/${year} (${getDayNameVN(date)})`;
            th.classList.remove('d-none');
            tds.forEach(td => td.classList.remove('d-none'));
        } else {
            th.textContent = '';
            th.classList.add('d-none');
            tds.forEach(td => td.classList.add('d-none'));
        }
    }
}


// 4. SỬA LẠI PATCH CỦA LISTCONTROLLER
patch(ListController.prototype, {
    async setup() {
        // Khởi tạo this.orm sau khi đã import useService
        this.orm = useService("orm");

        // Chờ setup gốc hoàn thành
        await super.setup?.(...arguments);

        // lấy month/year TỪ CONTEXT (đúng như logic cũ của bạn)
        const ctx = this.props.context || {};
        const month = parseInt(ctx.assign_month, 10);
        const year = parseInt(ctx.assign_year, 10);
        const sheetId = ctx.default_sheet_id; // <-- Lấy ID của sheet cha

        // Nếu không có sheetId, không thể gọi RPC
        if (!(month && year && sheetId)) {
            // Nếu không có sheetId (ví dụ mở List View trực tiếp)
            // thì vẫn chạy logic cũ của bạn (chỉ đổi header)
            if (month && year) {
                console.warn("[PATCH] Không tìm thấy sheetId, chỉ cập nhật header.");
                // Bọc trong setTimeout để đợi DOM
                setTimeout(() => updateDayColumnsListView(month, year), 50);
            }
            return;
        }

        // Hàm thực hiện update (hàm mới, gọi cả RPC và hàm cũ)
        const doFullUpdate = async () => { // <-- Chuyển sang async
            try {
                // 1. Gọi RPC lấy số đếm
                const counts = await this.orm.call(
                    "shift.assignment.sheet",
                    "get_daily_shift_counts", // Tên hàm Python
                    [sheetId]
                );

                // 2. Render 2 hàng tổng kết (tfoot)
                updateShiftSummaryListView(counts);

                // 3. Gọi hàm update header/cell cũ của bạn
                // Hàm này sẽ tự động ẩn/hiện cột cho cả tfoot mới
                updateDayColumnsListView(month, year);

            } catch (err) {
                console.error("❌ [PATCH] Lỗi khi gọi RPC hoặc cập nhật tfoot:", err);
                // Nếu lỗi, vẫn cố gắng chạy hàm update header cũ
                try {
                    updateDayColumnsListView(month, year);
                } catch (err2) {
                    console.error("❌ [PATCH] Lỗi khi gọi updateDayColumnsListView (fallback):", err2);
                }
            }
        };

        // --- Toàn bộ logic tìm bảng của bạn (Giữ nguyên) ---
        // Chỉ thay `doUpdate` bằng `doFullUpdate`

        // 1) Thử tìm table ngay
        const tryImmediate = () => {
            try {
                const rootEl = this.rootRef && this.rootRef.el;
                if (!rootEl) {
                    setTimeout(tryImmediate, 50);
                    return;
                }
                const table = rootEl.querySelector("table.o_list_table, .o_list_renderer table");
                if (table) {
                    doFullUpdate(); // <-- GỌI HÀM MỚI
                    return;
                }
                observeForTable(rootEl, doFullUpdate); // <-- GỌI HÀM MỚI
            } catch (e) {
                console.error("❌ [PATCH] tryImmediate error:", e);
            }
        };

        // 2) MutationObserver fallback
        const observeForTable = (rootEl, onFound) => {
            const observer = new MutationObserver((mutations, obs) => {
                try {
                    const table = rootEl.querySelector("table.o_list_table, .o_list_renderer table");
                    if (table) {
                        console.log("🟢 [PATCH] MutationObserver phát hiện table, thực hiện update và disconnect");
                        onFound(); // onFound sẽ là doFullUpdate
                        obs.disconnect();
                    }
                } catch (err) {
                    console.error("❌ [PATCH] Observer error:", err);
                }
            });
            observer.observe(rootEl, { childList: true, subtree: true });

            // Timeout an toàn (giữ nguyên logic của bạn)
            setTimeout(() => {
                const table = rootEl.querySelector("table.o_list_table, .o_list_renderer table");
                if (!table) {
                    console.log("⏱️ [PATCH] Sau 3s vẫn chưa thấy table, thử polling 50ms lần nữa");
                    const poll = () => {
                        const t = rootEl.querySelector("table.o_list_table, .o_list_renderer table");
                        if (t) {
                            console.log("✅ [PATCH] Poll tìm thấy table, update và disconnect observer");
                            onFound(); // onFound sẽ là doFullUpdate
                            observer.disconnect();
                        } else {
                            setTimeout(poll, 50);
                        }
                    };
                    poll();
                } else {
                    // Đôi khi observer chạy nhưng table vẫn chưa hoàn chỉnh,
                    // disconnect và chạy lại cho chắc
                    observer.disconnect();
                    onFound();
                }
            }, 3000);
        };

        // khởi đầu
        setTimeout(tryImmediate, 20);
    },
});
