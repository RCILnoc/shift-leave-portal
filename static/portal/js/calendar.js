/* IPMPL NOC AMS — Interactive Monthly Calendar Day Details (100% offline, XSS-safe DOM) */
(function () {
    "use strict";

    function el(tag, className, text) {
        var node = document.createElement(tag);
        if (className) node.className = className;
        if (text !== undefined && text !== null) node.textContent = String(text);
        return node;
    }

    function makeBadge(text, variant) {
        var span = el("span", "badge badge-" + (variant || "employee"), text);
        return span;
    }

    function buildSection(title, rows, columns) {
        var wrap = el("div", "day-detail-section");
        wrap.appendChild(el("h4", "day-detail-heading", title + " (" + rows.length + ")"));

        if (!rows.length) {
            wrap.appendChild(el("p", "day-detail-empty", "None recorded for this date."));
            return wrap;
        }

        var tableWrap = el("div", "table-wrap");
        var table = el("table", "data-table");
        var thead = document.createElement("thead");
        var headRow = document.createElement("tr");
        columns.forEach(function (col) {
            headRow.appendChild(el("th", "", col.label));
        });
        thead.appendChild(headRow);
        table.appendChild(thead);

        var tbody = document.createElement("tbody");
        rows.forEach(function (row) {
            var tr = document.createElement("tr");
            columns.forEach(function (col) {
                var td = document.createElement("td");
                if (col.render) {
                    var rendered = col.render(row);
                    if (rendered instanceof Node) {
                        td.appendChild(rendered);
                    } else {
                        td.textContent = rendered;
                    }
                } else {
                    td.textContent = row[col.key] || "-";
                }
                tr.appendChild(td);
            });
            tbody.appendChild(tr);
        });
        table.appendChild(tbody);
        tableWrap.appendChild(table);
        wrap.appendChild(tableWrap);
        return wrap;
    }

    function renderDayDetails(container, data) {
        container.textContent = "";

        // Summary pills bar
        var summaryBar = el("div", "day-detail-summary");
        var summaryItems = [
            { label: "Present", val: data.summary.present_count },
            { label: "S1 Morning", val: data.summary.s1_count },
            { label: "S2 Day", val: data.summary.s2_count },
            { label: "S3 Night", val: data.summary.s3_count },
            { label: "S4 General", val: data.summary.s4_count },
            { label: "Night Allowances", val: data.summary.night_allowance_count },
            { label: "Leaves", val: data.summary.leave_count },
            { label: "CRs", val: data.summary.cr_count },
        ];
        summaryItems.forEach(function (item) {
            var chip = el("span", "day-summary-chip");
            chip.appendChild(el("strong", "", item.label + ": "));
            chip.appendChild(document.createTextNode(String(item.val)));
            summaryBar.appendChild(chip);
        });
        container.appendChild(summaryBar);

        if (data.holidays && data.holidays.length) {
            var holBanner = el("div", "eligible-banner");
            holBanner.appendChild(
                el(
                    "h3",
                    "",
                    "Declared Holiday: " +
                        data.holidays.map(function (h) { return h.name; }).join(", ")
                )
            );
            container.appendChild(holBanner);
        }

        container.appendChild(
            buildSection("Attendance & Shifts", data.attendances || [], [
                { label: "Employee", key: "employee" },
                {
                    label: "Shift",
                    render: function (r) {
                        return makeBadge(
                            r.shift_code + " " + r.shift_name,
                            r.is_night ? "night" : "employee"
                        );
                    },
                },
                {
                    label: "Timing",
                    render: function (r) {
                        return r.in_time + " - " + r.out_time;
                    },
                },
                {
                    label: "Status",
                    render: function (r) {
                        return makeBadge(r.status, "present");
                    },
                },
            ])
        );

        container.appendChild(
            buildSection("Night Allowance Requests", data.night_allowances || [], [
                { label: "Employee", key: "employee" },
                {
                    label: "Shift",
                    render: function (r) {
                        return makeBadge(r.shift_code + " Night", "night");
                    },
                },
                { label: "Month", key: "night_month" },
                {
                    label: "Status",
                    render: function (r) {
                        return makeBadge(r.status, r.status.toLowerCase());
                    },
                },
                { label: "Admin Remark", key: "admin_remark" },
            ])
        );

        container.appendChild(
            buildSection("Leave Requests", data.leaves || [], [
                { label: "Employee", key: "employee" },
                { label: "Leave Type", key: "leave_type" },
                {
                    label: "Dates",
                    render: function (r) {
                        return r.from_date + " to " + r.to_date + " (" + r.total_days + "d)";
                    },
                },
                {
                    label: "Status",
                    render: function (r) {
                        return makeBadge(r.status, r.status.toLowerCase());
                    },
                },
                { label: "Admin Remark", key: "admin_remark" },
            ])
        );

        var combinedCr = (data.cr_requests || []).map(function (r) {
            return {
                employee: r.employee,
                kind: "CR Earned (" + r.shift_code + ")",
                month: r.credited_month || "-",
                status: r.status,
                admin_remark: r.admin_remark,
            };
        }).concat(
            (data.cr_redemptions || []).map(function (r) {
                return {
                    employee: r.employee,
                    kind: "CR Redeemed",
                    month: r.redeem_month || "-",
                    status: r.status,
                    admin_remark: r.admin_remark,
                };
            })
        );

        if (combinedCr.length) {
            container.appendChild(
                buildSection("Compensatory Leave (CR)", combinedCr, [
                    { label: "Employee", key: "employee" },
                    { label: "Type", key: "kind" },
                    { label: "Credit Month", key: "month" },
                    {
                        label: "Status",
                        render: function (r) {
                            return makeBadge(r.status, r.status.toLowerCase());
                        },
                    },
                    { label: "Admin Remark", key: "admin_remark" },
                ])
            );
        }
    }

    document.addEventListener("DOMContentLoaded", function () {
        var calRoot = document.getElementById("portal-calendar");
        if (!calRoot) return;

        var detailsUrl = calRoot.getAttribute("data-details-url");
        var employeeId = calRoot.getAttribute("data-employee-id") || "";
        var shiftId = calRoot.getAttribute("data-shift-id") || "";
        var defaultDate = calRoot.getAttribute("data-default-date") || "";
        var titleEl = document.getElementById("day-detail-title");
        var subtitleEl = document.getElementById("day-detail-subtitle");
        var bodyEl = document.getElementById("day-detail-body");
        var cells = calRoot.querySelectorAll(".calendar-cell[data-date]");

        function loadDate(isoDate) {
            if (!isoDate || !detailsUrl) return;

            cells.forEach(function (c) {
                if (c.getAttribute("data-date") === isoDate && !c.disabled) {
                    c.classList.add("is-selected");
                } else {
                    c.classList.remove("is-selected");
                }
            });

            if (subtitleEl) subtitleEl.textContent = "Loading details for " + isoDate + "...";

            var url = detailsUrl + "?date=" + encodeURIComponent(isoDate);
            if (employeeId) {
                url += "&employee=" + encodeURIComponent(employeeId);
            }
            if (shiftId) {
                url += "&shift=" + encodeURIComponent(shiftId);
            }

            window
                .fetch(url, { headers: { Accept: "application/json" } })
                .then(function (resp) {
                    if (!resp.ok) throw new Error("Failed to load day details");
                    return resp.json();
                })
                .then(function (data) {
                    if (titleEl) titleEl.textContent = data.date_display;
                    if (subtitleEl) {
                        subtitleEl.textContent =
                            "Scope: " + data.employee_name + " (" + data.date + ")";
                    }
                    if (bodyEl) renderDayDetails(bodyEl, data);
                })
                .catch(function () {
                    if (bodyEl) {
                        bodyEl.textContent = "";
                        bodyEl.appendChild(
                            el("p", "empty-state", "Unable to load details for this date.")
                        );
                    }
                });
        }

        cells.forEach(function (cell) {
            if (cell.disabled) return;
            cell.addEventListener("click", function () {
                loadDate(cell.getAttribute("data-date"));
            });
        });

        if (defaultDate) {
            loadDate(defaultDate);
        }
    });
})();
