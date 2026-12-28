/* IPMPL NOC AMS — Enhanced MPLS Network Data Packet & Telemetry Canvas Animation + Password Toggle */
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
        var coreIndices = [];
        var packets = [];
        var ripples = [];
        var tags = [];
        var maxLinkDist = 230;
        var frameTick = 0;
        var scanX = -200;
        var mouse = { x: -9999, y: -9999, active: false, lastBurst: 0 };

        var PACKET_PALETTES = [
            { head: "#38bdf8", trail: "56, 189, 248", label: "MPLS" },
            { head: "#60a5fa", trail: "96, 165, 250", label: "LSP" },
            { head: "#34d399", trail: "52, 211, 153", label: "10G" },
            { head: "#7dd3fc", trail: "125, 211, 252", label: "TX/RX" },
            { head: "#fbbf24", trail: "251, 191, 36", label: "QoS" },
        ];

        function resize() {
            width = window.innerWidth;
            height = window.innerHeight;
            canvas.width = Math.floor(width * dpr);
            canvas.height = Math.floor(height * dpr);
            canvas.style.width = width + "px";
            canvas.style.height = height + "px";
            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

            maxLinkDist = Math.max(170, Math.min(255, Math.floor(Math.min(width, height) * 0.31)));
            buildNodes();
        }

        function buildNodes() {
            var area = width * height;
            var targetCount = Math.max(34, Math.min(54, Math.floor(area / 23000)));
            nodes = [];
            coreIndices = [];
            packets = [];
            ripples = [];
            tags = [];

            for (var i = 0; i < targetCount; i++) {
                var isCore = i % 5 === 0;
                if (isCore) coreIndices.push(i);
                nodes.push({
                    x: 24 + Math.random() * Math.max(40, width - 48),
                    y: 24 + Math.random() * Math.max(40, height - 48),
                    vx: (Math.random() - 0.5) * (isCore ? 0.22 : 0.38),
                    vy: (Math.random() - 0.5) * (isCore ? 0.22 : 0.38),
                    r: isCore ? 4.8 : 2.8,
                    isCore: isCore,
                    glow: isCore ? 0.45 : 0,
                    ringAngle: Math.random() * Math.PI * 2,
                });
            }

            var initialPackets = Math.max(28, Math.min(46, Math.floor(targetCount * 0.9)));
            for (var p = 0; p < initialPackets; p++) {
                spawnPacket(null, Math.random() * 0.85);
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
                if (dist <= maxLinkDist || (a.isCore && b.isCore && dist <= maxLinkDist * 1.45)) {
                    list.push(j);
                }
            }
            return list;
        }

        function spawnPacket(fromIdx, initialProgress) {
            if (nodes.length < 2) return;
            var start =
                typeof fromIdx === "number"
                    ? fromIdx
                    : Math.floor(Math.random() * nodes.length);
            var neighbors = findNeighbors(start);
            if (!neighbors.length) {
                for (var tries = 0; tries < 10; tries++) {
                    start = Math.floor(Math.random() * nodes.length);
                    neighbors = findNeighbors(start);
                    if (neighbors.length) break;
                }
            }
            if (!neighbors.length) return;

            var target = neighbors[Math.floor(Math.random() * neighbors.length)];
            // Favor cyan/blue/emerald, occasional amber QoS burst
            var roll = Math.random();
            var palette =
                roll < 0.35
                    ? PACKET_PALETTES[0]
                    : roll < 0.62
                    ? PACKET_PALETTES[1]
                    : roll < 0.82
                    ? PACKET_PALETTES[2]
                    : roll < 0.93
                    ? PACKET_PALETTES[3]
                    : PACKET_PALETTES[4];

            packets.push({
                from: start,
                to: target,
                t: typeof initialProgress === "number" ? initialProgress : 0,
                speed: 0.011 + Math.random() * 0.014,
                palette: palette,
                size: 2.8 + Math.random() * 1.4,
            });
        }

        function drawFrame(animate) {
            frameTick += 1;
            ctx.clearRect(0, 0, width, height);

            // 1. Subtle NOC coordinate grid
            ctx.strokeStyle = "rgba(148, 163, 184, 0.045)";
            ctx.lineWidth = 1;
            var gridStep = 60;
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

            // 2. Soft moving telemetry scan wave across background
            if (animate) {
                scanX += 2.2;
                if (scanX > width + 260) scanX = -260;
            }
            var scanGrad = ctx.createLinearGradient(scanX - 180, 0, scanX + 180, 0);
            scanGrad.addColorStop(0, "rgba(56, 189, 248, 0)");
            scanGrad.addColorStop(0.5, "rgba(56, 189, 248, 0.055)");
            scanGrad.addColorStop(1, "rgba(56, 189, 248, 0)");
            ctx.fillStyle = scanGrad;
            ctx.fillRect(scanX - 180, 0, 360, height);

            // 3. Move router nodes
            if (animate) {
                for (var i = 0; i < nodes.length; i++) {
                    var n = nodes[i];
                    n.x += n.vx;
                    n.y += n.vy;
                    if (n.x < 20 || n.x > width - 20) n.vx *= -1;
                    if (n.y < 20 || n.y > height - 20) n.vy *= -1;
                    if (n.glow > 0) n.glow = Math.max(0, n.glow - 0.022);
                    if (n.isCore) n.ringAngle += 0.015;
                }
            }

            // 4. Draw MPLS backbone & mesh links
            for (var aIdx = 0; aIdx < nodes.length; aIdx++) {
                var a = nodes[aIdx];
                for (var bIdx = aIdx + 1; bIdx < nodes.length; bIdx++) {
                    var b = nodes[bIdx];
                    var dx = a.x - b.x;
                    var dy = a.y - b.y;
                    var dist = Math.sqrt(dx * dx + dy * dy);
                    var bothCore = a.isCore && b.isCore;
                    var limit = bothCore ? maxLinkDist * 1.45 : maxLinkDist;
                    if (dist <= limit) {
                        var ratio = 1 - dist / limit;
                        if (bothCore) {
                            ctx.strokeStyle =
                                "rgba(56, 189, 248, " + (ratio * 0.34).toFixed(3) + ")";
                            ctx.lineWidth = 1.45;
                        } else {
                            ctx.strokeStyle =
                                "rgba(96, 165, 250, " + (ratio * 0.24).toFixed(3) + ")";
                            ctx.lineWidth = 0.95;
                        }
                        ctx.beginPath();
                        ctx.moveTo(a.x, a.y);
                        ctx.lineTo(b.x, b.y);
                        ctx.stroke();
                    }
                }
            }

            // 5. Subtle interactive links to mouse cursor
            if (mouse.active) {
                for (var mIdx = 0; mIdx < nodes.length; mIdx++) {
                    var mn = nodes[mIdx];
                    var mdx = mn.x - mouse.x;
                    var mdy = mn.y - mouse.y;
                    var mdist = Math.sqrt(mdx * mdx + mdy * mdy);
                    if (mdist < 185) {
                        var mAlpha = (1 - mdist / 185) * 0.36;
                        ctx.strokeStyle = "rgba(56, 189, 248, " + mAlpha.toFixed(3) + ")";
                        ctx.lineWidth = 1.1;
                        ctx.beginPath();
                        ctx.moveTo(mouse.x, mouse.y);
                        ctx.lineTo(mn.x, mn.y);
                        ctx.stroke();
                    }
                }
            }

            // 6. Update & draw traveling data packets with luminous comet trails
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
                        alpha: 0.72,
                        color: pkt.palette.trail,
                        speed: 0.85,
                    });
                    if (dst.isCore) {
                        ripples.push({
                            x: dst.x,
                            y: dst.y,
                            r: dst.r + 6,
                            alpha: 0.45,
                            color: pkt.palette.trail,
                            speed: 0.55,
                        });
                        if (tags.length < 8) {
                            tags.push({
                                x: dst.x + 10,
                                y: dst.y - 10,
                                text: pkt.palette.label,
                                alpha: 0.65,
                                color: pkt.palette.trail,
                            });
                        }
                    }
                    var arrivedAt = pkt.to;
                    packets.splice(pIdx, 1);
                    spawnPacket(arrivedAt, 0);
                    continue;
                }

                var px = src.x + (dst.x - src.x) * pkt.t;
                var py = src.y + (dst.y - src.y) * pkt.t;
                var tailT = Math.max(0, pkt.t - 0.22);
                var tx = src.x + (dst.x - src.x) * tailT;
                var ty = src.y + (dst.y - src.y) * tailT;

                var grad = ctx.createLinearGradient(tx, ty, px, py);
                grad.addColorStop(0, "rgba(" + pkt.palette.trail + ", 0)");
                grad.addColorStop(0.65, "rgba(" + pkt.palette.trail + ", 0.55)");
                grad.addColorStop(1, "rgba(" + pkt.palette.trail + ", 1)");

                ctx.strokeStyle = grad;
                ctx.lineWidth = 2.8;
                ctx.lineCap = "round";
                ctx.beginPath();
                ctx.moveTo(tx, ty);
                ctx.lineTo(px, py);
                ctx.stroke();

                // Outer bloom
                ctx.fillStyle = "rgba(" + pkt.palette.trail + ", 0.34)";
                ctx.beginPath();
                ctx.arc(px, py, pkt.size * 2.6, 0, Math.PI * 2);
                ctx.fill();

                // Crisp bright core
                ctx.fillStyle = "#ffffff";
                ctx.beginPath();
                ctx.arc(px, py, pkt.size * 0.6, 0, Math.PI * 2);
                ctx.fill();

                ctx.fillStyle = pkt.palette.head;
                ctx.beginPath();
                ctx.arc(px, py, pkt.size, 0, Math.PI * 2);
                ctx.fill();
            }

            // 7. Expanding arrival pulse ripples
            for (var rIdx = ripples.length - 1; rIdx >= 0; rIdx--) {
                var rip = ripples[rIdx];
                if (animate) {
                    rip.r += rip.speed;
                    rip.alpha -= 0.02;
                }
                if (rip.alpha <= 0) {
                    ripples.splice(rIdx, 1);
                    continue;
                }
                ctx.strokeStyle = "rgba(" + rip.color + ", " + rip.alpha.toFixed(3) + ")";
                ctx.lineWidth = 1.4;
                ctx.beginPath();
                ctx.arc(rip.x, rip.y, rip.r, 0, Math.PI * 2);
                ctx.stroke();
            }

            // 8. Faint telemetry packet hop labels on Core Hubs
            ctx.font = "600 9.5px Consolas, 'Segoe UI', monospace";
            for (var tIdx = tags.length - 1; tIdx >= 0; tIdx--) {
                var tag = tags[tIdx];
                if (animate) {
                    tag.y -= 0.35;
                    tag.alpha -= 0.012;
                }
                if (tag.alpha <= 0) {
                    tags.splice(tIdx, 1);
                    continue;
                }
                ctx.fillStyle = "rgba(" + tag.color + ", " + tag.alpha.toFixed(3) + ")";
                ctx.fillText(tag.text, tag.x, tag.y);
            }

            // 9. Draw router & Core MPLS Hub nodes
            for (var nIdx = 0; nIdx < nodes.length; nIdx++) {
                var node = nodes[nIdx];
                var haloRadius = node.r + 5 + node.glow * 7;
                ctx.fillStyle =
                    "rgba(56, 189, 248, " + (0.16 + node.glow * 0.32).toFixed(3) + ")";
                ctx.beginPath();
                ctx.arc(node.x, node.y, haloRadius, 0, Math.PI * 2);
                ctx.fill();

                if (node.isCore) {
                    // Rotating dashed radar ring on Core MPLS Hubs
                    ctx.save();
                    ctx.translate(node.x, node.y);
                    ctx.rotate(node.ringAngle);
                    ctx.strokeStyle = "rgba(125, 211, 252, 0.42)";
                    ctx.lineWidth = 1.1;
                    ctx.setLineDash([4, 4]);
                    ctx.beginPath();
                    ctx.arc(0, 0, node.r + 6.5, 0, Math.PI * 2);
                    ctx.stroke();
                    ctx.restore();
                }

                ctx.fillStyle = node.isCore ? "#bae6fd" : "#93c5fd";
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

        window.addEventListener("mousemove", function (evt) {
            mouse.x = evt.clientX;
            mouse.y = evt.clientY;
            mouse.active = true;
            var now = Date.now();
            if (!reducedMotion && now - mouse.lastBurst > 320 && packets.length < 56) {
                mouse.lastBurst = now;
                for (var i = 0; i < nodes.length; i++) {
                    var dx = nodes[i].x - mouse.x;
                    var dy = nodes[i].y - mouse.y;
                    if (dx * dx + dy * dy < 140 * 140) {
                        spawnPacket(i, 0);
                        break;
                    }
                }
            }
        });

        window.addEventListener("mouseleave", function () {
            mouse.active = false;
        });

        resize();
        window.addEventListener("resize", resize);
        drawFrame(!reducedMotion);
    }

    document.addEventListener("DOMContentLoaded", function () {
        initPasswordToggle();
        initNetworkCanvas();
    });
})();
