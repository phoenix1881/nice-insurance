/* ============================================================
 * NICE Insurance — Chart.js auto-mounter
 *
 * Mounts a Chart.js instance on every <canvas data-chart='{...}'>
 * in the page. The data-chart attribute holds a JSON-encoded Chart.js
 * config object (type, data, options). Reading config from a
 * data-attribute keeps inline scripts out of the page (CSP-safe).
 *
 * Templates render the JSON via Jinja's `|tojson` filter, which
 * escapes & quotes correctly.
 * ============================================================ */
(function () {
  if (typeof Chart === 'undefined') return;

  // Branded colour palette
  const NICE_COLOURS = [
    '#1a4789', '#3b82f6', '#10b981', '#f59e0b',
    '#ef4444', '#8b5cf6', '#06b6d4', '#84cc16',
    '#f97316', '#ec4899'
  ];

  function applyDefaults(cfg) {
    cfg.options = cfg.options || {};
    cfg.options.responsive = cfg.options.responsive ?? true;
    cfg.options.maintainAspectRatio = cfg.options.maintainAspectRatio ?? false;
    if (cfg.options.plugins == null) cfg.options.plugins = {};
    if (cfg.options.plugins.legend == null) {
      cfg.options.plugins.legend = { position: 'bottom', labels: { boxWidth: 12 } };
    }
    if (cfg.data && Array.isArray(cfg.data.datasets)) {
      cfg.data.datasets.forEach((ds, i) => {
        if (ds.backgroundColor == null) {
          if (cfg.type === 'doughnut' || cfg.type === 'pie' || cfg.type === 'bar') {
            ds.backgroundColor = NICE_COLOURS;
          } else {
            ds.backgroundColor = NICE_COLOURS[i % NICE_COLOURS.length] + '33';
            ds.borderColor     = NICE_COLOURS[i % NICE_COLOURS.length];
            ds.borderWidth     = 2;
            ds.tension         = 0.3;
          }
        }
      });
    }
    return cfg;
  }

  function mount() {
    document.querySelectorAll('canvas[data-chart]').forEach(function (canvas) {
      try {
        const raw = canvas.getAttribute('data-chart');
        const cfg = JSON.parse(raw);
        applyDefaults(cfg);
        new Chart(canvas, cfg);
      } catch (err) {
        console.warn('Chart mount failed for', canvas.id, err);
      }
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', mount);
  } else {
    mount();
  }
})();
