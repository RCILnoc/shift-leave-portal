/* MPLS NOC AMS — Coastal Beach Animations, Live Clock & Password Toggle */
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

    function initBeachCanvas() {
        var canvas = document.getElementById("beach-anim");
        if (!canvas) return;
        var ctx = canvas.getContext("2d");
        if (!ctx) return;

        var reducedMotion =
            window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        if (reducedMotion) return;

        var width = 0;
        var height = 0;
        var dpr = Math.min(window.devicePixelRatio || 1, 2);
        var sparkles = [];
        var motes = [];
        var clouds = [];
        var birds = [];
        var t = 0;

        function resize() {
            width = window.innerWidth;
            height = window.innerHeight;
            canvas.width = Math.floor(width * dpr);
            canvas.height = Math.floor(height * dpr);
            canvas.style.width = width + "px";
            canvas.style.height = height + "px";
            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
            seedScene();
        }

        function seedScene() {
            sparkles = [];
            motes = [];
            clouds = [];
            birds = [];

            // 1. Shimmering ocean water sparkles (across y = 52% .. 76%)
            for (var s = 0; s < 38; s++) {
                sparkles.push({
                    x: Math.random() * width,
                    y: height * (0.52 + Math.random() * 0.24),
                    size: 1.4 + Math.random() * 2.4,
                    phase: Math.random() * Math.PI * 2,
                    speed: 0.025 + Math.random() * 0.035,
                });
            }

            // 2. Warm sunlit coastal breeze bokeh motes
            for (var m = 0; m < 24; m++) {
                motes.push({
                    x: Math.random() * width,
                    y: Math.random() * height,
                    r: 1.5 + Math.random() * 3.2,
                    vx: 0.18 + Math.random() * 0.28,
                    vy: -0.15 - Math.random() * 0.22,
                    alpha: 0.16 + Math.random() * 0.26,
                    phase: Math.random() * Math.PI * 2,
                });
            }

            // 3. Soft translucent golden-hour clouds drifting gently across upper sky
            for (var c = 0; c < 5; c++) {
                clouds.push({
                    x: (width / 5) * c + Math.random() * 80,
                    y: height * (0.09 + (c % 3) * 0.08),
                    rx: 95 + Math.random() * 75,
                    ry: 22 + Math.random() * 14,
                    vx: 0.12 + Math.random() * 0.12,
                    alpha: 0.09 + Math.random() * 0.07,
                });
            }

            // 4. Distant graceful gliding seabirds across upper horizon
            for (var b = 0; b < 3; b++) {
                birds.push({
                    x: width * (0.15 + b * 0.28),
                    y: height * (0.16 + b * 0.055),
                    vx: 0.42 + b * 0.09,
                    span: 9 + b * 2.2,
                    phase: b * 1.7,
                });
            }
        }

        function drawFrame() {
            t += 0.02;
            ctx.clearRect(0, 0, width, height);

            // Draw drifting translucent clouds
            for (var cIdx = 0; cIdx < clouds.length; cIdx++) {
                var cl = clouds[cIdx];
                cl.x += cl.vx;
                if (cl.x - cl.rx > width + 40) cl.x = -cl.rx - 40;

                var cGrad = ctx.createRadialGradient(cl.x, cl.y, 4, cl.x, cl.y, cl.rx);
                cGrad.addColorStop(0, "rgba(255, 248, 236, " + cl.alpha.toFixed(3) + ")");
                cGrad.addColorStop(1, "rgba(255, 248, 236, 0)");
                ctx.save();
                ctx.translate(cl.x, cl.y);
                ctx.scale(1, cl.ry / cl.rx);
                ctx.fillStyle = cGrad;
                ctx.beginPath();
                ctx.arc(0, 0, cl.rx, 0, Math.PI * 2);
                ctx.fill();
                ctx.restore();
            }

            // Draw twinkling ocean water glints
            for (var sIdx = 0; sIdx < sparkles.length; sIdx++) {
                var sp = sparkles[sIdx];
                sp.phase += sp.speed;
                var twinkle = Math.max(0, Math.sin(sp.phase));
                if (twinkle < 0.08) continue;

                var alpha = twinkle * 0.72;
                ctx.strokeStyle = "rgba(255, 252, 240, " + alpha.toFixed(3) + ")";
                ctx.lineWidth = 1.1;
                var arm = sp.size * (1.2 + twinkle * 1.4);
                ctx.beginPath();
                ctx.moveTo(sp.x - arm, sp.y);
                ctx.lineTo(sp.x + arm, sp.y);
                ctx.moveTo(sp.x, sp.y - arm * 0.55);
                ctx.lineTo(sp.x, sp.y + arm * 0.55);
                ctx.stroke();
            }

            // Draw warm sunlit coastal breeze motes
            for (var mIdx = 0; mIdx < motes.length; mIdx++) {
                var mt = motes[mIdx];
                mt.x += mt.vx + Math.sin(t + mt.phase) * 0.12;
                mt.y += mt.vy;
                if (mt.x > width + 10) mt.x = -10;
                if (mt.y < -10) {
                    mt.y = height + 10;
                    mt.x = Math.random() * width;
                }

                var mAlpha = mt.alpha * (0.65 + 0.35 * Math.sin(t * 1.5 + mt.phase));
                ctx.fillStyle = "rgba(255, 244, 214, " + mAlpha.toFixed(3) + ")";
                ctx.beginPath();
                ctx.arc(mt.x, mt.y, mt.r, 0, Math.PI * 2);
                ctx.fill();
            }

            // Draw distant gliding seabirds
            ctx.strokeStyle = "rgba(30, 58, 92, 0.42)";
            ctx.lineWidth = 1.4;
            ctx.lineCap = "round";
            for (var bIdx = 0; bIdx < birds.length; bIdx++) {
                var bd = birds[bIdx];
                bd.x += bd.vx;
                bd.y += Math.sin(t * 0.9 + bd.phase) * 0.14;
                if (bd.x > width + 30) {
                    bd.x = -30;
                    bd.y = height * (0.14 + Math.random() * 0.14);
                }
                var flap = Math.sin(t * 3.2 + bd.phase) * (bd.span * 0.34);
                ctx.beginPath();
                ctx.moveTo(bd.x - bd.span, bd.y - flap);
                ctx.quadraticCurveTo(bd.x - bd.span * 0.45, bd.y - bd.span * 0.35, bd.x, bd.y);
                ctx.quadraticCurveTo(bd.x + bd.span * 0.45, bd.y - bd.span * 0.35, bd.x + bd.span, bd.y - flap);
                ctx.stroke();
            }

            window.requestAnimationFrame(drawFrame);
        }

        resize();
        window.addEventListener("resize", resize);
        drawFrame();
    }

    document.addEventListener("DOMContentLoaded", function () {
        initPasswordToggle();
        initClock();
        initBeachCanvas();
    });
})();
