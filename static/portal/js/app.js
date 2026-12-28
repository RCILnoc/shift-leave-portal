/* IPMPL NOC AMS — Lightweight Offline UI Enhancements */
(function () {
    "use strict";

    document.addEventListener("DOMContentLoaded", function () {
        // Mobile sidebar drawer toggle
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

        // Dismissible flash alerts
        var closeButtons = document.querySelectorAll(".alert-close");
        for (var i = 0; i < closeButtons.length; i++) {
            closeButtons[i].addEventListener("click", function () {
                var alertBox = this.closest(".alert");
                if (alertBox) alertBox.remove();
            });
        }

        // Live local clock in topbar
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

        // Auto-sync holiday_month (YYYY-MM) when employee picks a different holiday_date
        var holDateSelect = document.getElementById("id_holiday_date");
        var holMonthInput = document.getElementById("id_holiday_month");
        if (holDateSelect && holMonthInput) {
            holDateSelect.addEventListener("change", function () {
                if (this.value && this.value.length >= 7) {
                    holMonthInput.value = this.value.slice(0, 7);
                }
            });
        }
    });
})();
