/* MPLS NOC AMS — Macro Optical Fiber Pulses, Blue/Gold Bokeh, Live Clock & Password Toggle */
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

    function initOpticalFiberCanvas() {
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
        var glints = [];
        var t = 0;

        // 5 diagonal S-curved optical fiber paths sweeping bottom-left -> top-right
        // matching the exact sweeping bundle angle of Option 4's macro fiber photograph
        var STRANDS = [
            { yStart: 1.06, yEnd: 0.04, curve: -0.14, phase: 0.0, gold: false },
            { yStart: 0.96, yEnd: -0.02, curve: -0.10, phase: 0.9, gold: false },
            { yStart: 0.88, yEnd: 0.10, curve: -0.06, phase: 1.8, gold: true },
            { yStart: 0.99, yEnd: 0.22, curve: -0.12, phase: 2.6, gold: true },
            { yStart: 1.12, yEnd: 0.34, curve: -0.08, phase: 3.5, gold: false },
        ];

        function strandPoint(strand, u) {
            var x = u * width;
            var baseY = (strand.yStart + (strand.yEnd - strand.yStart) * u) * height;
            var sBend =
                Math.sin(u * Math.PI * 2 + strand.phase * 0.25) * (height * strand.curve * 0.45) +
                Math.sin(u * Math.PI + t * 0.4 + strand.phase) * 10;
            return { x: x, y: baseY + sBend };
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
            glints = [];

            // 16 smooth optical pulses traveling along the diagonal glass fibers
            for (var i = 0; i < 16; i++) {
                var strandIdx = i % STRANDS.length;
                var isGold = STRANDS[strandIdx].gold && i % 2 === 0;
                pulses.push({
                    strand: strandIdx,
                    u: (i * 0.13) % 1,
                    dir: i % 3 === 0 ? -1 : 1,
                    speed: 0.0022 + (i % 4) * 0.00055,
                    len: 0.065 + (i % 3) * 0.015,
                    color: isGold ? "251, 191, 36" : "56, 189, 248",
                    core: isGold ? "#fef3c7" : "#e0f2fe",
                });
            }

            // 26 soft depth-of-field bokeh orbs (blue, cyan, and warm gold)
            var bokehColors = ["56, 189, 248", "96, 165, 250", "251, 191, 36"];
            for (var b = 0; b < 26; b++) {
                bokeh.push({
                    x: Math.random() * width,
                    y: Math.random() * height,
                    r: 5 + Math.random() * 15,
                    vx: 0.08 + Math.random() * 0.14,
                    vy: -0.08 - Math.random() * 0.14,
                    alpha: 0.07 + Math.random() * 0.13,
                    phase: Math.random() * Math.PI * 2,
                    color: bokehColors[b % bokehColors.length],
                });
            }

            // 18 crisp specular fiber sparkle glints along the diagonal bundle
            for (var g = 0; g < 18; g++) {
                var sIdx = g % STRANDS.length;
                glints.push({
                    strand: sIdx,
                    u: 0.08 + Math.random() * 0.84,
                    size: 2.2 + Math.random() * 3.0,
                    phase: Math.random() * Math.PI * 2,
                    speed: 0.025 + Math.random() * 0.03,
                });
            }
        }

        function drawFrame() {
            t += 0.016;
            ctx.clearRect(0, 0, width, height);

            // 1. Soft out-of-focus blue & warm-gold depth-of-field bokeh orbs
            for (var bIdx = 0; bIdx < bokeh.length; bIdx++) {
                var bk = bokeh[bIdx];
                bk.x += bk.vx;
                bk.y += bk.vy;
                if (bk.x > width + bk.r * 2) bk.x = -bk.r * 2;
                if (bk.y < -bk.r * 2) bk.y = height + bk.r * 2;

                var bAlpha = bk.alpha * (0.65 + 0.35 * Math.sin(t * 1.2 + bk.phase));
                var bGrad = ctx.createRadialGradient(bk.x, bk.y, 0, bk.x, bk.y, bk.r);
                bGrad.addColorStop(0, "rgba(" + bk.color + ", " + bAlpha.toFixed(3) + ")");
                bGrad.addColorStop(0.65, "rgba(" + bk.color + ", " + (bAlpha * 0.35).toFixed(3) + ")");
                bGrad.addColorStop(1, "rgba(" + bk.color + ", 0)");
                ctx.fillStyle = bGrad;
                ctx.beginPath();
                ctx.arc(bk.x, bk.y, bk.r, 0, Math.PI * 2);
                ctx.fill();
            }

            // 2. Faint translucent diagonal optical guide filaments
            for (var s = 0; s < STRANDS.length; s++) {
                var st = STRANDS[s];
                ctx.strokeStyle = st.gold
                    ? "rgba(251, 191, 36, 0.08)"
                    : "rgba(125, 211, 252, 0.10)";
                ctx.lineWidth = 1;
                ctx.beginPath();
                for (var step = 0; step <= 40; step++) {
                    var pt = strandPoint(st, step / 40);
                    if (step === 0) ctx.moveTo(pt.x, pt.y);
                    else ctx.lineTo(pt.x, pt.y);
                }
                ctx.stroke();
            }

            // 3. Smooth luminous optical light pulses gliding along the diagonal strands
            for (var pIdx = 0; pIdx < pulses.length; pIdx++) {
                var p = pulses[pIdx];
                p.u += p.speed * p.dir;
                if (p.u > 1.12) p.u = -0.12;
                if (p.u < -0.12) p.u = 1.12;

                var pStrand = STRANDS[p.strand];
                var head = strandPoint(pStrand, p.u);
                var tailU = p.u - p.len * p.dir;
                var tail = strandPoint(pStrand, tailU);
                var mid = strandPoint(pStrand, (p.u + tailU) * 0.5);

                var pGrad = ctx.createLinearGradient(tail.x, tail.y, head.x, head.y);
                pGrad.addColorStop(0, "rgba(" + p.color + ", 0)");
                pGrad.addColorStop(0.7, "rgba(" + p.color + ", 0.65)");
                pGrad.addColorStop(1, "rgba(255, 255, 255, 0.95)");

                ctx.strokeStyle = pGrad;
                ctx.lineWidth = 2.6;
                ctx.lineCap = "round";
                ctx.beginPath();
                ctx.moveTo(tail.x, tail.y);
                ctx.quadraticCurveTo(mid.x, mid.y, head.x, head.y);
                ctx.stroke();

                // Optical bloom + bright pinpoint core
                ctx.fillStyle = "rgba(" + p.color + ", 0.30)";
                ctx.beginPath();
                ctx.arc(head.x, head.y, 6, 0, Math.PI * 2);
                ctx.fill();

                ctx.fillStyle = p.core;
                ctx.beginPath();
                ctx.arc(head.x, head.y, 2.2, 0, Math.PI * 2);
                ctx.fill();
            }

            // 4. Subtle twinkling fiber specular glints
            for (var gIdx = 0; gIdx < glints.length; gIdx++) {
                var gl = glints[gIdx];
                gl.phase += gl.speed;
                var shine = Math.pow(Math.max(0, Math.sin(gl.phase)), 3);
                if (shine < 0.08) continue;

                var gPt = strandPoint(STRANDS[gl.strand], gl.u);
                var arm = gl.size * (1 + shine * 1.6);
                ctx.strokeStyle = "rgba(224, 242, 254, " + (shine * 0.85).toFixed(3) + ")";
                ctx.lineWidth = 1.1;
                ctx.beginPath();
                ctx.moveTo(gPt.x - arm, gPt.y);
                ctx.lineTo(gPt.x + arm, gPt.y);
                ctx.moveTo(gPt.x, gPt.y - arm);
                ctx.lineTo(gPt.x, gPt.y + arm);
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
        initOpticalFiberCanvas();
    });
})();
