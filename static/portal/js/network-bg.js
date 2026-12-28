/* IPMPL NOC AMS — Symmetric Left/Right MPLS Network Data Packet Canvas Animation + Password Toggle */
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
        var leftIndices = [];
        var packets = [];
        var ripples = [];
        var tags = [];
        var maxLinkDist = 230;
        var timeSec = 0;
        var scanOffset = 0;
        var mouse = { x: -9999, y: -9999, active: false, lastBurst: 0 };

        var PACKET_PALETTES = [
            { head: "#38bdf8", trail: "56, 189, 248", label: "MPLS" },
            { head: "#60a5fa", trail: "96, 165, 250", label: "LSP" },
            { head: "#34d399", trail: "52, 211, 153", label: "10G" },
            { head: "#7dd3fc", trail: "125, 211, 252", label: "TX/RX" },
            { head: "#fbbf24", trail: "251, 191, 36", label: "QoS" },
        ];

        function pickPalette() {
            var roll = Math.random();
            if (roll < 0.35) return PACKET_PALETTES[0];
            if (roll < 0.62) return PACKET_PALETTES[1];
            if (roll < 0.82) return PACKET_PALETTES[2];
            if (roll < 0.93) return PACKET_PALETTES[3];
            return PACKET_PALETTES[4];
        }

        function resize() {
            width = window.innerWidth;
            height = window.innerHeight;
            canvas.width = Math.floor(width * dpr);
            canvas.height = Math.floor(height * dpr);
            canvas.style.width = width + "px";
            canvas.style.height = height + "px";
            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

            maxLinkDist = Math.max(165, Math.min(255, Math.floor(Math.min(width, height) * 0.32)));
            buildSymmetricNodes();
        }

        function buildSymmetricNodes() {
            nodes = [];
            leftIndices = [];
            packets = [];
            ripples = [];
            tags = [];

            var cols = width >= 1100 ? 4 : 3;
            var rows = height >= 760 ? 5 : 4;
            var leftMinX = width * 0.04;
            var leftMaxX = width * 0.42;
            var minY = height * 0.07;
            var maxY = height * 0.93;
            var cellW = (leftMaxX - leftMinX) / Math.max(1, cols - 1);
            var cellH = (maxY - minY) / Math.max(1, rows - 1);

            for (var r = 0; r < rows; r++) {
                for (var c = 0; c < cols; c++) {
                    var jitterX = (Math.random() - 0.5) * cellW * 0.42;
                    var jitterY = (Math.random() - 0.5) * cellH * 0.42;
                    var hx = Math.max(24, Math.min(width * 0.44, leftMinX + c * cellW + jitterX));
                    var hy = Math.max(24, Math.min(height - 24, minY + r * cellH + jitterY));
                    var isCore = (r + c) % 3 === 1 && c > 0;
                    var ampX = isCore ? 10 : 16;
                    var ampY = isCore ? 10 : 16;
                    var phaseX = Math.random() * Math.PI * 2;
                    var phaseY = Math.random() * Math.PI * 2;
                    var freqX = 0.35 + Math.random() * 0.35;
                    var freqY = 0.35 + Math.random() * 0.35;

                    var leftIdx = nodes.length;
                    var rightIdx = leftIdx + 1;
                    leftIndices.push(leftIdx);

                    nodes.push({
                        homeX: hx,
                        homeY: hy,
                        x: hx,
                        y: hy,
                        ampX: ampX,
                        ampY: ampY,
                        phaseX: phaseX,
                        phaseY: phaseY,
                        freqX: freqX,
                        freqY: freqY,
                        signX: 1,
                        r: isCore ? 4.8 : 2.9,
                        isCore: isCore,
                        side: "left",
                        mirrorIdx: rightIdx,
                        glow: isCore ? 0.45 : 0,
                        ringAngle: Math.random() * Math.PI * 2,
                    });

                    nodes.push({
                        homeX: width - hx,
                        homeY: hy,
                        x: width - hx,
                        y: hy,
                        ampX: ampX,
                        ampY: ampY,
                        phaseX: phaseX,
                        phaseY: phaseY,
                        freqX: freqX,
                        freqY: freqY,
                        signX: -1,
                        r: isCore ? 4.8 : 2.9,
                        isCore: isCore,
                        side: "right",
                        mirrorIdx: leftIdx,
                        glow: isCore ? 0.45 : 0,
                        ringAngle: Math.random() * Math.PI * 2,
                    });
                }
            }

            // Two symmetric center-spine relay nodes (top & bottom) bridging left <-> right
            var spineYs = [height * 0.08, height * 0.92];
            for (var s = 0; s < spineYs.length; s++) {
                var idx = nodes.length;
                nodes.push({
                    homeX: width * 0.5,
                    homeY: spineYs[s],
                    x: width * 0.5,
                    y: spineYs[s],
                    ampX: 0,
                    ampY: 6,
                    phaseX: 0,
                    phaseY: s * Math.PI,
                    freqX: 0,
                    freqY: 0.45,
                    signX: 1,
                    r: 4.4,
                    isCore: true,
                    side: "center",
                    mirrorIdx: idx,
                    glow: 0.45,
                    ringAngle: s * 1.2,
                });
            }

            // Spawn equal mirrored pairs of packets on BOTH left & right sides
            var pairCount = Math.max(14, Math.min(22, leftIndices.length));
            for (var p = 0; p < pairCount; p++) {
                spawnMirroredPacketPair(leftIndices[p % leftIndices.length], Math.random() * 0.9);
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
                var bothCore = a.isCore && b.isCore;
                var limit = bothCore ? maxLinkDist * 1.45 : maxLinkDist;
                if (dist <= limit) {
                    list.push(j);
                }
            }
            return list;
        }

        function spawnMirroredPacketPair(startLeftIdx, initialProgress) {
            var start =
                typeof startLeftIdx === "number"
                    ? startLeftIdx
                    : leftIndices[Math.floor(Math.random() * leftIndices.length)];
            var neighbors = findNeighbors(start);
            if (!neighbors.length) {
                for (var tries = 0; tries < 8; tries++) {
                    start = leftIndices[Math.floor(Math.random() * leftIndices.length)];
                    neighbors = findNeighbors(start);
                    if (neighbors.length) break;
                }
            }
            if (!neighbors.length) return;

            var target = neighbors[Math.floor(Math.random() * neighbors.length)];
            var palette = pickPalette();
            var speed = 0.011 + Math.random() * 0.012;
            var size = 2.8 + Math.random() * 1.3;
            var progress = typeof initialProgress === "number" ? initialProgress : 0;

            // Left packet
            packets.push({
                from: start,
                to: target,
                t: progress,
                speed: speed,
                palette: palette,
                size: size,
                isPrimary: true,
            });

            // Mirrored right packet (exact symmetrical counterpart)
            var mStart = nodes[start].mirrorIdx;
            var mTarget = nodes[target].mirrorIdx;
            if (mStart !== mTarget) {
                packets.push({
                    from: mStart,
                    to: mTarget,
                    t: progress,
                    speed: speed,
                    palette: palette,
                    size: size,
                    isPrimary: false,
                });
            }
        }

        function spawnSinglePacket(fromIdx) {
            var neighbors = findNeighbors(fromIdx);
            if (!neighbors.length) return;
            var target = neighbors[Math.floor(Math.random() * neighbors.length)];
            packets.push({
                from: fromIdx,
                to: target,
                t: 0,
                speed: 0.014 + Math.random() * 0.01,
                palette: pickPalette(),
                size: 3.1,
                isPrimary: false,
                ephemeral: true,
            });
        }

        function drawFrame(animate) {
            if (animate) {
                timeSec += 0.016;
            }
            ctx.clearRect(0, 0, width, height);

            // 1. Symmetric NOC coordinate grid anchored from viewport center
            ctx.strokeStyle = "rgba(148, 163, 184, 0.045)";
            ctx.lineWidth = 1;
            var gridStep = 60;
            var centerX = width * 0.5;
            ctx.beginPath();
            for (var offset = 0; offset <= centerX + gridStep; offset += gridStep) {
                ctx.moveTo(centerX - offset, 0);
                ctx.lineTo(centerX - offset, height);
                if (offset > 0) {
                    ctx.moveTo(centerX + offset, 0);
                    ctx.lineTo(centerX + offset, height);
                }
            }
            for (var gy = 0; gy < height; gy += gridStep) {
                ctx.moveTo(0, gy);
                ctx.lineTo(width, gy);
            }
            ctx.stroke();

            // 2. Symmetric dual telemetry scan wave sweeping equally left AND right from center
            if (animate) {
                scanOffset += 2.0;
                if (scanOffset > centerX + 200) scanOffset = 0;
            }
            var leftScanX = centerX - scanOffset;
            var rightScanX = centerX + scanOffset;

            var leftGrad = ctx.createLinearGradient(leftScanX - 140, 0, leftScanX + 140, 0);
            leftGrad.addColorStop(0, "rgba(56, 189, 248, 0)");
            leftGrad.addColorStop(0.5, "rgba(56, 189, 248, 0.06)");
            leftGrad.addColorStop(1, "rgba(56, 189, 248, 0)");
            ctx.fillStyle = leftGrad;
            ctx.fillRect(leftScanX - 140, 0, 280, height);

            var rightGrad = ctx.createLinearGradient(rightScanX - 140, 0, rightScanX + 140, 0);
            rightGrad.addColorStop(0, "rgba(56, 189, 248, 0)");
            rightGrad.addColorStop(0.5, "rgba(56, 189, 248, 0.06)");
            rightGrad.addColorStop(1, "rgba(56, 189, 248, 0)");
            ctx.fillStyle = rightGrad;
            ctx.fillRect(rightScanX - 140, 0, 280, height);

            // 3. Smooth bounded symmetric oscillation around each node's home position
            if (animate) {
                for (var i = 0; i < nodes.length; i++) {
                    var n = nodes[i];
                    n.x = n.homeX + Math.sin(timeSec * n.freqX + n.phaseX) * n.ampX * n.signX;
                    n.y = n.homeY + Math.cos(timeSec * n.freqY + n.phaseY) * n.ampY;
                    if (n.glow > 0) n.glow = Math.max(0, n.glow - 0.022);
                    if (n.isCore) n.ringAngle += 0.015 * n.signX;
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
                    if (mdist < 180) {
                        var mAlpha = (1 - mdist / 180) * 0.35;
                        ctx.strokeStyle = "rgba(56, 189, 248, " + mAlpha.toFixed(3) + ")";
                        ctx.lineWidth = 1.1;
                        ctx.beginPath();
                        ctx.moveTo(mouse.x, mouse.y);
                        ctx.lineTo(mn.x, mn.y);
                        ctx.stroke();
                    }
                }
            }

            // 6. Update & draw traveling data packets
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
                        if (tags.length < 10) {
                            tags.push({
                                x: dst.side === "right" ? dst.x - 32 : dst.x + 10,
                                y: dst.y - 10,
                                text: pkt.palette.label,
                                alpha: 0.62,
                                color: pkt.palette.trail,
                            });
                        }
                    }

                    var shouldRespawnPair = pkt.isPrimary && !pkt.ephemeral;
                    var arrivedNode = dst.side === "left" ? pkt.to : dst.mirrorIdx;
                    packets.splice(pIdx, 1);
                    if (shouldRespawnPair) {
                        spawnMirroredPacketPair(
                            nodes[arrivedNode] && nodes[arrivedNode].side === "left"
                                ? arrivedNode
                                : null,
                            0
                        );
                    }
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

                ctx.fillStyle = "rgba(" + pkt.palette.trail + ", 0.34)";
                ctx.beginPath();
                ctx.arc(px, py, pkt.size * 2.6, 0, Math.PI * 2);
                ctx.fill();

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
            if (!reducedMotion && now - mouse.lastBurst > 340 && packets.length < 60) {
                mouse.lastBurst = now;
                for (var i = 0; i < nodes.length; i++) {
                    var dx = nodes[i].x - mouse.x;
                    var dy = nodes[i].y - mouse.y;
                    if (dx * dx + dy * dy < 140 * 140) {
                        spawnSinglePacket(i);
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
