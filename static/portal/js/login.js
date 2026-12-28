/* MPLS NOC AMS — Pixel-Locked Real Fiber Electric Current Animation, Live Clock & Password Toggle */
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

    function initFiberElectricity() {
        var canvas = document.getElementById("network-anim");
        if (!canvas) return;
        var ctx = canvas.getContext("2d");
        if (!ctx) return;

        var reducedMotion =
            window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        if (reducedMotion) return;

        // Natural dimensions of static/portal/img/login-network-bg.jpg
        var IMG_W = 1344;
        var IMG_H = 756;

        // 8 real tracked optical fiber polylines extracted directly from login-network-bg.jpg
        // Coordinates are normalized [u, v] in [0..1] image space.
        var RAW_FIBERS = [
            {
                gold: false,
                pts: [
                    [0.10, 0.643], [0.15, 0.567], [0.20, 0.500], [0.25, 0.450],
                    [0.30, 0.400], [0.35, 0.372], [0.40, 0.336], [0.45, 0.308],
                    [0.50, 0.288], [0.55, 0.255], [0.60, 0.250], [0.65, 0.230],
                    [0.70, 0.213], [0.75, 0.254], [0.80, 0.262], [0.85, 0.273],
                    [0.90, 0.269], [0.925, 0.271],
                ],
            },
            {
                gold: false,
                pts: [
                    [0.075, 0.974], [0.125, 0.819], [0.175, 0.674], [0.225, 0.530],
                    [0.275, 0.447], [0.325, 0.386], [0.375, 0.352], [0.425, 0.320],
                    [0.475, 0.297], [0.525, 0.284], [0.575, 0.265], [0.625, 0.237],
                    [0.675, 0.220], [0.725, 0.233], [0.775, 0.284], [0.825, 0.342],
                    [0.875, 0.361], [0.90, 0.374],
                ],
            },
            {
                gold: false,
                pts: [
                    [0.075, 0.986], [0.125, 0.889], [0.175, 0.770], [0.225, 0.642],
                    [0.275, 0.564], [0.325, 0.500], [0.375, 0.402], [0.425, 0.412],
                    [0.475, 0.399], [0.525, 0.391], [0.575, 0.405], [0.625, 0.422],
                    [0.675, 0.404], [0.725, 0.391], [0.775, 0.415], [0.825, 0.373],
                    [0.875, 0.315], [0.925, 0.215], [0.975, 0.114],
                ],
            },
            {
                gold: false,
                pts: [
                    [0.05, 0.882], [0.10, 0.838], [0.15, 0.782], [0.20, 0.696],
                    [0.25, 0.652], [0.30, 0.615], [0.35, 0.552], [0.40, 0.430],
                    [0.45, 0.399], [0.50, 0.393], [0.55, 0.361], [0.60, 0.332],
                    [0.65, 0.303], [0.70, 0.268], [0.75, 0.224], [0.80, 0.211],
                    [0.85, 0.175], [0.90, 0.201], [0.95, 0.190],
                ],
            },
            {
                gold: true,
                pts: [
                    [0.175, 0.988], [0.225, 0.860], [0.275, 0.764], [0.325, 0.687],
                    [0.375, 0.628], [0.425, 0.584], [0.475, 0.523], [0.525, 0.458],
                    [0.575, 0.431], [0.625, 0.383], [0.675, 0.354], [0.725, 0.321],
                    [0.775, 0.285], [0.825, 0.230], [0.875, 0.173], [0.925, 0.047],
                    [0.95, 0.010],
                ],
            },
            {
                gold: true,
                pts: [
                    [0.20, 0.925], [0.25, 0.795], [0.30, 0.725], [0.35, 0.652],
                    [0.40, 0.604], [0.45, 0.557], [0.50, 0.489], [0.55, 0.442],
                    [0.60, 0.420], [0.65, 0.372], [0.70, 0.340], [0.75, 0.302],
                    [0.80, 0.182], [0.85, 0.091], [0.90, 0.012], [0.95, 0.012],
                ],
            },
            {
                gold: false,
                pts: [
                    [0.075, 0.986], [0.125, 0.958], [0.175, 0.924], [0.225, 0.902],
                    [0.275, 0.855], [0.325, 0.796], [0.375, 0.678], [0.425, 0.623],
                    [0.475, 0.574], [0.525, 0.529], [0.575, 0.503], [0.625, 0.475],
                    [0.675, 0.470], [0.725, 0.456], [0.775, 0.416], [0.825, 0.374],
                    [0.875, 0.312], [0.925, 0.216], [0.975, 0.114],
                ],
            },
            {
                gold: false,
                pts: [
                    [0.175, 0.990], [0.225, 0.989], [0.275, 0.988], [0.325, 0.941],
                    [0.375, 0.875], [0.425, 0.821], [0.475, 0.759], [0.525, 0.691],
                    [0.575, 0.632], [0.625, 0.586], [0.675, 0.550], [0.725, 0.526],
                    [0.775, 0.492], [0.825, 0.443], [0.875, 0.395], [0.925, 0.350],
                    [0.95, 0.320],
                ],
            },
        ];

        var width = 0;
        var height = 0;
        var dpr = Math.min(window.devicePixelRatio || 1, 2);
        var mappedFibers = [];
        var surges = [];
        var bokeh = [];
        var frameCount = 0;
        var t = 0;

        // Exact CSS `background-size: cover; background-position: center center` projection
        function projectFibers() {
            var scale = Math.max(width / IMG_W, height / IMG_H);
            var ox = (width - IMG_W * scale) * 0.5;
            var oy = (height - IMG_H * scale) * 0.5;

            mappedFibers = [];
            for (var i = 0; i < RAW_FIBERS.length; i++) {
                var raw = RAW_FIBERS[i];
                var screenPts = [];
                var cumLen = [0];
                var totalLen = 0;

                for (var j = 0; j < raw.pts.length; j++) {
                    var sx = ox + raw.pts[j][0] * IMG_W * scale;
                    var sy = oy + raw.pts[j][1] * IMG_H * scale;
                    screenPts.push({ x: sx, y: sy });
                    if (j > 0) {
                        var dx = sx - screenPts[j - 1].x;
                        var dy = sy - screenPts[j - 1].y;
                        totalLen += Math.sqrt(dx * dx + dy * dy);
                        cumLen.push(totalLen);
                    }
                }
                mappedFibers.push({
                    gold: raw.gold,
                    pts: screenPts,
                    cumLen: cumLen,
                    totalLen: totalLen,
                });
            }
        }

        // Sample smooth point + unit normal at arc-length fraction s in [0..1]
        function sampleFiber(fiber, s) {
            var clamped = Math.max(0, Math.min(1, s));
            var target = clamped * fiber.totalLen;
            var cum = fiber.cumLen;
            var pts = fiber.pts;

            var lo = 0;
            var hi = cum.length - 1;
            while (lo < hi - 1) {
                var mid = (lo + hi) >> 1;
                if (cum[mid] <= target) lo = mid;
                else hi = mid;
            }

            var segLen = Math.max(0.001, cum[hi] - cum[lo]);
            var frac = (target - cum[lo]) / segLen;
            var p0 = pts[lo];
            var p1 = pts[hi];
            var x = p0.x + (p1.x - p0.x) * frac;
            var y = p0.y + (p1.y - p0.y) * frac;
            var dx = p1.x - p0.x;
            var dy = p1.y - p0.y;
            var inv = 1 / Math.max(0.001, Math.sqrt(dx * dx + dy * dy));
            return { x: x, y: y, nx: -dy * inv, ny: dx * inv };
        }

        function buildJitterArray(count) {
            var arr = [];
            for (var i = 0; i < count; i++) {
                arr.push((Math.random() - 0.5) * 2);
            }
            return arr;
        }

        function seedAnimations() {
            surges = [];
            bokeh = [];

            // 12 staggered live electric current surges coursing directly along the 8 real fibers
            for (var i = 0; i < 12; i++) {
                var fIdx = i % mappedFibers.length;
                var isGold = mappedFibers[fIdx].gold;
                surges.push({
                    fiberIdx: fIdx,
                    s: (i * 0.19) % 1,
                    dir: i % 4 === 3 ? -1 : 1,
                    speed: 0.0052 + (i % 4) * 0.0012,
                    len: 0.14 + (i % 3) * 0.035,
                    gold: isGold,
                    jitter: buildJitterArray(22),
                    sparkAngleA: (Math.random() - 0.5) * 1.4,
                    sparkAngleB: (Math.random() - 0.5) * 1.4,
                });
            }

            // Subtle ambient bokeh orbs matching the photograph's blue & warm-gold depth-of-field
            var bokehColors = ["56, 189, 248", "96, 165, 250", "251, 191, 36"];
            for (var b = 0; b < 18; b++) {
                bokeh.push({
                    x: Math.random() * width,
                    y: Math.random() * height,
                    r: 5 + Math.random() * 14,
                    vx: 0.06 + Math.random() * 0.10,
                    vy: -0.06 - Math.random() * 0.10,
                    alpha: 0.06 + Math.random() * 0.10,
                    phase: Math.random() * Math.PI * 2,
                    color: bokehColors[b % bokehColors.length],
                });
            }
        }

        function resize() {
            width = window.innerWidth;
            height = window.innerHeight;
            canvas.width = Math.floor(width * dpr);
            canvas.height = Math.floor(height * dpr);
            canvas.style.width = width + "px";
            canvas.style.height = height + "px";
            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
            projectFibers();
            seedAnimations();
        }

        function drawFrame() {
            t += 0.016;
            frameCount += 1;
            ctx.clearRect(0, 0, width, height);

            // 1. Subtle ambient bokeh orbs
            ctx.globalCompositeOperation = "source-over";
            for (var bIdx = 0; bIdx < bokeh.length; bIdx++) {
                var bk = bokeh[bIdx];
                bk.x += bk.vx;
                bk.y += bk.vy;
                if (bk.x > width + bk.r * 2) bk.x = -bk.r * 2;
                if (bk.y < -bk.r * 2) bk.y = height + bk.r * 2;

                var bAlpha = bk.alpha * (0.65 + 0.35 * Math.sin(t * 1.1 + bk.phase));
                var bGrad = ctx.createRadialGradient(bk.x, bk.y, 0, bk.x, bk.y, bk.r);
                bGrad.addColorStop(0, "rgba(" + bk.color + ", " + bAlpha.toFixed(3) + ")");
                bGrad.addColorStop(1, "rgba(" + bk.color + ", 0)");
                ctx.fillStyle = bGrad;
                ctx.beginPath();
                ctx.arc(bk.x, bk.y, bk.r, 0, Math.PI * 2);
                ctx.fill();
            }

            // 2. Additive electric current surges flowing directly inside the real glass fibers
            ctx.globalCompositeOperation = "lighter";
            var refreshCrackle = frameCount % 3 === 0;

            for (var sIdx = 0; sIdx < surges.length; sIdx++) {
                var sg = surges[sIdx];
                sg.s += sg.speed * sg.dir;
                if (sg.s > 1.22) sg.s = -0.18;
                if (sg.s < -0.22) sg.s = 1.18;

                if (refreshCrackle) {
                    sg.jitter = buildJitterArray(22);
                    sg.sparkAngleA = (Math.random() - 0.5) * 1.8;
                    sg.sparkAngleB = (Math.random() - 0.5) * 1.8;
                }

                var fiber = mappedFibers[sg.fiberIdx];
                var segSteps = 20;
                var arcPts = [];
                var smoothPts = [];

                for (var k = 0; k <= segSteps; k++) {
                    var frac = k / segSteps; // 0 = tail, 1 = leading electric head
                    var u = sg.s - (1 - frac) * sg.len * sg.dir;
                    if (u < 0 || u > 1) continue;
                    var sample = sampleFiber(fiber, u);
                    smoothPts.push({ x: sample.x, y: sample.y, frac: frac });

                    // Electric crackle amplitude peaks near the head and tapers to 0 at endpoints
                    var env = Math.sin(frac * Math.PI);
                    var amp = env * 2.6;
                    var jVal = sg.jitter[k % sg.jitter.length] * amp;
                    arcPts.push({
                        x: sample.x + sample.nx * jVal,
                        y: sample.y + sample.ny * jVal,
                        frac: frac,
                    });
                }

                if (arcPts.length < 2) continue;

                var first = smoothPts[0];
                var last = smoothPts[smoothPts.length - 1];
                var rgb = sg.gold ? "251, 191, 36" : "56, 189, 248";
                var midRgb = sg.gold ? "254, 240, 138" : "125, 211, 252";

                // Layer A: Wide plasma glow along exact smooth fiber
                var haloGrad = ctx.createLinearGradient(first.x, first.y, last.x, last.y);
                haloGrad.addColorStop(0, "rgba(" + rgb + ", 0)");
                haloGrad.addColorStop(0.55, "rgba(" + rgb + ", 0.34)");
                haloGrad.addColorStop(1, "rgba(" + midRgb + ", 0.55)");

                ctx.strokeStyle = haloGrad;
                ctx.lineWidth = 8.5;
                ctx.lineCap = "round";
                ctx.lineJoin = "round";
                ctx.beginPath();
                for (var a = 0; a < smoothPts.length; a++) {
                    if (a === 0) ctx.moveTo(smoothPts[a].x, smoothPts[a].y);
                    else ctx.lineTo(smoothPts[a].x, smoothPts[a].y);
                }
                ctx.stroke();

                // Layer B: Crisp crackling electric bolt tightly riding the fiber
                var boltGrad = ctx.createLinearGradient(first.x, first.y, last.x, last.y);
                boltGrad.addColorStop(0, "rgba(" + rgb + ", 0)");
                boltGrad.addColorStop(0.45, "rgba(" + rgb + ", 0.85)");
                boltGrad.addColorStop(1, "rgba(255, 255, 255, 0.98)");

                ctx.strokeStyle = boltGrad;
                ctx.lineWidth = 2.1;
                ctx.beginPath();
                for (var c = 0; c < arcPts.length; c++) {
                    if (c === 0) ctx.moveTo(arcPts[c].x, arcPts[c].y);
                    else ctx.lineTo(arcPts[c].x, arcPts[c].y);
                }
                ctx.stroke();

                // Layer C: White-hot inner filament along the leading 60% of the surge
                var hotStart = Math.floor(arcPts.length * 0.4);
                ctx.strokeStyle = "rgba(255, 255, 255, 0.92)";
                ctx.lineWidth = 1.05;
                ctx.beginPath();
                for (var h = hotStart; h < arcPts.length; h++) {
                    if (h === hotStart) ctx.moveTo(arcPts[h].x, arcPts[h].y);
                    else ctx.lineTo(arcPts[h].x, arcPts[h].y);
                }
                ctx.stroke();

                // Leading electric surge head + tiny crackling micro-spark whiskers
                var tip = arcPts[arcPts.length - 1];
                var tipGrad = ctx.createRadialGradient(tip.x, tip.y, 0, tip.x, tip.y, 11);
                tipGrad.addColorStop(0, "rgba(255, 255, 255, 0.95)");
                tipGrad.addColorStop(0.35, "rgba(" + midRgb + ", 0.65)");
                tipGrad.addColorStop(1, "rgba(" + rgb + ", 0)");
                ctx.fillStyle = tipGrad;
                ctx.beginPath();
                ctx.arc(tip.x, tip.y, 11, 0, Math.PI * 2);
                ctx.fill();

                // Tiny crackling electric micro-sparks branching off the surge tip
                ctx.strokeStyle = "rgba(255, 255, 255, 0.65)";
                ctx.lineWidth = 0.9;
                var spLenA = 7;
                var spLenB = 6;
                ctx.beginPath();
                ctx.moveTo(tip.x, tip.y);
                ctx.lineTo(
                    tip.x + Math.cos(sg.sparkAngleA) * spLenA,
                    tip.y + Math.sin(sg.sparkAngleA) * spLenA
                );
                ctx.moveTo(tip.x, tip.y);
                ctx.lineTo(
                    tip.x + Math.cos(sg.sparkAngleB + Math.PI) * spLenB,
                    tip.y + Math.sin(sg.sparkAngleB + Math.PI) * spLenB
                );
                ctx.stroke();
            }

            ctx.globalCompositeOperation = "source-over";
            window.requestAnimationFrame(drawFrame);
        }

        resize();
        window.addEventListener("resize", resize);
        drawFrame();
    }

    document.addEventListener("DOMContentLoaded", function () {
        initPasswordToggle();
        initClock();
        initFiberElectricity();
    });
})();
