/* IPMPL NOC AMS — Calm Symmetrical Telecom Network Topology Animation + Password Toggle */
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
        var edges = [];
        var routes = [];
        var packets = [];
        var timeSec = 0;
        var dashOffset = 0;

        // Structured 3-tier telecom topology on the left flank (0..1 normalized coords)
        // Automatically mirrored to the right flank for exact left/right symmetry.
        var LEFT_TEMPLATE = [
            // Tier 1: Edge / Access POPs (indices 0..4)
            { x: 0.06, y: 0.14, tier: "edge" },
            { x: 0.05, y: 0.32, tier: "edge" },
            { x: 0.06, y: 0.50, tier: "edge" },
            { x: 0.05, y: 0.68, tier: "edge" },
            { x: 0.06, y: 0.86, tier: "edge" },
            // Tier 2: Aggregation Routers (indices 5..8)
            { x: 0.18, y: 0.21, tier: "agg" },
            { x: 0.19, y: 0.41, tier: "agg" },
            { x: 0.19, y: 0.59, tier: "agg" },
            { x: 0.18, y: 0.79, tier: "agg" },
            // Tier 3: Core MPLS Nodes (indices 9..11)
            { x: 0.32, y: 0.18, tier: "core" },
            { x: 0.31, y: 0.50, tier: "core" },
            { x: 0.32, y: 0.82, tier: "core" },
        ];

        // Clean fixed links within the left flank
        var LEFT_EDGES = [
            // Edge -> Aggregation
            [0, 5, false],
            [1, 5, false],
            [1, 6, false],
            [2, 6, false],
            [2, 7, false],
            [3, 7, false],
            [3, 8, false],
            [4, 8, false],
            // Aggregation vertical ring
            [5, 6, false],
            [6, 7, false],
            [7, 8, false],
            // Aggregation -> Core MPLS
            [5, 9, true],
            [6, 9, false],
            [6, 10, true],
            [7, 10, true],
            [7, 11, false],
            [8, 11, true],
            // Core vertical backbone
            [9, 10, true],
            [10, 11, true],
        ];

        // Predefined calm multi-hop network routes on left flank (each mirrored to right)
        var LEFT_ROUTES = [
            [0, 5, 9, 10, 11],
            [1, 6, 10, 7, 3],
            [4, 8, 11, 10, 9],
            [2, 6, 5, 9, 10],
            [2, 7, 8, 11, 10],
            [3, 7, 6, 5, 0],
            [1, 5, 6, 7, 8, 4],
            [9, 10, 6, 2],
        ];

        function buildTopology() {
            nodes = [];
            edges = [];
            routes = [];
            packets = [];

            var leftCount = LEFT_TEMPLATE.length;

            // Left flank nodes (0 .. leftCount-1)
            for (var i = 0; i < leftCount; i++) {
                var tpl = LEFT_TEMPLATE[i];
                var r = tpl.tier === "core" ? 8.5 : tpl.tier === "agg" ? 6 : 4;
                nodes.push({
                    homeX: width * tpl.x,
                    homeY: height * tpl.y,
                    x: width * tpl.x,
                    y: height * tpl.y,
                    tier: tpl.tier,
                    r: r,
                    phase: i * 0.7,
                    signX: 1,
                    glow: 0,
                });
            }

            // Exact mirrored right flank nodes (leftCount .. 2*leftCount-1)
            for (var j = 0; j < leftCount; j++) {
                var rtpl = LEFT_TEMPLATE[j];
                var rr = rtpl.tier === "core" ? 8.5 : rtpl.tier === "agg" ? 6 : 4;
                nodes.push({
                    homeX: width * (1 - rtpl.x),
                    homeY: height * rtpl.y,
                    x: width * (1 - rtpl.x),
                    y: height * rtpl.y,
                    tier: rtpl.tier,
                    r: rr,
                    phase: j * 0.7,
                    signX: -1,
                    glow: 0,
                });
            }

            // Left + mirrored right edges
            for (var e = 0; e < LEFT_EDGES.length; e++) {
                var edge = LEFT_EDGES[e];
                edges.push({ a: edge[0], b: edge[1], backbone: edge[2] });
                edges.push({ a: edge[0] + leftCount, b: edge[1] + leftCount, backbone: edge[2] });
            }

            // Symmetric horizontal backbone trunks bridging Left Core <-> Right Core (top & bottom)
            edges.push({ a: 9, b: 9 + leftCount, backbone: true });
            edges.push({ a: 11, b: 11 + leftCount, backbone: true });

            // Build mirrored packet streams (8 left + 8 mirrored right = 16 calm packets)
            for (var rIdx = 0; rIdx < LEFT_ROUTES.length; rIdx++) {
                var leftPath = LEFT_ROUTES[rIdx];
                var rightPath = [];
                for (var k = 0; k < leftPath.length; k++) {
                    rightPath.push(leftPath[k] + leftCount);
                }

                var speed = 0.0042 + (rIdx % 3) * 0.0007;
                var startHop = rIdx % (leftPath.length - 1);
                var startT = (rIdx * 0.23) % 1;

                packets.push({
                    path: leftPath,
                    hop: startHop,
                    dir: 1,
                    t: startT,
                    speed: speed,
                });
                packets.push({
                    path: rightPath,
                    hop: startHop,
                    dir: 1,
                    t: startT,
                    speed: speed,
                });
            }

            // Two calm horizontal backbone packets (top left->right, bottom right->left)
            packets.push({
                path: [9, 9 + leftCount],
                hop: 0,
                dir: 1,
                t: 0.15,
                speed: 0.0032,
            });
            packets.push({
                path: [11 + leftCount, 11],
                hop: 0,
                dir: 1,
                t: 0.65,
                speed: 0.0032,
            });
        }

        function resize() {
            width = window.innerWidth;
            height = window.innerHeight;
            canvas.width = Math.floor(width * dpr);
            canvas.height = Math.floor(height * dpr);
            canvas.style.width = width + "px";
            canvas.style.height = height + "px";
            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
            buildTopology();
        }

        function drawFrame(animate) {
            if (animate) {
                timeSec += 0.016;
                dashOffset -= 0.35;
            }
            ctx.clearRect(0, 0, width, height);

            // 1. Subtle symmetric architectural grid
            ctx.strokeStyle = "rgba(148, 163, 184, 0.04)";
            ctx.lineWidth = 1;
            var gridStep = 64;
            var cx = width * 0.5;
            ctx.beginPath();
            for (var off = 0; off <= cx + gridStep; off += gridStep) {
                ctx.moveTo(cx - off, 0);
                ctx.lineTo(cx - off, height);
                if (off > 0) {
                    ctx.moveTo(cx + off, 0);
                    ctx.lineTo(cx + off, height);
                }
            }
            for (var gy = 0; gy < height; gy += gridStep) {
                ctx.moveTo(0, gy);
                ctx.lineTo(width, gy);
            }
            ctx.stroke();

            // 2. Whisper-subtle node breathing drift (±3px, mirrored)
            if (animate) {
                for (var i = 0; i < nodes.length; i++) {
                    var n = nodes[i];
                    n.x = n.homeX + Math.sin(timeSec * 0.55 + n.phase) * 3 * n.signX;
                    n.y = n.homeY + Math.cos(timeSec * 0.45 + n.phase) * 3;
                    if (n.glow > 0) n.glow = Math.max(0, n.glow - 0.018);
                }
            }

            // 3. Draw steady fiber-optic network links
            for (var eIdx = 0; eIdx < edges.length; eIdx++) {
                var e = edges[eIdx];
                var na = nodes[e.a];
                var nb = nodes[e.b];

                ctx.strokeStyle = e.backbone
                    ? "rgba(56, 189, 248, 0.28)"
                    : "rgba(96, 165, 250, 0.18)";
                ctx.lineWidth = e.backbone ? 1.5 : 1;
                ctx.beginPath();
                ctx.moveTo(na.x, na.y);
                ctx.lineTo(nb.x, nb.y);
                ctx.stroke();

                if (e.backbone) {
                    ctx.save();
                    ctx.strokeStyle = "rgba(125, 211, 252, 0.22)";
                    ctx.lineWidth = 1.1;
                    ctx.setLineDash([6, 14]);
                    ctx.lineDashOffset = dashOffset;
                    ctx.beginPath();
                    ctx.moveTo(na.x, na.y);
                    ctx.lineTo(nb.x, nb.y);
                    ctx.stroke();
                    ctx.restore();
                }
            }

            // 4. Advance & draw calm optical-fiber data packets along routes
            for (var pIdx = 0; pIdx < packets.length; pIdx++) {
                var pkt = packets[pIdx];
                var fromIdx = pkt.path[pkt.hop];
                var toIdx = pkt.path[pkt.hop + pkt.dir];
                var src = nodes[fromIdx];
                var dst = nodes[toIdx];
                if (!src || !dst) continue;

                if (animate) {
                    pkt.t += pkt.speed;
                    if (pkt.t >= 1) {
                        pkt.t = 0;
                        dst.glow = 0.75;
                        pkt.hop += pkt.dir;
                        if (pkt.hop >= pkt.path.length - 1) {
                            pkt.dir = -1;
                        } else if (pkt.hop <= 0) {
                            pkt.dir = 1;
                        }
                        fromIdx = pkt.path[pkt.hop];
                        toIdx = pkt.path[pkt.hop + pkt.dir];
                        src = nodes[fromIdx];
                        dst = nodes[toIdx];
                    }
                }

                var px = src.x + (dst.x - src.x) * pkt.t;
                var py = src.y + (dst.y - src.y) * pkt.t;
                var tailT = Math.max(0, pkt.t - 0.14);
                var tx = src.x + (dst.x - src.x) * tailT;
                var ty = src.y + (dst.y - src.y) * tailT;

                var grad = ctx.createLinearGradient(tx, ty, px, py);
                grad.addColorStop(0, "rgba(56, 189, 248, 0)");
                grad.addColorStop(1, "rgba(125, 211, 252, 0.9)");

                ctx.strokeStyle = grad;
                ctx.lineWidth = 2.4;
                ctx.lineCap = "round";
                ctx.beginPath();
                ctx.moveTo(tx, ty);
                ctx.lineTo(px, py);
                ctx.stroke();

                // Soft optical glow + crisp white core dot
                ctx.fillStyle = "rgba(56, 189, 248, 0.28)";
                ctx.beginPath();
                ctx.arc(px, py, 5.5, 0, Math.PI * 2);
                ctx.fill();

                ctx.fillStyle = "#e0f2fe";
                ctx.beginPath();
                ctx.arc(px, py, 2.2, 0, Math.PI * 2);
                ctx.fill();
            }

            // 5. Draw authentic network router / POP nodes
            for (var nIdx = 0; nIdx < nodes.length; nIdx++) {
                var node = nodes[nIdx];

                // Gentle router port-activity halo
                if (node.glow > 0.02 || node.tier === "core") {
                    var haloAlpha = (node.tier === "core" ? 0.12 : 0.05) + node.glow * 0.28;
                    ctx.fillStyle = "rgba(56, 189, 248, " + haloAlpha.toFixed(3) + ")";
                    ctx.beginPath();
                    ctx.arc(node.x, node.y, node.r + 5 + node.glow * 3, 0, Math.PI * 2);
                    ctx.fill();
                }

                // Dark navy router body
                ctx.fillStyle = "#0d2138";
                ctx.beginPath();
                ctx.arc(node.x, node.y, node.r, 0, Math.PI * 2);
                ctx.fill();

                // Crisp outer ring
                ctx.strokeStyle =
                    node.tier === "core"
                        ? "#38bdf8"
                        : node.tier === "agg"
                        ? "#60a5fa"
                        : "#93c5fd";
                ctx.lineWidth = node.tier === "core" ? 1.8 : 1.3;
                ctx.beginPath();
                ctx.arc(node.x, node.y, node.r, 0, Math.PI * 2);
                ctx.stroke();

                // Inner ring on Core MPLS routers
                if (node.tier === "core") {
                    ctx.strokeStyle = "rgba(125, 211, 252, 0.45)";
                    ctx.lineWidth = 1;
                    ctx.beginPath();
                    ctx.arc(node.x, node.y, node.r - 3.2, 0, Math.PI * 2);
                    ctx.stroke();
                }

                // Center router LED indicator
                ctx.fillStyle = node.glow > 0.2 ? "#ffffff" : "#7dd3fc";
                ctx.beginPath();
                ctx.arc(node.x, node.y, node.tier === "core" ? 2.1 : 1.5, 0, Math.PI * 2);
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
