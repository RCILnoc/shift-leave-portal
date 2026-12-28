/* MPLS NOC AMS — Live Clock & Password Toggle (100% offline, no fiber animation) */
(function () {
    "use strict";

    function initPasswordToggle() {
        var btn = document.getElementById("toggle-password");
        var input = document.getElementById("id_password");
        if (!btn || !input) return;

        var eyeOpen = btn.querySelector(".icon-eye-open");
        var eyeClosed = btn.querySelector(".icon-eye-closed");

        btn.addEventListener("click", function () {
            var show = input.type === "password";
            input.type = show ? "text" : "password";
            btn.setAttribute("aria-label", show ? "Hide password" : "Show password");
            btn.setAttribute("aria-pressed", show ? "true" : "false");
            if (eyeOpen && eyeClosed) {
                eyeOpen.style.display = show ? "none" : "block";
                eyeClosed.style.display = show ? "block" : "none";
            }
        });
    }

    function initClock() {
        var el = document.getElementById("login-clock");
        if (!el) return;
        var tick = function () {
            var now = new Date();
            el.textContent = now.toLocaleTimeString(undefined, {
                hour: "2-digit",
                minute: "2-digit",
                second: "2-digit",
            });
        };
        tick();
        window.setInterval(tick, 1000);
    }

    document.addEventListener("DOMContentLoaded", function () {
        initPasswordToggle();
        initClock();
    });
})();
