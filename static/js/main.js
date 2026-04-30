/* ── NICE Insurance — Main JS ──────────────────────────────── */

// Confirm before any delete form submission
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.delete-form').forEach(form => {
    form.addEventListener('submit', e => {
      if (!confirm('Are you sure you want to delete this record? This cannot be undone.')) {
        e.preventDefault();
      }
    });
  });

  // Auto-dismiss alerts after 4 seconds
  document.querySelectorAll('.alert-auto-dismiss').forEach(alert => {
    setTimeout(() => {
      const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
      bsAlert.close();
    }, 4000);
  });

  // DataTables init for any table with class .dt-table
  if (typeof $.fn !== 'undefined' && typeof $.fn.DataTable !== 'undefined') {
    $('.dt-table').DataTable({
      pageLength: 25,
      order: [],
      language: { search: 'Search:', lengthMenu: 'Show _MENU_ entries' }
    });
  }

  // Inline search filter for simple tables (no DataTables)
  const searchInput = document.getElementById('tableSearch');
  if (searchInput) {
    searchInput.addEventListener('input', () => {
      const term = searchInput.value.toLowerCase();
      document.querySelectorAll('.searchable-row').forEach(row => {
        row.style.display = row.textContent.toLowerCase().includes(term) ? '' : 'none';
      });
    });
  }
});
