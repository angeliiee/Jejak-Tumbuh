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

  function initTablePagination(table, input) {
    var controls = document.querySelector('[data-page-controls="' + table.id + '"]');
    if (!controls || !table.tBodies.length) return null;

    var tbody = table.tBodies[0];
    var rows = Array.prototype.slice.call(tbody.querySelectorAll('tr[data-page-row]'));
    var emptyRow = tbody.querySelector('[data-empty-row]');
    var prev = controls.querySelector('[data-page-prev]');
    var next = controls.querySelector('[data-page-next]');
    var status = controls.querySelector('[data-page-status]');
    var pageSize = parseInt(table.getAttribute('data-page-size'), 10) || 10;
    var page = 1;
    var matchingRows = rows.slice();
    var noMatchRow = null;

    function render(query) {
      var normalizedQuery = (query || '').trim().toLocaleLowerCase();
      matchingRows = rows.filter(function (row) {
        var haystack = (row.getAttribute('data-search') || row.textContent || '').toLocaleLowerCase();
        return !normalizedQuery || haystack.indexOf(normalizedQuery) !== -1;
      });
      var totalPages = Math.max(1, Math.ceil(matchingRows.length / pageSize));
      page = Math.min(Math.max(page, 1), totalPages);
      var start = (page - 1) * pageSize;
      rows.forEach(function (row) { row.style.display = 'none'; });
      matchingRows.slice(start, start + pageSize).forEach(function (row) { row.style.display = ''; });
      if (emptyRow) emptyRow.style.display = rows.length ? 'none' : '';

      if (rows.length && !matchingRows.length) {
        if (!noMatchRow) {
          noMatchRow = document.createElement('tr');
          noMatchRow.className = 'table-empty-search-row';
          var cell = document.createElement('td');
          cell.colSpan = table.tHead && table.tHead.rows[0] ? table.tHead.rows[0].cells.length : 1;
          cell.textContent = 'Data tidak ditemukan';
          noMatchRow.appendChild(cell);
          tbody.appendChild(noMatchRow);
        }
        noMatchRow.style.display = '';
      } else if (noMatchRow) {
        noMatchRow.style.display = 'none';
      }

      if (status) {
        status.textContent = matchingRows.length
          ? 'Halaman ' + page + ' dari ' + totalPages + ' · ' + matchingRows.length + ' baris'
          : 'Tidak ada data yang cocok · 0 baris';
      }
      if (prev) prev.disabled = page <= 1 || matchingRows.length === 0;
      if (next) next.disabled = page >= totalPages || matchingRows.length === 0;
    }

    if (prev) prev.addEventListener('click', function () { page -= 1; render(input ? input.value : ''); });
    if (next) next.addEventListener('click', function () { page += 1; render(input ? input.value : ''); });
    render(input ? input.value : '');
    return function (query) {
      page = 1;
      render(query);
    };
  }

  window.filterTableByInput = filterTableByInput;

  function initTableSearch() {
    document.querySelectorAll('[data-table-search]').forEach(function (input) {
      var table = document.getElementById(input.getAttribute('data-table-search'));
      var renderPage = table ? initTablePagination(table, input) : null;
      input.addEventListener('input', function () {
        if (renderPage) renderPage(input.value);
        else filterTableByInput(input);
      });
      if (input.value) {
        if (renderPage) renderPage(input.value);
        else filterTableByInput(input);
      }
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initTableSearch);
  } else {
    initTableSearch();
  }
})();
