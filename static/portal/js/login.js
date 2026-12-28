/* IPMPL / MPLS NOC AMS — Login Page Password Visibility Toggle */
(function () {
    "use strict";

    document.addEventListener("DOMContentLoaded", function () {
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
    });
})();
