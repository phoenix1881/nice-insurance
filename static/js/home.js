/* home.js — viewport-triggered counter animation for the № I numbers strip. */
(function () {
  "use strict";

  var counters = document.querySelectorAll(".num-val");
  if (!counters.length) return;

  function format(value, prefix, suffix) {
    var n = Math.round(value).toLocaleString("en-US");
    return prefix + n + suffix;
  }

  function animate(el) {
    var target = parseFloat(el.getAttribute("data-target") || "0");
    var prefix = el.getAttribute("data-prefix") || "";
    var suffix = el.getAttribute("data-suffix") || "";
    var duration = 1500;
    var start;

    function tick(now) {
      if (!start) start = now;
      var t = Math.min((now - start) / duration, 1);
      var eased = 1 - Math.pow(1 - t, 3); // easeOutCubic
      el.textContent = format(target * eased, prefix, suffix);
      if (t < 1) requestAnimationFrame(tick);
      else el.textContent = format(target, prefix, suffix);
    }
    requestAnimationFrame(tick);
  }

  // If reduced motion is preferred, just show the final value.
  if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    counters.forEach(function (el) {
      var target = parseFloat(el.getAttribute("data-target") || "0");
      var prefix = el.getAttribute("data-prefix") || "";
      var suffix = el.getAttribute("data-suffix") || "";
      el.textContent = format(target, prefix, suffix);
    });
    return;
  }

  if ("IntersectionObserver" in window) {
    var io = new IntersectionObserver(
      function (entries, obs) {
        entries.forEach(function (e) {
          if (e.isIntersecting) {
            animate(e.target);
            obs.unobserve(e.target);
          }
        });
      },
      { threshold: 0.4 }
    );
    counters.forEach(function (el) {
      io.observe(el);
    });
  } else {
    counters.forEach(animate);
  }
})();
