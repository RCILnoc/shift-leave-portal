/* IPMPL NOC AMS — Live MPLS Network Data Packet Background Animation + Password Toggle */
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

    function initNetworkCanvas() {
        var canvas = document.getElementById("network-bg");
        if (!canvas) return;
        var ctx = canvas.getContext("2d");
        if (!ctx) return;

        var reducedMotion =
            window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

        var width = 0;
        var height = 0;
        var dpr = Math.min(window.devicePixelRatio || 1, 2);
        var nodes = [];
        var packets = [];
        var ripples = [];
        var maxLinkDist = 210;

        var PACKET_COLORS = [
            { head: "#38bdf8", trail: "56, 189, 248" },
            { head: "#60a5fa", trail: "96, 165, 250" },
            { head: "#34d399", trail: "52, 211, 153" },
        ];

        function resize() {
            width = window.innerWidth;
            height = window.innerHeight;
            canvas.width = Math.floor(width * dpr);
            canvas.height = Math.floor(height * dpr);
            canvas.style.width = width + "px";
            canvas.style.height = height + "px";
            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

            maxLinkDist = Math.max(150, Math.min(235, Math.floor(Math.min(width, height) * 0.28)));
            buildNodes();
        }

        function buildNodes() {
            var area = width * height;
            var targetCount = Math.max(22, Math.min(46, Math.floor(area / 32000)));
            nodes = [];
            packets = [];
            ripples = [];

            for (var i = 0; i < targetCount; i++) {
                var isCore = i % 6 === 0;
                nodes.push({
                    x: Math.random() * width,
                    y: Math.random() * height,
                    vx: (Math.random() - 0.5) * (isCore ? 0.16 : 0.28),
                    vy: (Math.random() - 0.5) * (isCore ? 0.16 : 0.28),
                    r: isCore ? 4.2 : 2.6,
                    isCore: isCore,
                    glow: 0,
                });
            }

            var initialPackets = Math.max(12, Math.floor(targetCount * 0.6));
            for (var p = 0; p < initialPackets; p++) {
                spawnPacket(null);
            }
        }

        function findNeighbors(index) {
            var a = nodes[index];
            var list = [];
            for (var j = 0; j < nodes.length; j++) {
                if (j === index) continue;
                var b = nodes[j];
                var dx = a.x - b.x;
                var dy = a.y - b.y;
                var dist = Math.sqrt(dx * dx + dy * dy);
                if (dist <= maxLinkDist) {
                    list.push(j);
                }
            }
            return list;
        }

        function spawnPacket(fromIdx) {
            if (nodes.length < 2) return;
            var start =
                typeof fromIdx === "number"
                    ? fromIdx
                    : Math.floor(Math.random() * nodes.length);
            var neighbors = findNeighbors(start);
            if (!neighbors.length) {
                for (var tries = 0; tries < 8; tries++) {
                    start = Math.floor(Math.random() * nodes.length);
                    neighbors = findNeighbors(start);
                    if (neighbors.length) break;
                }
            }
            if (!neighbors.length) return;

            var target = neighbors[Math.floor(Math.random() * neighbors.length)];
            var palette = PACKET_COLORS[Math.floor(Math.random() * PACKET_COLORS.length)];
            packets.push({
                from: start,
                to: target,
                t: 0,
                speed: 0.008 + Math.random() * 0.011,
                palette: palette,
            });
        }

        function drawFrame(animate) {
            ctx.clearRect(0, 0, width, height);

            // Subtle NOC grid backdrop
            ctx.strokeStyle = "rgba(148, 163, 184, 0.035)";
            ctx.lineWidth = 1;
            var gridStep = 64;
            ctx.beginPath();
            for (var gx = 0; gx < width; gx += gridStep) {
                ctx.moveTo(gx, 0);
                ctx.lineTo(gx, height);
            }
            for (var gy = 0; gy < height; gy += gridStep) {
                ctx.moveTo(0, gy);
                ctx.lineTo(width, gy);
            }
            ctx.stroke();

            // Update router node positions
            if (animate) {
                for (var i = 0; i < nodes.length; i++) {
                    var n = nodes[i];
                    n.x += n.vx;
                    n.y += n.vy;
                    if (n.x < 24 || n.x > width - 24) n.vx *= -1;
                    if (n.y < 24 || n.y > height - 24) n.vy *= -1;
                    if (n.glow > 0) n.glow = Math.max(0, n.glow - 0.025);
                }
            }

            // Draw MPLS mesh links
            for (var aIdx = 0; aIdx < nodes.length; aIdx++) {
                var a = nodes[aIdx];
                for (var bIdx = aIdx + 1; bIdx < nodes.length; bIdx++) {
                    var b = nodes[bIdx];
                    var dx = a.x - b.x;
                    var dy = a.y - b.y;
                    var dist = Math.sqrt(dx * dx + dy * dy);
                    if (dist <= maxLinkDist) {
                        var alpha = (1 - dist / maxLinkDist) * 0.22;
                        ctx.strokeStyle = "rgba(96, 165, 250, " + alpha.toFixed(3) + ")";
                        ctx.lineWidth = a.isCore && b.isCore ? 1.35 : 0.9;
                        ctx.beginPath();
                        ctx.moveTo(a.x, a.y);
                        ctx.lineTo(b.x, b.y);
                        ctx.stroke();
                    }
                }
            }

            // Update & draw traveling data packets with luminous trails
            for (var pIdx = packets.length - 1; pIdx >= 0; pIdx--) {
                var pkt = packets[pIdx];
                var src = nodes[pkt.from];
                var dst = nodes[pkt.to];
                if (!src || !dst) {
                    packets.splice(pIdx, 1);
                    continue;
                }

                if (animate) {
                    pkt.t += pkt.speed;
                }

                if (pkt.t >= 1) {
                    dst.glow = 1;
                    ripples.push({
                        x: dst.x,
                        y: dst.y,
                        r: dst.r + 2,
                        alpha: 0.55,
                        color: pkt.palette.trail,
                    });
                    var arrivedAt = pkt.to;
                    packets.splice(pIdx, 1);
                    spawnPacket(arrivedAt);
                    continue;
                }

                var px = src.x + (dst.x - src.x) * pkt.t;
                var py = src.y + (dst.y - src.y) * pkt.t;
                var tailT = Math.max(0, pkt.t - 0.16);
                var tx = src.x + (dst.x - src.x) * tailT;
                var ty = src.y + (dst.y - src.y) * tailT;

                var grad = ctx.createLinearGradient(tx, ty, px, py);
                grad.addColorStop(0, "rgba(" + pkt.palette.trail + ", 0)");
                grad.addColorStop(1, "rgba(" + pkt.palette.trail + ", 0.95)");

                ctx.strokeStyle = grad;
                ctx.lineWidth = 2.4;
                ctx.lineCap = "round";
                ctx.beginPath();
                ctx.moveTo(tx, ty);
                ctx.lineTo(px, py);
                ctx.stroke();

                // Packet glowing head
                ctx.fillStyle = pkt.palette.head;
                ctx.beginPath();
                ctx.arc(px, py, 2.7, 0, Math.PI * 2);
                ctx.fill();

                ctx.fillStyle = "rgba(" + pkt.palette.trail + ", 0.28)";
                ctx.beginPath();
                ctx.arc(px, py, 6.5, 0, Math.PI * 2);
                ctx.fill();
            }

            // Arrival pulse ripples
            for (var rIdx = ripples.length - 1; rIdx >= 0; rIdx--) {
                var rip = ripples[rIdx];
                if (animate) {
                    rip.r += 0.65;
                    rip.alpha -= 0.022;
                }
                if (rip.alpha <= 0) {
                    ripples.splice(rIdx, 1);
                    continue;
                }
                ctx.strokeStyle = "rgba(" + rip.color + ", " + rip.alpha.toFixed(3) + ")";
                ctx.lineWidth = 1.2;
                ctx.beginPath();
                ctx.arc(rip.x, rip.y, rip.r, 0, Math.PI * 2);
                ctx.stroke();
            }

            // Draw router nodes
            for (var nIdx = 0; nIdx < nodes.length; nIdx++) {
                var node = nodes[nIdx];
                var haloRadius = node.r + 4 + node.glow * 5;
                ctx.fillStyle =
                    "rgba(56, 189, 248, " + (0.12 + node.glow * 0.25).toFixed(3) + ")";
                ctx.beginPath();
                ctx.arc(node.x, node.y, haloRadius, 0, Math.PI * 2);
                ctx.fill();

                ctx.fillStyle = node.isCore ? "#7dd3fc" : "#93c5fd";
                ctx.beginPath();
                ctx.arc(node.x, node.y, node.r, 0, Math.PI * 2);
                ctx.fill();
            }

            if (animate) {
                window.requestAnimationFrame(function () {
                    drawFrame(true);
                });
            }
        }

        resize();
        window.addEventListener("resize", resize);
        drawFrame(!reducedMotion);
    }

    document.addEventListener("DOMContentLoaded", function () {
        initPasswordToggle();
        initNetworkCanvas();
    });
})();
