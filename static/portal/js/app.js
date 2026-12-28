/* IPMPL NOC AMS — Lightweight Offline UI Enhancements & User-Friendly Helpers */
(function () {
    "use strict";

    document.addEventListener("DOMContentLoaded", function () {
        // 1. Mobile sidebar drawer toggle
        var toggleBtn = document.getElementById("sidebar-toggle");
        var backdrop = document.getElementById("sidebar-backdrop");
        if (toggleBtn) {
            toggleBtn.addEventListener("click", function () {
                document.body.classList.toggle("sidebar-open");
            });
        }
        if (backdrop) {
            backdrop.addEventListener("click", function () {
                document.body.classList.remove("sidebar-open");
            });
        }

        // 2. Dismissible flash alerts
        var closeButtons = document.querySelectorAll(".alert-close");
        for (var i = 0; i < closeButtons.length; i++) {
            closeButtons[i].addEventListener("click", function () {
                var alertBox = this.closest(".alert");
                if (alertBox) alertBox.remove();
            });
        }

        // 3. Live local clock in topbar
        var clockEl = document.getElementById("live-clock");
        if (clockEl) {
            var updateClock = function () {
                var now = new Date();
                clockEl.textContent = now.toLocaleString(undefined, {
                    day: "2-digit",
                    month: "short",
                    year: "numeric",
                    hour: "2-digit",
                    minute: "2-digit",
                    second: "2-digit",
                });
            };
            updateClock();
            window.setInterval(updateClock, 1000);
        }

        // 4. Auto-sync holiday_month (YYYY-MM) when employee picks a different holiday_date
        var holDateSelect = document.getElementById("id_holiday_date");
        var holMonthInput = document.getElementById("id_holiday_month");
        if (holDateSelect && holMonthInput) {
            holDateSelect.addEventListener("change", function () {
                if (this.value && this.value.length >= 7) {
                    holMonthInput.value = this.value.slice(0, 7);
                }
            });
        }

        // 5. Clickable Shift Cards on /employee/attendance/
        var shiftCards = document.querySelectorAll(".shift-card[data-shift-id]");
        var shiftSelect = document.getElementById("id_shift");
        if (shiftCards.length && shiftSelect) {
            var syncShiftCards = function () {
                var currentVal = String(shiftSelect.value || "");
                shiftCards.forEach(function (card) {
                    var active = card.getAttribute("data-shift-id") === currentVal;
                    card.classList.toggle("is-selected", active);
                    card.setAttribute("aria-pressed", active ? "true" : "false");
                });
            };
            shiftCards.forEach(function (card) {
                card.addEventListener("click", function () {
                    shiftSelect.value = card.getAttribute("data-shift-id");
                    syncShiftCards();
                });
            });
            shiftSelect.addEventListener("change", syncShiftCards);
            syncShiftCards();
        }

        // 6. Auto-sync To Date = From Date on 1-day CR Redemption form
        var singleDayForm = document.querySelector('form[data-single-day-sync="1"]');
        if (singleDayForm) {
            var rFrom = singleDayForm.querySelector("#id_from_date");
            var rTo = singleDayForm.querySelector("#id_to_date");
            var syncHint = document.getElementById("cr-redeem-sync-hint");
            if (rFrom && rTo) {
                rFrom.addEventListener("change", function () {
                    if (rFrom.value) {
                        rTo.value = rFrom.value;
                        if (syncHint) {
                            syncHint.textContent =
                                "1 CR covers 1 single day (" +
                                rFrom.value +
                                ") — To Date synced automatically.";
                            syncHint.style.display = "inline-flex";
                        }
                    }
                });
            }
        }

        // 7. Live Leave Day Counter on /employee/leave/
        var leaveForm = document.querySelector('form[data-leave-day-calc="1"]');
        if (leaveForm) {
            var lFrom = leaveForm.querySelector("#id_from_date");
            var lTo = leaveForm.querySelector("#id_to_date");
            var preview = document.getElementById("leave-days-preview");
            if (lFrom && lTo && preview) {
                var updateLeaveDays = function () {
                    if (lFrom.value && !lTo.value) {
                        lTo.value = lFrom.value;
                    }
                    if (!lFrom.value || !lTo.value) {
                        preview.style.display = "none";
                        return;
                    }
                    var d1 = new Date(lFrom.value + "T00:00:00");
                    var d2 = new Date(lTo.value + "T00:00:00");
                    var diff = Math.round((d2 - d1) / 86400000) + 1;
                    preview.style.display = "inline-flex";
                    if (diff < 1) {
                        preview.className = "live-helper-pill is-warning";
                        preview.textContent = "To Date cannot be earlier than From Date.";
                    } else if (diff === 1) {
                        preview.className = "live-helper-pill";
                        preview.textContent = "Selected: 1 day leave (Single-day)";
                    } else {
                        preview.className = "live-helper-pill";
                        preview.textContent = "Selected: " + diff + " days leave (Multi-day)";
                    }
                };
                lFrom.addEventListener("change", updateLeaveDays);
                lTo.addEventListener("change", updateLeaveDays);
                updateLeaveDays();
            }
        }

        // 8. Quick Help Modal & Confirmation Modal
        function closeModal(modalEl) {
            if (modalEl) modalEl.hidden = true;
        }
        function openModal(modalEl) {
            if (modalEl) modalEl.hidden = false;
        }

        var helpOpenBtn = document.getElementById("help-modal-open");
        var helpModal = document.getElementById("help-modal");
        if (helpOpenBtn && helpModal) {
            helpOpenBtn.addEventListener("click", function () {
                openModal(helpModal);
            });
        }

        var confirmModal = document.getElementById("confirm-modal");
        var confirmMsgEl = document.getElementById("confirm-modal-message");
        var confirmProceedBtn = document.getElementById("confirm-modal-proceed");
        var pendingConfirmForm = null;

        if (confirmModal && confirmMsgEl && confirmProceedBtn) {
            document.querySelectorAll("form[data-confirm]").forEach(function (form) {
                form.addEventListener("submit", function (evt) {
                    if (form.getAttribute("data-confirmed") === "1") return;
                    evt.preventDefault();
                    pendingConfirmForm = form;
                    confirmMsgEl.textContent =
                        form.getAttribute("data-confirm") || "Are you sure you want to continue?";
                    openModal(confirmModal);
                });
            });

            confirmProceedBtn.addEventListener("click", function () {
                if (pendingConfirmForm) {
                    var target = pendingConfirmForm;
                    pendingConfirmForm = null;
                    target.setAttribute("data-confirmed", "1");
                    closeModal(confirmModal);
                    target.submit();
                }
            });
        }

        document.querySelectorAll("[data-modal-close]").forEach(function (btn) {
            btn.addEventListener("click", function () {
                var id = btn.getAttribute("data-modal-close");
                pendingConfirmForm = null;
                closeModal(document.getElementById(id));
            });
        });

        document.querySelectorAll(".portal-modal-backdrop").forEach(function (overlay) {
            overlay.addEventListener("click", function (evt) {
                if (evt.target === overlay) {
                    pendingConfirmForm = null;
                    closeModal(overlay);
                }
            });
        });

        document.addEventListener("keydown", function (evt) {
            if (evt.key === "Escape") {
                pendingConfirmForm = null;
                closeModal(helpModal);
                closeModal(confirmModal);
            }
        });
    });
})();
