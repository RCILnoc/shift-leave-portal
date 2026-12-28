/* MPLS NOC AMS — Calm Symmetrical Optical Fiber Streams, Live Clock & Password Toggle */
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

    function initNetworkStreams() {
        var canvas = document.getElementById("network-anim");
        if (!canvas) return;
        var ctx = canvas.getContext("2d");
        if (!ctx) return;

        var reducedMotion =
            window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        if (reducedMotion) return;

        var width = 0;
        var height = 0;
        var dpr = Math.min(window.devicePixelRatio || 1, 2);
        var pulses = [];
        var bokeh = [];
        var t = 0;

        // 4 calm horizontal/curved optical fiber lanes spanning across the screen
        var LANES = [
            { yFrac: 0.22, amp: 24, freq: 1.5, phase: 0.0 },
            { yFrac: 0.40, amp: 18, freq: 2.0, phase: 1.2 },
            { yFrac: 0.62, amp: 20, freq: 1.8, phase: 2.4 },
            { yFrac: 0.78, amp: 26, freq: 1.4, phase: 3.6 },
        ];

        function laneY(lane, xNorm) {
            return (
                height * lane.yFrac +
                Math.sin(xNorm * Math.PI * lane.freq + lane.phase + t * 0.35) * lane.amp
            );
        }

        function resize() {
            width = window.innerWidth;
            height = window.innerHeight;
            canvas.width = Math.floor(width * dpr);
            canvas.height = Math.floor(height * dpr);
            canvas.style.width = width + "px";
            canvas.style.height = height + "px";
            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
            seedElements();
        }

        function seedElements() {
            pulses = [];
            bokeh = [];

            // 7 symmetrical pairs (14 calm optical pulses gliding smoothly left->right and right->left)
            for (var i = 0; i < 7; i++) {
                var laneIdx = i % LANES.length;
                var speed = 0.0018 + (i % 3) * 0.00045;
                var startX = (i * 0.17) % 1;
                pulses.push({
                    lane: laneIdx,
                    xNorm: startX,
                    dir: 1,
                    speed: speed,
                    length: 0.055,
                });
                pulses.push({
                    lane: laneIdx,
                    xNorm: 1 - startX,
                    dir: -1,
                    speed: speed,
                    length: 0.055,
                });
            }

            // Gentle symmetric floating cyan/ice-blue optical bokeh motes
            for (var b = 0; b < 12; b++) {
                var bx = (0.04 + Math.random() * 0.34) * width;
                var by = Math.random() * height;
                var r = 1.6 + Math.random() * 2.6;
                var vy = -0.14 - Math.random() * 0.18;
                var alpha = 0.18 + Math.random() * 0.24;
                var phase = Math.random() * Math.PI * 2;
                bokeh.push({ x: bx, y: by, r: r, vy: vy, alpha: alpha, phase: phase });
                bokeh.push({ x: width - bx, y: by, r: r, vy: vy, alpha: alpha, phase: phase });
            }
        }

        function drawFrame() {
            t += 0.016;
            ctx.clearRect(0, 0, width, height);

            // 1. Draw delicate translucent curved optical fiber streams
            for (var l = 0; l < LANES.length; l++) {
                var lane = LANES[l];
                ctx.strokeStyle = "rgba(125, 211, 252, 0.13)";
                ctx.lineWidth = 1.1;
                ctx.beginPath();
                var steps = 48;
                for (var s = 0; s <= steps; s++) {
                    var xn = s / steps;
                    var px = xn * width;
                    var py = laneY(lane, xn);
                    if (s === 0) ctx.moveTo(px, py);
                    else ctx.lineTo(px, py);
                }
                ctx.stroke();
            }

            // 2. Draw smooth luminous optical light pulses gliding along the fiber curves
            for (var pIdx = 0; pIdx < pulses.length; pIdx++) {
                var p = pulses[pIdx];
                p.xNorm += p.speed * p.dir;
                if (p.xNorm > 1.08) p.xNorm = -0.08;
                if (p.xNorm < -0.08) p.xNorm = 1.08;

                var pLane = LANES[p.lane];
                var headX = p.xNorm * width;
                var headY = laneY(pLane, p.xNorm);
                var tailNorm = p.xNorm - p.length * p.dir;
                var tailX = tailNorm * width;
                var tailY = laneY(pLane, tailNorm);

                var grad = ctx.createLinearGradient(tailX, tailY, headX, headY);
                grad.addColorStop(0, "rgba(56, 189, 248, 0)");
                grad.addColorStop(0.7, "rgba(56, 189, 248, 0.55)");
                grad.addColorStop(1, "rgba(224, 242, 254, 0.95)");

                ctx.strokeStyle = grad;
                ctx.lineWidth = 2.4;
                ctx.lineCap = "round";
                ctx.beginPath();
                ctx.moveTo(tailX, tailY);
                var midNorm = (tailNorm + p.xNorm) * 0.5;
                ctx.quadraticCurveTo(midNorm * width, laneY(pLane, midNorm), headX, headY);
                ctx.stroke();

                // Soft optical head glow
                ctx.fillStyle = "rgba(56, 189, 248, 0.28)";
                ctx.beginPath();
                ctx.arc(headX, headY, 5.2, 0, Math.PI * 2);
                ctx.fill();

                ctx.fillStyle = "#e0f2fe";
                ctx.beginPath();
                ctx.arc(headX, headY, 2.0, 0, Math.PI * 2);
                ctx.fill();
            }

            // 3. Draw gentle symmetric floating cyan bokeh particles
            for (var bIdx = 0; bIdx < bokeh.length; bIdx++) {
                var bk = bokeh[bIdx];
                bk.y += bk.vy;
                if (bk.y < -10) bk.y = height + 10;
                var a = bk.alpha * (0.65 + 0.35 * Math.sin(t * 1.4 + bk.phase));
                ctx.fillStyle = "rgba(125, 211, 252, " + a.toFixed(3) + ")";
                ctx.beginPath();
                ctx.arc(bk.x, bk.y, bk.r, 0, Math.PI * 2);
                ctx.fill();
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
        initNetworkStreams();
    });
})();
