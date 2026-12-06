/**
 * JEJAK TUMBUH — POSYANDU DIGITAL
 * Live Client-Side Table Search by Name or ID (Case-Insensitive)
 */

(function () {
  'use strict';

  function filterTableByInput(input) {
    if (!input) return;
    var tableId = input.getAttribute('data-table-search');
    if (!tableId) return;
    var table = document.getElementById(tableId);
    if (!table || !table.tBodies || !table.tBodies.length) return;

    var tbody = table.tBodies[0];
    var query = (input.value || '').trim().toLowerCase();
    var rows = Array.prototype.slice.call(tbody.rows);
    var emptyRow = tbody.querySelector('tr.table-empty-search-row');
    var dataRowCount = 0;
    var visibleCount = 0;

    rows.forEach(function (row) {
      if (row.classList.contains('table-empty-search-row')) return;
      if (row.cells.length <= 1 && !row.hasAttribute('data-search')) return;

      dataRowCount += 1;
      var haystack = (row.getAttribute('data-search') || row.textContent || '').toLowerCase();
      var matches = !query || haystack.indexOf(query) !== -1;
      row.style.display = matches ? '' : 'none';
      if (matches) visibleCount += 1;
    });

    if (dataRowCount > 0 && visibleCount === 0) {
      if (!emptyRow) {
        var colSpan = (table.tHead && table.tHead.rows[0]) ? table.tHead.rows[0].cells.length : 1;
        emptyRow = document.createElement('tr');
        emptyRow.className = 'table-empty-search-row';
        var td = document.createElement('td');
        td.colSpan = colSpan;
        td.innerHTML = '<i class="fas fa-search" style="margin-right:6px;"></i>Data tidak ditemukan';
        emptyRow.appendChild(td);
        tbody.appendChild(emptyRow);
      }
      emptyRow.style.display = '';
    } else if (emptyRow) {
      emptyRow.style.display = 'none';
    }
  }

  window.filterTableByInput = filterTableByInput;

  function initTableSearch() {
    document.querySelectorAll('[data-table-search]').forEach(function (input) {
      input.addEventListener('input', function () {
        filterTableByInput(input);
      });
      if (input.value) {
        filterTableByInput(input);
      }
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initTableSearch);
  } else {
    initTableSearch();
  }
})();
