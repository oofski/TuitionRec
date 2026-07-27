/* Songbird Hills Golf Club
   Progressive enhancement only. Every page works with JS disabled:
   menus fall back to the drawer links and the full footer site map,
   and reveal animations are suppressed by the .no-js rule. */

(function () {
  "use strict";

  document.documentElement.classList.remove("no-js");

  /* ---------------------------------------------------------------- theme */

  var root = document.documentElement;
  var STORE = "shgc-theme";

  function stored() {
    try { return localStorage.getItem(STORE); } catch (e) { return null; }
  }

  function applyTheme(value) {
    if (value === "light" || value === "dark") {
      root.setAttribute("data-theme", value);
    } else {
      root.removeAttribute("data-theme");
    }
  }

  applyTheme(stored());

  function currentlyDark() {
    var set = root.getAttribute("data-theme");
    if (set) return set === "dark";
    return window.matchMedia("(prefers-color-scheme: dark)").matches;
  }

  Array.prototype.forEach.call(
    document.querySelectorAll("[data-theme-toggle]"),
    function (btn) {
      btn.addEventListener("click", function () {
        var next = currentlyDark() ? "light" : "dark";
        applyTheme(next);
        try { localStorage.setItem(STORE, next); } catch (e) {}
        btn.setAttribute(
          "aria-label",
          next === "dark" ? "Switch to light theme" : "Switch to dark theme"
        );
      });
    }
  );

  /* ------------------------------------------------------- desktop menus */

  var triggers = Array.prototype.slice.call(
    document.querySelectorAll("[data-menu-trigger]")
  );

  function closeAll(except) {
    triggers.forEach(function (t) {
      if (t !== except) t.setAttribute("aria-expanded", "false");
    });
  }

  triggers.forEach(function (trigger) {
    var item = trigger.closest(".nav__item");
    var panel = item && item.querySelector(".menu");
    if (!panel) return;

    trigger.addEventListener("click", function (e) {
      e.preventDefault();
      var open = trigger.getAttribute("aria-expanded") === "true";
      closeAll(trigger);
      trigger.setAttribute("aria-expanded", open ? "false" : "true");
    });

    // Pointer users get hover, which matches the visual affordance.
    item.addEventListener("mouseenter", function () {
      if (window.matchMedia("(hover: hover) and (min-width: 1060px)").matches) {
        closeAll(trigger);
        trigger.setAttribute("aria-expanded", "true");
      }
    });

    item.addEventListener("mouseleave", function () {
      if (window.matchMedia("(hover: hover) and (min-width: 1060px)").matches) {
        trigger.setAttribute("aria-expanded", "false");
      }
    });

    // Keyboard users get focus containment: leaving the group closes it.
    item.addEventListener("focusout", function (e) {
      if (!item.contains(e.relatedTarget)) {
        trigger.setAttribute("aria-expanded", "false");
      }
    });
  });

  document.addEventListener("click", function (e) {
    if (!e.target.closest(".nav__item")) closeAll(null);
  });

  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    var open = document.querySelector('[data-menu-trigger][aria-expanded="true"]');
    if (open) {
      closeAll(null);
      open.focus();
      return;
    }
    if (drawer && drawer.getAttribute("data-open") === "true") setDrawer(false);
  });

  /* ------------------------------------------------------ mobile drawer */

  var drawer = document.querySelector("[data-drawer]");
  var openBtn = document.querySelector("[data-drawer-open]");
  var closeBtn = document.querySelector("[data-drawer-close]");

  function setDrawer(open) {
    if (!drawer) return;
    drawer.setAttribute("data-open", open ? "true" : "false");
    drawer.setAttribute("aria-hidden", open ? "false" : "true");
    document.body.style.overflow = open ? "hidden" : "";
    if (openBtn) openBtn.setAttribute("aria-expanded", open ? "true" : "false");
    if (open && closeBtn) closeBtn.focus();
    else if (!open && openBtn) openBtn.focus();
  }

  if (openBtn) openBtn.addEventListener("click", function () { setDrawer(true); });
  if (closeBtn) closeBtn.addEventListener("click", function () { setDrawer(false); });

  // A resize past the desktop breakpoint should not leave the body locked.
  window.matchMedia("(min-width: 1060px)").addEventListener("change", function (e) {
    if (e.matches) setDrawer(false);
  });

  /* ------------------------------------------------------- enquiry form */

  var form = document.querySelector("form[data-mailto]");

  if (form) {
    var status = form.querySelector(".form__status");

    var showError = function (input, show) {
      var msg = form.querySelector('[data-err-for="' + input.id + '"]');
      if (msg) msg.hidden = !show;
      input.setAttribute("aria-invalid", show ? "true" : "false");
    };

    var validate = function (input) {
      var value = input.value.trim();
      var ok = value.length > 0;
      if (ok && input.type === "email") ok = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(value);
      showError(input, !ok);
      return ok;
    };

    // Clear an error as soon as the visitor fixes it, not on the next submit.
    Array.prototype.forEach.call(form.querySelectorAll("[required]"), function (input) {
      input.addEventListener("blur", function () { validate(input); });
      input.addEventListener("input", function () {
        if (input.getAttribute("aria-invalid") === "true") validate(input);
      });
    });

    form.addEventListener("submit", function (e) {
      e.preventDefault();

      var required = Array.prototype.slice.call(form.querySelectorAll("[required]"));
      var bad = required.filter(function (input) { return !validate(input); });

      if (bad.length) {
        status.setAttribute("data-state", "err");
        status.textContent =
          "Please check the highlighted fields and try again.";
        bad[0].focus();
        return;
      }

      var name = form.querySelector("#f-name").value.trim();
      var email = form.querySelector("#f-email").value.trim();
      var topic = form.querySelector("#f-topic").value;
      var message = form.querySelector("#f-message").value.trim();

      var body =
        "Name: " + name + "\n" +
        "Email: " + email + "\n" +
        "Subject: " + topic + "\n\n" +
        message + "\n";

      status.setAttribute("data-state", "ok");
      status.textContent =
        "Opening your email app with the enquiry ready to send. If nothing " +
        "happens, please call the Golf Shop on 262-246-7050.";

      window.location.href =
        "mailto:" + form.getAttribute("data-mailto") +
        "?subject=" + encodeURIComponent("Website enquiry: " + topic) +
        "&body=" + encodeURIComponent(body);
    });
  }

  /* ------------------------------------------------------ scroll reveal */

  var reveals = Array.prototype.slice.call(document.querySelectorAll("[data-reveal]"));
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)");

  if (!reveals.length) return;

  if (reduce.matches || !("IntersectionObserver" in window)) {
    reveals.forEach(function (el) { el.setAttribute("data-inview", "true"); });
    return;
  }

  var io = new IntersectionObserver(
    function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        entry.target.setAttribute("data-inview", "true");
        io.unobserve(entry.target);
      });
    },
    { rootMargin: "0px 0px -12% 0px", threshold: 0.15 }
  );

  reveals.forEach(function (el, i) {
    // Stagger only within a group, so a long page never queues a long delay.
    el.style.setProperty("--reveal-delay", (i % 4) * 70 + "ms");
    io.observe(el);
  });
})();
