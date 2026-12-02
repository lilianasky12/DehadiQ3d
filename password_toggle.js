/* DehadiQ - show/hide password (eye icon).
 * Enhances EVERY <input type="password"> on any page automatically, so login,
 * registration and future forms all get the toggle. Works with mouse, touch and
 * keyboard. The field is switched back to type="password" before submit and
 * when the page is hidden, so browsers still offer to save the password. */
(function () {
    "use strict";

    var EYE = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" ' +
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
        '<path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z"/><circle cx="12" cy="12" r="3"/></svg>';
    var EYE_OFF = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" ' +
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
        '<path d="M17.94 17.94A10.9 10.9 0 0 1 12 19c-7 0-11-7-11-7a19.8 19.8 0 0 1 5.06-5.94"/>' +
        '<path d="M9.9 4.24A10.9 10.9 0 0 1 12 5c7 0 11 7 11 7a19.9 19.9 0 0 1-3.17 4.19"/>' +
        '<path d="M14.12 14.12a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/></svg>';

    function enhance(input) {
        if (input.dataset.pwToggle === "1") { return; }
        input.dataset.pwToggle = "1";

        var wrap = document.createElement("div");
        wrap.className = "password-field";
        input.parentNode.insertBefore(wrap, input);
        wrap.appendChild(input);

        var btn = document.createElement("button");
        btn.type = "button";                       // never submits the form
        btn.className = "password-toggle";
        btn.setAttribute("aria-label", "Show password");
        btn.setAttribute("aria-pressed", "false");
        btn.innerHTML = EYE;
        wrap.appendChild(btn);

        function setVisible(visible) {
            input.type = visible ? "text" : "password";
            btn.innerHTML = visible ? EYE_OFF : EYE;
            btn.setAttribute("aria-label", visible ? "Hide password" : "Show password");
            btn.setAttribute("aria-pressed", visible ? "true" : "false");
        }

        // mousedown/touchstart default is prevented so the input keeps focus and the
        // on-screen keyboard does not flicker on phones.
        btn.addEventListener("mousedown", function (e) { e.preventDefault(); });
        btn.addEventListener("click", function () {
            var start = input.selectionStart, end = input.selectionEnd;
            setVisible(input.type === "password");
            try { input.setSelectionRange(start, end); } catch (err) { /* not supported */ }
            input.focus({ preventScroll: true });
        });

        if (input.form) {
            input.form.addEventListener("submit", function () { setVisible(false); });
        }
        window.addEventListener("pagehide", function () { setVisible(false); });
    }

    function init() {
        Array.prototype.forEach.call(document.querySelectorAll('input[type="password"]'), enhance);
    }

    if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", init); }
    else { init(); }
})();
