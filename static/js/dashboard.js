/* dashboard.js — count-up + sparkline reveal for the gazette dashboard */
(function () {
  'use strict';

  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  function format(n, opts) {
    const { isCurrency, isPercent, decimals } = opts || {};
    if (isCurrency) {
      return n.toLocaleString('en-US', {
        minimumFractionDigits: 0, maximumFractionDigits: 0
      });
    }
    if (isPercent) return Math.round(n).toString();
    if (decimals) return n.toFixed(decimals);
    return Math.round(n).toLocaleString('en-US');
  }

  function animate(el) {
    if (el.dataset._done) return;
    el.dataset._done = '1';

    const target = parseFloat(el.dataset.target);
    if (isNaN(target)) return;

    const isCurrency = el.dataset.format === 'currency';
    const isPercent  = el.dataset.format === 'percent';
    const decimals   = el.dataset.decimals ? parseInt(el.dataset.decimals, 10) : 0;
    const dur = reduced ? 0 : Math.min(1100, 350 + Math.log10(Math.max(target, 10)) * 280);

    const start = performance.now();
    const from = 0;
    function step(ts) {
      const t = dur === 0 ? 1 : Math.min(1, (ts - start) / dur);
      // easeOutCubic
      const e = 1 - Math.pow(1 - t, 3);
      const v = from + (target - from) * e;
      el.textContent = format(v, { isCurrency, isPercent, decimals });
      if (t < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  }

  function buildSparkline(el) {
    const raw = (el.dataset.values || '').split(',').map(Number).filter(n => !isNaN(n));
    if (!raw.length) return;
    const max = Math.max.apply(null, raw);
    const min = 0;
    el.innerHTML = '';
    raw.forEach((v, i) => {
      const bar = document.createElement('span');
      const h = max === min ? 50 : Math.max(8, Math.round(((v - min) / (max - min)) * 100));
      bar.style.height = h + '%';
      bar.style.animationDelay = (60 + i * 30) + 'ms';
      el.appendChild(bar);
    });
  }

  function init() {
    document.querySelectorAll('.js-countup').forEach(animate);
    document.querySelectorAll('.k-spark[data-values]').forEach(buildSparkline);

    // Animate split bar widths after first paint
    document.querySelectorAll('.split-bar').forEach(b => {
      const h = b.querySelector('.sb-h');
      const a = b.querySelector('.sb-a');
      if (!h || !a) return;
      const hw = h.dataset.w || '0';
      const aw = a.dataset.w || '0';
      h.style.width = '0%'; a.style.width = '0%';
      requestAnimationFrame(() => {
        requestAnimationFrame(() => {
          h.style.width = hw + '%';
          a.style.width = aw + '%';
        });
      });
    });

    // Animate donuts
    document.querySelectorAll('.portrait svg').forEach(svg => {
      const h = svg.querySelector('.donut-h');
      const a = svg.querySelector('.donut-a');
      if (!h || !a) return;
      const C = 2 * Math.PI * 52;     // radius 52
      const hPct = parseFloat(h.dataset.pct || '0');
      const aPct = parseFloat(a.dataset.pct || '0');
      h.setAttribute('stroke-dasharray', C);
      a.setAttribute('stroke-dasharray', C);
      h.setAttribute('stroke-dashoffset', C);
      a.setAttribute('stroke-dashoffset', C);
      requestAnimationFrame(() => requestAnimationFrame(() => {
        h.setAttribute('stroke-dashoffset', C * (1 - hPct / 100));
        // auto starts where home ends — rotate via dash offset on second arc
        const aArc = aPct / 100 * C;
        a.setAttribute('stroke-dasharray', `${aArc} ${C - aArc}`);
        a.setAttribute('stroke-dashoffset', -(hPct / 100) * C);
      }));
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else { init(); }
})();
