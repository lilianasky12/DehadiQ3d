/* DehadiQ -- scroll-driven 3D office.
 *
 * One continuous journey: scroll position -> actor position / rotation / walk cycle ->
 * camera follow -> the desk the actor reaches opens its department panel (data from
 * /api/dept/<name>, scoped to the signed-in user).
 *
 * Sections:  1 config   2 scroll schedule   3 panels (API)   4 3D scene   5 actor
 *            6 loop     7 input             8 boot / fallback / cleanup
 *
 * Real character: put a rigged .glb at static/models/actor.glb (see README); it is
 * picked up automatically, with the built-in low-poly worker used as the fallback.
 */
(function () {
    'use strict';

    var DQ = window.DQ || {};
    var T = DQ.T || {};
    var RTL = DQ.dir === 'rtl';
    function tr(s) { return Object.prototype.hasOwnProperty.call(T, s) ? T[s] : s; }
    function $(id) { return document.getElementById(id); }
    function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
    function fmt(n) { return n == null ? '–' : Number(n).toLocaleString(DQ.lang === 'ur' ? 'ur-PK-u-nu-latn' : 'en-PK'); }
    function clamp(v, a, b) { return Math.min(b, Math.max(a, v)); }
    function smooth(t) { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); }
    function lerpAngle(a, b, k) { var d = Math.atan2(Math.sin(b - a), Math.cos(b - a)); return a + d * k; }

    var ac = ('AbortController' in window) ? new AbortController() : null;      // removes every listener on cleanup
    function on(target, type, fn, opts) {
        var o = Object.assign({}, opts || {}); if (ac) o.signal = ac.signal;
        target.addEventListener(type, fn, o);
    }

    /* ---------------------------------------------------------------- 1 config */
    var isMobile = window.matchMedia('(max-width: 900px)').matches || window.matchMedia('(pointer: coarse)').matches;
    var lowPower = isMobile || (navigator.deviceMemory && navigator.deviceMemory <= 2) || (navigator.hardwareConcurrency && navigator.hardwareConcurrency <= 2);

    // Each station: where the actor stands, where the desk is, accent colour, captions.
    var STATIONS = [
        { id: 'reception',  kicker: 'Reception',                title: 'Welcome to DehadiQ',        icon: '🏢', color: 0x16a34a, stand: [0, 2],     desk: [0, -2.6] },
        { id: 'employers',  kicker: 'Employer Department',      title: 'Employers Dashboard',       icon: '🏢', color: 0x2563eb, stand: [-6, -18],  desk: [-12, -18] },
        { id: 'workers',    kicker: 'Worker Department',        title: 'Workers Dashboard',         icon: '👷', color: 0xf59e0b, stand: [6, -36],   desk: [12, -36] },
        { id: 'jobs',       kicker: 'Job Management Department', title: 'Job Posting & Matching',   icon: '📋', color: 0x7c3aed, stand: [-6, -54],  desk: [-12, -54] },
        { id: 'attendance', kicker: 'Attendance Department',    title: 'Attendance Management',     icon: '🗓️', color: 0x0891b2, stand: [6, -72],   desk: [12, -72] },
        { id: 'payments',   kicker: 'Payment Department',       title: 'Payments & Records',        icon: '💳', color: 0xdb2777, stand: [-6, -90],  desk: [-12, -90] },
        { id: 'insights',   kicker: 'Insights Department',      title: 'Insights & Analytics',      icon: '📊', color: 0x16a34a, stand: [0, -106],  desk: [0, -111] }
    ];
    var ENTRANCE = [0, 12];

    /* ------------------------------------------------------- 2 scroll schedule */
    // Timeline = walk(entrance->S0), dwell(S0), walk(S0->S1), dwell(S1) ... dwell(S6).
    var SCHEDULE = (function () {
        var segs = [], WALK = 1, DWELL = 0.9, i;
        segs.push({ type: 'walk', from: -1, to: 0, w: 0.7 });
        for (i = 0; i < STATIONS.length; i++) {
            segs.push({ type: 'dwell', at: i, w: DWELL });
            if (i < STATIONS.length - 1) segs.push({ type: 'walk', from: i, to: i + 1, w: WALK });
        }
        var total = segs.reduce(function (s, g) { return s + g.w; }, 0), acc = 0;
        segs.forEach(function (g) { g.start = acc / total; acc += g.w; g.end = acc / total; });
        return segs;
    })();
    function segmentAt(p) {
        for (var i = 0; i < SCHEDULE.length; i++) if (p <= SCHEDULE[i].end || i === SCHEDULE.length - 1) return SCHEDULE[i];
    }
    function dwellCenter(idx) {
        for (var i = 0; i < SCHEDULE.length; i++) if (SCHEDULE[i].type === 'dwell' && SCHEDULE[i].at === idx) return (SCHEDULE[i].start + SCHEDULE[i].end) / 2;
        return 0;
    }

    /* ------------------------------------------------------------ 3 panels/API */
    var panelsEl = $('oPanels'), cache = {}, activeIdx = -1, shownIdx = -1, pending = null, panelToken = 0;

    function grid(items) {
        return '<div class="o-grid">' + items.map(function (x) {
            return '<div class="o-stat"><b>' + esc(x[1]) + '</b><span>' + esc(tr(x[0])) + '</span></div>';
        }).join('') + '</div>';
    }
    function heading(t) { return '<div class="o-h">' + esc(tr(t)) + '</div>'; }
    function msg(t) { return '<p class="o-msg">' + esc(tr(t)) + '</p>'; }
    function loginMsg() {
        return '<p class="o-msg">' + esc(tr('Please log in to see your own data.')) + ' <a href="' + esc(DQ.urls.login) + '">' + esc(tr('Login')) + '</a> · <a href="' + esc(DQ.urls.register) + '">' + esc(tr('Register')) + '</a></p>';
    }
    function tag(status) {
        var cls = /reject|cancel|withdraw/.test(status) ? 'bad' : (/pending|recorded|submitted|checked_in/.test(status) ? 'warn' : '');
        return '<span class="o-tag ' + cls + '">' + esc(tr(status)) + '</span>';
    }
    function list(rows, fn) {
        if (!rows || !rows.length) return msg('Nothing to show yet.');
        return '<ul class="o-list">' + rows.map(function (r) { return '<li>' + fn(r) + '</li>'; }).join('') + '</ul>';
    }
    function bars(rows, translateLabel) {
        if (!rows || !rows.length) return msg('Nothing to show yet.');
        var max = Math.max.apply(null, rows.map(function (r) { return r.value; })) || 1;
        return '<div class="o-bars">' + rows.map(function (r) {
            var label = translateLabel === false ? r.label : tr(r.label);
            return '<div class="o-bar"><span title="' + esc(label) + '">' + esc(label) + '</span><i style="width:' + Math.max(4, Math.round(r.value / max * 100)) + '%"></i><span>' + esc(fmt(r.value)) + '</span></div>';
        }).join('') + '</div>';
    }
    function jobRow(j) {
        return '<div><b>' + esc(j.title) + '</b><small>' + esc(j.category) + (j.location ? ' · ' + esc(j.location) : '') + '</small></div>' +
            (j.daily_wage ? '<span class="o-tag">PKR ' + esc(fmt(j.daily_wage)) + '</span>' : (j.status ? tag(j.status) : ''));
    }

    var RENDER = {
        reception: function (r) {
            var d = r.data, s = d.stats;
            var wc = $('oWorkerCount'); if (wc) wc.textContent = fmt(s.workers);
            var u = d.user;
            return u ? '<p class="o-msg">' + esc(tr('Welcome')) + ', <b>' + esc(u.name) + '</b></p>'
                : '<p class="o-msg"><a href="' + esc(DQ.urls.login) + '">' + esc(tr('Login')) + '</a> · <a href="' + esc(DQ.urls.register) + '">' + esc(tr('Register')) + '</a></p>';
        },
        employers: function (r) {
            if (r.restricted) return msg('This area is for employer accounts.');
            var d = r.data;
            if (d.public) return grid([['Total employers', fmt(d.public.employers)], ['Open jobs', fmt(d.public.open_jobs)], ['Available workers', fmt(d.public.available_workers)]]) + loginMsg();
            return grid([['My jobs', fmt(d.counts.my_jobs)], ['All applications', fmt(d.counts.applications)], ['Pending applications', fmt(d.counts.pending)], ['Available workers', fmt(d.counts.available_workers)]]) +
                heading('My posted jobs') + list(d.jobs, function (j) { return '<div><b>' + esc(j.title) + '</b><small>' + esc(j.category) + ' · ' + esc(fmt(j.applicants)) + ' ' + esc(tr('All applications').toLowerCase()) + '</small></div>' + tag(j.status); });
        },
        workers: function (r) {
            var d = r.data;
            if (d.profile) {
                return heading('Worker profile') + list([d.profile], function (p) {
                    return '<div><b>' + esc(p.name) + '</b><small>' + esc(tr('Skill:')) + ' ' + esc(tr(p.skill)) + ' · ' + esc(fmt(p.experience_years)) + ' ' + esc(tr('year(s)')) + ' · ' + esc(p.area) + '</small></div>' + tag(p.availability);
                }) + heading('Matching jobs for your skill') + list(d.matching, jobRow) + heading('My applications') + list(d.applications, function (a) { return '<div><b>' + esc(a.title) + '</b></div>' + tag(a.status); });
            }
            if (d.by_skill) return grid([['Available workers', fmt(d.available_workers)]]) + heading('Workers by skill') + bars(d.by_skill);
            return grid([['Available workers', fmt(d.available_workers)], ['Open jobs', fmt(d.open_jobs)]]) + loginMsg();
        },
        jobs: function (r) {
            var d = r.data, html = grid([['Open jobs', fmt(d.open_jobs)]]);
            if (d.mine) html += heading('Job status') + bars(d.mine);
            if (d.applications) html += heading('Application management') + bars(d.applications);
            return html + heading('Jobs by category') + bars(d.categories) + heading('Latest open jobs') + list(d.latest, jobRow) + (r.authenticated ? '' : loginMsg());
        },
        attendance: function (r) {
            if (!r.authenticated) return loginMsg();
            var d = r.data;
            return grid([['Regular hours', fmt(d.regular_hours)], ['Overtime hours', fmt(d.overtime_hours)]]) + heading('Attendance history') +
                list(d.records, function (a) {
                    return '<div><b>' + esc(a.title) + '</b><small>' + esc(a.other_name) + ' · ' + esc(a.regular_hours) + ' + ' + esc(a.overtime_hours) + ' ' + esc(tr('hrs')) + '</small></div>' + tag(a.status);
                });
        },
        payments: function (r) {
            var d = r.data, g = [['Average daily wage', d.average_wage ? 'PKR ' + fmt(d.average_wage) : '–']];
            if (r.authenticated) { g.push(['Total paid', 'PKR ' + fmt(d.total_paid)], ['Awaiting payment', 'PKR ' + fmt(d.awaiting)]); }
            var html = grid(g);
            if (!r.authenticated) return html + loginMsg();
            return html + heading('Payment records') + list(d.records, function (p) {
                return '<div><b>' + esc(p.title) + '</b><small>' + esc(p.other_name) + ' · PKR ' + esc(fmt(p.amount + p.overtime_amount)) + '</small></div>' + tag(p.status);
            });
        },
        insights: function (r) {
            var d = r.data, s = d.stats, w = d.wages, p = d.performance;
            var html = grid([['Total workers', fmt(s.workers)], ['Total employers', fmt(s.employers)], ['Active jobs', fmt(s.open_jobs)], ['Completed projects', fmt(s.completed_jobs)]]);
            html += heading('Wage statistics') + grid([['Lowest daily wage', w.min ? 'PKR ' + fmt(w.min) : '–'], ['Average daily wage', w.avg ? 'PKR ' + fmt(w.avg) : '–'], ['Highest daily wage', w.max ? 'PKR ' + fmt(w.max) : '–']]);
            html += heading('Jobs by category') + bars(d.jobs_by_category) + heading('Workers by skill') + bars(d.workers_by_skill);
            html += heading('Worker performance') + grid([['Verified attendance records', fmt(p.verified_records)], ['Verified work hours', fmt(p.verified_hours)], ['Average hours per record', fmt(p.avg_hours)]]);
            if (d.top_workers && d.top_workers.length) html += heading('Top workers by verified hours') + bars(d.top_workers, false);
            return html;
        }
    };

    function loadDept(id) {
        var c = cache[id];
        if (c && Date.now() - c.t < 20000) return Promise.resolve(c.r);
        return fetch(DQ.api.replace('__DEPT__', id), { credentials: 'same-origin', headers: { Accept: 'application/json' } })
            .then(function (res) { if (!res.ok) throw new Error(res.status); return res.json(); })
            .then(function (r) { cache[id] = { t: Date.now(), r: r }; return r; });
    }
    function fillPanel(id, body) {
        var token = ++panelToken;
        body.innerHTML = '<div class="o-skel"></div>';
        loadDept(id).then(function (r) { if (token === panelToken || body.dataset.noToken) body.innerHTML = RENDER[id](r); })
            .catch(function () { body.innerHTML = msg('Could not load data. Try again.'); });
    }
    function showPanel(idx) {
        if (idx === shownIdx) return;
        shownIdx = idx;
        var all = panelsEl.querySelectorAll('.o-panel');
        Array.prototype.forEach.call(all, function (el) {
            var match = idx >= 0 && el.dataset.panel === STATIONS[idx].id;
            if (match) {
                el.hidden = false;
                fillPanel(STATIONS[idx].id, el.querySelector('[data-body]'));
                if (window.gsap) gsap.fromTo(el, { opacity: 0, y: 24, scale: .97 }, { opacity: 1, y: 0, scale: 1, duration: .45, ease: 'power3.out', clearProps: 'transform' });
            } else el.hidden = true;
        });
    }
    // Only open a panel once the actor has really settled at a desk (not while scrolling past it).
    function requestPanel(idx) {
        if (idx === activeIdx) return;
        activeIdx = idx;
        clearTimeout(pending);
        if (idx < 0) { showPanel(-1); return; }
        pending = setTimeout(function () { if (activeIdx === idx) showPanel(idx); }, shownIdx === -1 ? 120 : 220);
    }

    /* ------------------------------------------------------- UI chrome updates */
    var menuBtns = document.querySelectorAll('#oMenu button, #oDock button'), dotsEl = $('oDots'), dots = [];
    STATIONS.forEach(function (s, i) {
        var li = document.createElement('li'); li.title = tr(s.kicker); on(li, 'click', function () { goTo(i); });
        dotsEl.appendChild(li); dots.push(li);
    });
    var captionIdx = -2, capEl = $('oCaption');
    function setActiveUi(i) {
        Array.prototype.forEach.call(menuBtns, function (b) { b.classList.toggle('is-active', b.dataset.goto === STATIONS[i].id); });
        dots.forEach(function (d, k) { d.classList.toggle('is-active', k === i); });
        if (i !== captionIdx) {
            captionIdx = i;
            $('oCapKicker').textContent = tr(STATIONS[i].kicker);
            $('oCapTitle').textContent = tr(STATIONS[i].title);
            $('oCapHint').textContent = tr(i === 0 ? 'Scroll to walk through the office' : 'Drag to look around · Scroll to walk');
            if (window.gsap) gsap.fromTo(capEl, { y: -8, opacity: .4 }, { y: 0, opacity: 1, duration: .35, clearProps: 'transform' });
        }
    }
    function maxScroll() { return Math.max(1, document.documentElement.scrollHeight - window.innerHeight); }
    function goTo(i) {
        i = typeof i === 'string' ? STATIONS.map(function (s) { return s.id; }).indexOf(i) : i;
        if (i < 0) return;
        var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        window.scrollTo({ top: dwellCenter(i) * maxScroll(), behavior: reduce ? 'auto' : 'smooth' });
    }
    Array.prototype.forEach.call(document.querySelectorAll('[data-goto]'), function (b) { on(b, 'click', function () { goTo(b.dataset.goto); }); });

    /* ---------------------------------------------------------------- 4 scene */
    var S = {};   // renderer, scene, camera, actor ... (filled by buildScene)

    function canvasTex(w, h, draw) {
        var c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h);
        var t = new THREE.CanvasTexture(c); t.anisotropy = 4; return t;
    }
    function roundRect(g, x, y, w, h, r) { g.beginPath(); g.moveTo(x + r, y); g.arcTo(x + w, y, x + w, y + h, r); g.arcTo(x + w, y + h, x, y + h, r); g.arcTo(x, y + h, x, y, r); g.arcTo(x, y, x + w, y, r); g.closePath(); }
    function hex(c) { return '#' + ('000000' + c.toString(16)).slice(-6); }
    var FONT = '"Noto Naskh Arabic", "Segoe UI", Tahoma, Arial, sans-serif';

    function signTexture(station) {
        return canvasTex(768, 256, function (g, w, h) {
            g.fillStyle = '#0f2a1b'; roundRect(g, 0, 0, w, h, 36); g.fill();
            g.fillStyle = hex(station.color); g.fillRect(0, h - 22, w, 22);
            g.fillStyle = '#ffffff'; g.textAlign = 'center'; g.textBaseline = 'middle';
            g.font = '700 64px ' + FONT; g.fillText(station.icon, w / 2, 70);
            g.font = '700 44px ' + FONT; g.fillText(tr(station.title), w / 2, 150);
            g.font = '500 28px ' + FONT; g.fillStyle = '#9ee9b8'; g.fillText(tr(station.kicker), w / 2, 205);
        });
    }
    function floorTexture() {
        var t = canvasTex(512, 512, function (g, w, h) {
            g.fillStyle = '#d9c7a8'; g.fillRect(0, 0, w, h);
            for (var i = 0; i < 8; i++) {            // oak planks
                var shade = 205 + Math.floor(Math.random() * 28);
                g.fillStyle = 'rgb(' + shade + ',' + (shade - 22) + ',' + (shade - 58) + ')';
                g.fillRect(0, i * 64, w, 62);
                g.fillStyle = 'rgba(80,55,30,.35)'; g.fillRect(0, i * 64 + 62, w, 2);
                g.fillRect(((i * 173) % 480) + 8, i * 64, 2, 62);
            }
        });
        t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(10, 22); return t;
    }
    var mats = {};
    function M(color, opts) { var k = color + JSON.stringify(opts || {}); return mats[k] || (mats[k] = new THREE.MeshStandardMaterial(Object.assign({ color: color, roughness: .7, metalness: .05 }, opts || {}))); }
    function box(w, h, d, mat, x, y, z, parent, shadow) {
        var m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat); m.position.set(x || 0, y || 0, z || 0);
        m.castShadow = shadow !== false; m.receiveShadow = true; if (parent) parent.add(m); return m;
    }
    function plant(x, z, s) {
        var g = new THREE.Group(); s = s || 1;
        var pot = new THREE.Mesh(new THREE.CylinderGeometry(.34 * s, .26 * s, .55 * s, 12), M(0xf1f1ee)); pot.position.y = .28 * s; pot.castShadow = true; g.add(pot);
        for (var i = 0; i < 5; i++) {
            var leaf = new THREE.Mesh(new THREE.SphereGeometry((.38 - i * .03) * s, 8, 8), M(i % 2 ? 0x2f8f4e : 0x3fae60));
            leaf.position.set(Math.sin(i * 2.4) * .22 * s, (.8 + i * .26) * s, Math.cos(i * 2.4) * .22 * s); leaf.castShadow = true; g.add(leaf);
        }
        g.position.set(x, 0, z); S.scene.add(g);
    }
    function chair(parent, x, z, rotY) {
        var g = new THREE.Group();
        box(.7, .1, .7, M(0x2b3a31), 0, .55, 0, g); box(.7, .8, .1, M(0x2b3a31), 0, 1, -.33, g);
        var pole = new THREE.Mesh(new THREE.CylinderGeometry(.05, .05, .5, 8), M(0x555b57)); pole.position.y = .27; g.add(pole);
        g.position.set(x, 0, z); g.rotation.y = rotY || 0; parent.add(g);
    }

    function buildDesk(i) {
        var st = STATIONS[i], g = new THREE.Group();
        var dx = st.stand[0] - st.desk[0], dz = st.stand[1] - st.desk[1];
        g.position.set(st.desk[0], 0, st.desk[1]);
        g.rotation.y = Math.atan2(dx, dz);                // local +z points to the actor
        g.userData.station = i;
        var accent = new THREE.MeshStandardMaterial({ color: st.color, emissive: st.color, emissiveIntensity: .15, roughness: .4 });
        if (i === 0) {                                      // reception counter
            box(7, 1.1, 1.5, M(0xf5f6f4), 0, .55, 0, g);
            box(7.05, .12, 1.6, M(0xffffff), 0, 1.14, 0, g);
            box(6.9, .14, .06, accent, 0, .45, .78, g, false);
            box(.1, 1, 1.4, M(0x2b3a31), -3.5, .5, 0, g); box(.1, 1, 1.4, M(0x2b3a31), 3.5, .5, 0, g);
            var back = new THREE.Mesh(new THREE.PlaneGeometry(9, 3.4), new THREE.MeshBasicMaterial({ map: signTexture(st) })); back.position.set(0, 3.2, -3); back.rotation.y = 0; g.add(back);
        } else {
            box(3.4, .09, 1.6, M(0xffffff), 0, 1.0, 0, g);                      // table top
            box(.08, 1, 1.4, M(0x2b3a31), -1.6, .5, 0, g); box(.08, 1, 1.4, M(0x2b3a31), 1.6, .5, 0, g);
            box(3.3, .1, .06, accent, 0, .9, .78, g, false);                    // glowing edge
            box(.9, .6, .06, M(0x111815), .9, 1.42, -.1, g);                    // monitor
            var scr = new THREE.Mesh(new THREE.PlaneGeometry(.82, .52), new THREE.MeshBasicMaterial({ color: st.color })); scr.position.set(.9, 1.42, -.065); scr.rotation.y = Math.PI; g.add(scr);
            box(.7, .03, .25, M(0x222a26), -.5, 1.06, .2, g);                    // keyboard
            chair(g, 0, -1.25, Math.PI);
            var wall = new THREE.Mesh(new THREE.PlaneGeometry(4.6, 1.55), new THREE.MeshBasicMaterial({ map: signTexture(st) })); wall.position.set(0, 3.4, -2.2); g.add(wall);
            box(.14, 3.6, .14, M(0x2b3a31), -2.2, 1.8, -2.2, g); box(.14, 3.6, .14, M(0x2b3a31), 2.2, 1.8, -2.2, g);
            var staff = makeHuman({ shirt: 0xf1f5f2, vest: null, pants: 0x2d3b4d, hat: null, hair: 0x1c1410, skin: 0xb98363 });
            staff.root.position.set(0, .12, -1.25); staff.root.rotation.y = Math.PI; staff.setSeated(); g.add(staff.root);
            var rug = new THREE.Mesh(new THREE.PlaneGeometry(5, 4.2), new THREE.MeshStandardMaterial({ color: st.color, transparent: true, opacity: .18, roughness: 1 }));
            rug.rotation.x = -Math.PI / 2; rug.position.set(0, .012, .4); rug.receiveShadow = true; g.add(rug);
        }
        var ring = new THREE.Mesh(new THREE.RingGeometry(1.0, 1.18, 40), new THREE.MeshBasicMaterial({ color: st.color, transparent: true, opacity: 0 }));
        ring.rotation.x = -Math.PI / 2; ring.position.set(st.stand[0], .03, st.stand[1]); S.scene.add(ring);
        S.scene.add(g);
        return { group: g, accent: accent, ring: ring, color: new THREE.Color(st.color) };
    }

    function buildEnvironment() {
        var sc = S.scene, i, len = 150, cz = -52;
        var floor = new THREE.Mesh(new THREE.PlaneGeometry(64, len), new THREE.MeshStandardMaterial({ map: floorTexture(), roughness: .75 }));
        floor.rotation.x = -Math.PI / 2; floor.position.set(0, 0, cz); floor.receiveShadow = true; sc.add(floor);
        var glass = new THREE.MeshStandardMaterial({ color: 0x9fd4e8, transparent: true, opacity: .28, roughness: .08, metalness: .2 });
        var wallMat = M(0xf3f5f2);
        [-1, 1].forEach(function (side) {                  // long walls: glass panes between white piers
            box(.4, .6, len, wallMat, side * 32, .3, cz, sc, false);
            var pane = new THREE.Mesh(new THREE.BoxGeometry(.1, 5, len), glass); pane.position.set(side * 32, 3.1, cz); sc.add(pane);
            for (i = 0; i < 9; i++) box(.5, 6, .5, wallMat, side * 32, 3, 10 - i * 18, sc);
            box(.6, .4, len, wallMat, side * 32, 6.1, cz, sc, false);
        });
        var endWall = box(64, 7, .5, wallMat, 0, 3.5, -123, sc); endWall.receiveShadow = true;
        var logo = new THREE.Mesh(new THREE.PlaneGeometry(14, 3.2), new THREE.MeshBasicMaterial({ map: canvasTex(1024, 232, function (g, w, h) {
            g.fillStyle = 'rgba(255,255,255,0)'; g.clearRect(0, 0, w, h); g.fillStyle = '#16a34a'; g.font = '800 150px ' + FONT; g.textAlign = 'center'; g.textBaseline = 'middle';
            g.fillText('Dehadi', w / 2 - 110, h / 2 + 6); g.fillStyle = '#14532d'; g.fillText('Q', w / 2 + 232, h / 2 + 6);
        }), transparent: true })); logo.position.set(0, 4.3, -122.7); sc.add(logo);
        for (i = 0; i < 8; i++) { plant(-28, 8 - i * 18, 1.1); plant(28, -1 - i * 18, 1.1); }
        // central reception rug + simple partitions for depth
        for (i = 1; i < STATIONS.length; i++) {
            var sx = STATIONS[i].desk[0] < 0 ? -1 : 1;
            if (STATIONS[i].desk[0] !== 0) box(.12, 2.2, 7, M(0xcfd8d2), sx * 16, 1.1, STATIONS[i].desk[1], sc);
        }
        // lights
        sc.add(new THREE.HemisphereLight(0xffffff, 0xcfc7b8, .85));
        var sun = new THREE.DirectionalLight(0xfff4e0, .95); sun.position.set(14, 26, 18);
        if (S.shadows) { sun.castShadow = true; sun.shadow.mapSize.set(lowPower ? 512 : 1024, lowPower ? 512 : 1024); var c = sun.shadow.camera; c.left = -24; c.right = 24; c.top = 24; c.bottom = -24; c.near = 1; c.far = 80; sun.shadow.bias = -.0004; }
        sc.add(sun); sc.add(sun.target); S.sun = sun;
        S.spot = new THREE.PointLight(0x22c55e, 0, 16, 1.6); S.spot.position.set(0, 3.5, 0); sc.add(S.spot);   // one light that follows the active desk
        S.desks = STATIONS.map(function (s, k) { return buildDesk(k); });
        S.pick = S.desks.map(function (d) { return d.group; });
    }

    /* ---------------------------------------------------------------- 5 actor */
    function makeHuman(o) {
        var root = new THREE.Group(), body = new THREE.Group(); root.add(body);
        var skin = M(o.skin || 0xc68e6a);
        function limb(w, h, mat, x, y) { var pv = new THREE.Group(); pv.position.set(x, y, 0); var m = box(w, h, w, mat, 0, -h / 2, 0, pv); return pv; }
        var legL = limb(.2, .85, M(o.pants), -.13, .9), legR = limb(.2, .85, M(o.pants), .13, .9);
        body.add(legL, legR);
        box(.2, .12, .3, M(0x2a2a2a), -.13, .06, .04, body); box(.2, .12, .3, M(0x2a2a2a), .13, .06, .04, body);
        var torso = new THREE.Group(); torso.position.y = 0; body.add(torso);
        box(.5, .62, .28, M(o.shirt), 0, 1.22, 0, torso);
        if (o.vest) {
            box(.54, .6, .32, M(o.vest, { roughness: .6 }), 0, 1.23, 0, torso);
            box(.56, .06, .34, M(0xe8efe9, { emissive: 0x777777 }), 0, 1.1, 0, torso, false);
            box(.56, .06, .34, M(0xe8efe9, { emissive: 0x777777 }), 0, 1.38, 0, torso, false);
            var tex = canvasTex(256, 128, function (g, w, h) { g.fillStyle = '#ffffff'; g.font = '700 54px ' + FONT; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText('DehadiQ', w / 2, h / 2); });
            var logoPl = new THREE.Mesh(new THREE.PlaneGeometry(.42, .21), new THREE.MeshBasicMaterial({ map: tex, transparent: true })); logoPl.position.set(0, 1.26, -.165); logoPl.rotation.y = Math.PI; torso.add(logoPl);
        }
        var armL = limb(.14, .6, M(o.shirt), -.34, 1.5), armR = limb(.14, .6, M(o.shirt), .34, 1.5);
        torso.add(armL, armR);
        box(.13, .13, .13, skin, 0, -.64, 0, armL); box(.13, .13, .13, skin, 0, -.64, 0, armR);
        var head = new THREE.Group(); head.position.set(0, 1.72, 0); torso.add(head);
        var skull = new THREE.Mesh(new THREE.SphereGeometry(.17, 16, 14), skin); skull.castShadow = true; head.add(skull);
        var hair = new THREE.Mesh(new THREE.SphereGeometry(.18, 14, 10, 0, Math.PI * 2, 0, Math.PI * .55), M(o.hair || 0x1c1410)); hair.position.y = .02; head.add(hair);
        if (o.hat) { var hat = new THREE.Mesh(new THREE.SphereGeometry(.2, 16, 10, 0, Math.PI * 2, 0, Math.PI * .5), M(o.hat)); hat.position.y = .06; hat.castShadow = true; head.add(hat);
            var brim = new THREE.Mesh(new THREE.CylinderGeometry(.22, .22, .02, 16), M(o.hat)); brim.position.y = .06; head.add(brim); }
        var seated = false;
        return {
            root: root, body: body,
            setSeated: function () { seated = true; legL.rotation.x = legR.rotation.x = -Math.PI / 2; legL.position.y = legR.position.y = .62; body.position.y = -.05; armL.rotation.x = armR.rotation.x = -.9; },
            // phase = walk-cycle angle, amp 0..1 = how strongly it walks, t = clock (idle breathing)
            pose: function (phase, amp, t) {
                if (seated) return;
                var s = Math.sin(phase) * amp;
                legL.rotation.x = s * .75; legR.rotation.x = -s * .75;
                armL.rotation.x = -s * .6; armR.rotation.x = s * .6;
                body.position.y = Math.abs(Math.cos(phase)) * .045 * amp;
                torso.rotation.z = Math.sin(phase) * .03 * amp;
                torso.rotation.x = Math.sin(t * 1.6) * .006 * (1 - amp) + .05 * amp;
                head.rotation.y = Math.sin(t * .7) * .12 * (1 - amp);
            }
        };
    }

    function buildActor() {
        S.actor = { root: new THREE.Group(), human: null, mixer: null, clips: null, phase: 0, amp: 0, heading: Math.PI, pos: new THREE.Vector3(ENTRANCE[0], 0, ENTRANCE[1]) };
        S.actor.human = makeHuman({ shirt: 0xd9e2ec, vest: 0x22c55e, pants: 0x31507a, hat: 0x16a34a, hair: 0x1c1410, skin: 0xc68e6a });
        S.actor.root.add(S.actor.human.root);
        S.scene.add(S.actor.root);
        // Optional real character: static/models/actor.glb (animated clips named like "Walk" / "Idle").
        if (!DQ.actorModel) return Promise.resolve();
        return fetch(DQ.actorModel, { method: 'HEAD' }).then(function (r) {
            if (!r.ok) return;
            return new Promise(function (resolve) {
                var s = document.createElement('script');
                s.src = 'https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/loaders/GLTFLoader.js';
                s.onload = function () {
                    new THREE.GLTFLoader().load(DQ.actorModel, function (gltf) {
                        var m = gltf.scene, bb = new THREE.Box3().setFromObject(m), h = bb.max.y - bb.min.y || 1;
                        m.scale.setScalar(1.75 / h); m.position.y = -bb.min.y * (1.75 / h);
                        m.traverse(function (o) { if (o.isMesh) { o.castShadow = true; } });
                        S.actor.root.remove(S.actor.human.root); S.actor.human = null; S.actor.root.add(m);
                        if (gltf.animations && gltf.animations.length) {
                            S.actor.mixer = new THREE.AnimationMixer(m); S.actor.clips = {};
                            gltf.animations.forEach(function (c) {
                                var key = /walk|run/i.test(c.name) ? 'walk' : (/idle|stand|breath/i.test(c.name) ? 'idle' : null);
                                if (key) S.actor.clips[key] = S.actor.mixer.clipAction(c);
                            });
                            if (!S.actor.clips.walk && gltf.animations[0]) S.actor.clips.walk = S.actor.mixer.clipAction(gltf.animations[0]);
                            Object.keys(S.actor.clips).forEach(function (k) { S.actor.clips[k].play(); S.actor.clips[k].setEffectiveWeight(k === 'idle' ? 1 : 0); });
                        }
                        resolve();
                    }, undefined, function () { resolve(); });
                };
                s.onerror = function () { resolve(); };
                document.head.appendChild(s);
            });
        }).catch(function () { /* no custom model: keep the built-in worker */ });
    }

    /* ----------------------------------------------------------------- 6 loop */
    var pTarget = 0, pSmooth = 0;
    var cam = { yaw: 0, pitch: 0, drag: 0, dragPitch: 0, lastDrag: 0, mx: 0, my: 0, shiftX: 0, shiftY: 0, look: null, pos: null };
    var curves = [], clock = null, running = false, raf = 0, lastTs = 0, minDelta = lowPower ? 1000 / 30 : 0, reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    function buildCurves() {
        var pts = [ENTRANCE].concat(STATIONS.map(function (s) { return s.stand; }));
        for (var i = 0; i < pts.length - 1; i++) {
            var a = new THREE.Vector3(pts[i][0], 0, pts[i][1]), b = new THREE.Vector3(pts[i + 1][0], 0, pts[i + 1][1]);
            var mid = a.clone().add(b).multiplyScalar(.5), dir = b.clone().sub(a).normalize();
            var perp = new THREE.Vector3(-dir.z, 0, dir.x).multiplyScalar(i === 0 ? 0 : (i % 2 ? 3.2 : -3.2));
            curves.push(new THREE.QuadraticBezierCurve3(a, mid.add(perp), b));
        }
    }
    function actorTarget(p) {
        var seg = segmentAt(p), out = { pos: new THREE.Vector3(), heading: 0, dwell: -1, dwellT: 0 };
        if (seg.type === 'walk') {
            var s = smooth((p - seg.start) / (seg.end - seg.start)), curve = curves[seg.to];   // curve index: 0 = entrance->S0
            out.pos.copy(curve.getPoint(s));
            var tg = curve.getTangent(s); out.heading = Math.atan2(tg.x, tg.z);
        } else {
            var st = STATIONS[seg.at];
            out.pos.set(st.stand[0], 0, st.stand[1]);
            out.heading = Math.atan2(st.desk[0] - st.stand[0], st.desk[1] - st.stand[1]);
            out.dwell = seg.at; out.dwellT = (p - seg.start) / (seg.end - seg.start);
        }
        return out;
    }

    function update(dt, t) {
        var a = S.actor, k = reduceMotion ? 1 : 1 - Math.exp(-dt * 5.5);
        pSmooth += (pTarget - pSmooth) * k;
        if (Math.abs(pTarget - pSmooth) < 1e-5) pSmooth = pTarget;
        var tg = actorTarget(pSmooth), prev = a.pos.clone();
        a.pos.copy(tg.pos);
        var moved = a.pos.distanceTo(prev), speed = dt > 0 ? moved / dt : 0;
        a.amp += (clamp(speed / 2.2, 0, 1) - a.amp) * (1 - Math.exp(-dt * 9));
        a.phase += moved * 3.3;
        a.heading = lerpAngle(a.heading, tg.heading, 1 - Math.exp(-dt * (tg.dwell >= 0 ? 4 : 8)));
        a.root.position.copy(a.pos); a.root.rotation.y = a.heading;
        if (a.human) a.human.pose(a.phase, a.amp, t);
        if (a.mixer) {
            if (a.clips.walk) a.clips.walk.setEffectiveWeight(a.amp); if (a.clips.idle) a.clips.idle.setEffectiveWeight(1 - a.amp);
            a.mixer.update(dt * (a.clips.idle ? 1 : (.3 + a.amp)));
        }

        // which desk is the actor at? (only while it has stopped there)
        var at = tg.dwell >= 0 && a.amp < .25 && tg.dwellT > .08 ? tg.dwell : -1;
        requestPanel(at);
        var seg = segmentAt(pSmooth), idx = seg.type === 'dwell' ? seg.at : seg.to;
        setActiveUi(clamp(idx, 0, STATIONS.length - 1));
        $('oHero').classList.toggle('is-hidden', pSmooth > .045);

        // desk highlight: glow on the active desk, ring pulse, one light moves over to it
        S.desks.forEach(function (d, i) {
            var on_ = i === at, target = on_ ? .9 + Math.sin(t * 3) * .25 : .12;
            d.accent.emissiveIntensity += (target - d.accent.emissiveIntensity) * (1 - Math.exp(-dt * 6));
            d.ring.material.opacity += ((on_ ? .55 + Math.sin(t * 3) * .25 : 0) - d.ring.material.opacity) * (1 - Math.exp(-dt * 6));
            d.ring.scale.setScalar(1 + (on_ ? Math.sin(t * 3) * .06 : 0));
        });
        var focus = at >= 0 ? S.desks[at] : null;
        if (focus) { S.spot.color.lerp(focus.color, .12); S.spot.position.lerp(new THREE.Vector3(STATIONS[at].desk[0] * .85 + STATIONS[at].stand[0] * .15, 3.6, STATIONS[at].desk[1] * .85 + STATIONS[at].stand[1] * .15), .12); }
        S.spot.intensity += ((focus ? 1.4 : 0) - S.spot.intensity) * (1 - Math.exp(-dt * 5));

        // camera: elevated three-quarter follow view + optional drag orbit + mouse parallax
        if (!cam.drag && performance.now() - cam.lastDrag > 1800) { cam.yaw *= 1 - Math.exp(-dt * 1.6); cam.pitch *= 1 - Math.exp(-dt * 1.6); }
        var yaw = cam.yaw + cam.mx * .10, pitch = clamp(cam.pitch + cam.my * .05, -.35, .45);
        var dist = isMobile ? 17 : 14.5, baseYaw = at >= 0 ? .55 : .35;
        var ox = Math.sin(baseYaw + yaw) * dist, oz = Math.cos(baseYaw + yaw) * dist, oy = (isMobile ? 10.5 : 8.6) + pitch * 8;
        var want = new THREE.Vector3(a.pos.x + ox * (RTL ? -1 : 1), oy, a.pos.z + oz);
        var look = new THREE.Vector3(a.pos.x, 1.4, a.pos.z - 1.5);
        if (!cam.pos) { cam.pos = want.clone(); cam.look = look.clone(); }
        var ck = reduceMotion ? 1 : 1 - Math.exp(-dt * 3.2);
        cam.pos.lerp(want, ck); cam.look.lerp(look, ck);
        S.camera.position.copy(cam.pos); S.camera.lookAt(cam.look);

        // slide the scene aside so the actor stays visible next to the open panel
        var W = S.w, H = S.h, panelOpen = shownIdx >= 0 && at >= 0;
        var tx = panelOpen && !isMobile ? (RTL ? -1 : 1) * Math.min(220, W * .17) : 0, ty = panelOpen && isMobile ? H * .16 : 0;
        cam.shiftX += (tx - cam.shiftX) * (1 - Math.exp(-dt * 4)); cam.shiftY += (ty - cam.shiftY) * (1 - Math.exp(-dt * 4));
        S.camera.setViewOffset(W, H, cam.shiftX, cam.shiftY, W, H);

        S.sun.position.set(a.pos.x + 14, 26, a.pos.z + 18); S.sun.target.position.set(a.pos.x, 0, a.pos.z);

        // "YOU" tag above the actor
        var v = new THREE.Vector3(a.pos.x, 2.15, a.pos.z).project(S.camera), you = $('oYou');
        you.style.display = 'block';
        you.style.transform = 'translate(' + ((v.x * .5 + .5) * W - 18) + 'px,' + ((-v.y * .5 + .5) * H - 24) + 'px)';
        $('oProgress').style.width = (pSmooth * 100).toFixed(2) + '%';
    }

    function frame(ts) {
        raf = requestAnimationFrame(frame);
        if (document.hidden) { lastTs = ts; return; }
        if (minDelta && ts - lastTs < minDelta) return;
        var dt = Math.min(.1, (ts - (lastTs || ts)) / 1000); lastTs = ts;
        update(dt, ts / 1000);
        S.renderer.render(S.scene, S.camera);
    }

    /* --------------------------------------------------------------- 7 input */
    function readScroll() { pTarget = clamp(window.scrollY / maxScroll(), 0, 1); }

    function bindInput(canvas) {
        var down = null;
        on(canvas, 'pointerdown', function (e) { down = { x: e.clientX, y: e.clientY, moved: 0 }; cam.drag = 1; });
        on(window, 'pointermove', function (e) {
            cam.mx = (e.clientX / window.innerWidth - .5) * 2; cam.my = (e.clientY / window.innerHeight - .5) * 2;     // mouse parallax
            if (down) {
                var dx = e.clientX - down.x, dy = e.clientY - down.y; down.x = e.clientX; down.y = e.clientY; down.moved += Math.abs(dx) + Math.abs(dy);
                cam.yaw = clamp(cam.yaw - dx * .006, -1.1, 1.1); cam.pitch = clamp(cam.pitch + dy * .003, -.35, .45);     // drag = rotate around the actor
            }
        }, { passive: true });
        function up(e) {
            if (!down) return;
            var wasClick = down.moved < 6; down = null; cam.drag = 0; cam.lastDrag = performance.now();
            if (wasClick && e.target === canvas) pickDesk(e.clientX, e.clientY);
        }
        on(window, 'pointerup', up); on(window, 'pointercancel', function () { down = null; cam.drag = 0; });
        var rc = null;
        function pickDesk(x, y) {
            rc = rc || new THREE.Raycaster();
            rc.setFromCamera(new THREE.Vector2(x / S.w * 2 - 1, -(y / S.h) * 2 + 1), S.camera);
            var hits = rc.intersectObjects(S.pick, true);
            if (hits.length) { var o = hits[0].object; while (o && o.userData.station == null) o = o.parent; if (o) goTo(o.userData.station); }
        }
        on(canvas, 'webglcontextlost', function (e) { e.preventDefault(); fallback(); });
    }

    /* ---------------------------------------------- 8 boot / fallback / cleanup */
    var loader = $('oLoader'), bar = $('oLoaderBar');
    function progress(p) { if (bar) bar.style.width = p + '%'; }
    function hideLoader() { loader.classList.add('is-done'); setTimeout(function () { loader.style.display = 'none'; }, 800); }

    // No WebGL / library blocked / error: show every department as a plain card (still live data).
    function fallback() {
        if (document.body.classList.contains('no-webgl')) return;
        running = false; cancelAnimationFrame(raf);
        document.body.classList.add('no-webgl');
        $('oScroll').style.display = 'none';
        Array.prototype.forEach.call(panelsEl.querySelectorAll('.o-panel'), function (el) { el.hidden = false; fillPanel(el.dataset.panel, el.querySelector('[data-body]')); el.querySelector('[data-body]').dataset.noToken = '1'; });
        $('oHero').classList.remove('is-hidden');
        hideLoader();
    }

    function resize() {
        var w = window.innerWidth, h = window.innerHeight;
        S.w = w; S.h = h; S.renderer.setSize(w, h, false); S.camera.aspect = w / h; S.camera.updateProjectionMatrix();
        S.camera.fov = w / h < .8 ? 58 : 42; S.camera.updateProjectionMatrix();
        $('oScroll').style.height = (isMobile ? 650 : 850) + 'vh';
        readScroll();
    }

    function cleanup() {
        running = false; cancelAnimationFrame(raf); if (ac) ac.abort();
        if (window.ScrollTrigger) ScrollTrigger.getAll().forEach(function (t) { t.kill(); });
        if (!S.scene) return;
        S.scene.traverse(function (o) { if (o.geometry) o.geometry.dispose(); if (o.material) { [].concat(o.material).forEach(function (m) { if (m.map) m.map.dispose(); m.dispose(); }); } });
        S.renderer.dispose();
    }

    function boot() {
        try {
            if (!window.THREE) throw new Error('three.js did not load');
            var canvas = $('oCanvas');
            S.shadows = !lowPower;
            S.renderer = new THREE.WebGLRenderer({ canvas: canvas, antialias: !lowPower, powerPreference: 'high-performance', alpha: false });
            S.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, isMobile ? 1.5 : 2));
            S.renderer.shadowMap.enabled = S.shadows; S.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
            if (THREE.sRGBEncoding) S.renderer.outputEncoding = THREE.sRGBEncoding;
            S.scene = new THREE.Scene(); S.scene.background = new THREE.Color(0xdfe6e0); S.scene.fog = new THREE.Fog(0xdfe6e0, 45, 120);
            S.camera = new THREE.PerspectiveCamera(42, 1, .1, 200);
            progress(25);
            buildCurves(); buildEnvironment(); progress(55);
            resize(); bindInput(canvas);
            on(window, 'resize', function () { clearTimeout(resize.t); resize.t = setTimeout(resize, 120); });
            on(window, 'orientationchange', function () { setTimeout(resize, 250); });
            on(document, 'visibilitychange', function () { lastTs = 0; });
            on(window, 'pagehide', cleanup);

            if (window.gsap && window.ScrollTrigger) {
                gsap.registerPlugin(ScrollTrigger);
                ScrollTrigger.create({ trigger: '#oScroll', start: 'top top', end: 'bottom bottom', onUpdate: readScroll, onRefresh: readScroll });
            } else on(window, 'scroll', readScroll, { passive: true });

            buildActor().then(function () {
                progress(90);
                pSmooth = pTarget = clamp(window.scrollY / maxScroll(), 0, 1);      // reloading mid-page keeps the actor in place
                running = true; lastTs = 0; frame(performance.now());
                loadDept('reception').then(function (r) { RENDER.reception(r); }).catch(function () {});
                progress(100); setTimeout(hideLoader, 450);
            });
            setTimeout(function () { if (!running) fallback(); }, 15000);         // never leave visitors on the loader
        } catch (err) {
            if (window.console) console.warn('DehadiQ 3D fallback:', err);
            fallback();
        }
    }

    if (document.readyState === 'complete') boot(); else on(window, 'load', boot);
    // "defer" scripts run before load, so also try the CDN-failed case early:
    setTimeout(function () { if (!window.THREE && !running) fallback(); }, 9000);

    window.DQOffice = { goTo: goTo, schedule: SCHEDULE, stations: STATIONS };   // handy for debugging / tests
})();
