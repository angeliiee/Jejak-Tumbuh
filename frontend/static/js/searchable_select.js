/**
 * JEJAK TUMBUH — Searchable Dropdown Component
 * Mengubah seluruh elemen <select class="form-select"> menjadi dropdown
 * yang dapat diketik dan dicari secara real-time tanpa mengubah struktur form,
 * query data, maupun nilai record (value/ID) yang dikirim ke backend.
 */
(function () {
  'use strict';

  var activeInstance = null;
  var portalMenu = null;
  var portalList = null;

  function ensurePortal() {
    if (portalMenu) return;
    portalMenu = document.createElement('div');
    portalMenu.className = 'ss-dropdown-panel';
    portalMenu.setAttribute('role', 'listbox');
    portalMenu.hidden = true;

    portalList = document.createElement('div');
    portalList.className = 'ss-dropdown-list';
    portalMenu.appendChild(portalList);

    document.body.appendChild(portalMenu);

    portalMenu.addEventListener('mousedown', function (e) {
      // Mencegah input kehilangan fokus sebelum klik opsi diproses
      e.preventDefault();
    });
  }

  function normalizeText(str) {
    return (str || '').toString().toLowerCase().trim();
  }

  function getEmptyMessage(select) {
    if (select.dataset.emptyText) return select.dataset.emptyText;
    if (
      select.id === 'selectBalita' ||
      select.id === 'selectIbu' ||
      select.name === 'id_peserta'
    ) {
      return 'Nama peserta tidak ditemukan';
    }
    return 'Pilihan tidak ditemukan';
  }

  function getSelectedOption(select) {
    if (select.selectedIndex >= 0 && select.options[select.selectedIndex]) {
      return select.options[select.selectedIndex];
    }
    return select.options[0] || null;
  }

  function positionPortal(wrapper) {
    if (!portalMenu || portalMenu.hidden || !wrapper) return;
    var rect = wrapper.getBoundingClientRect();
    var vw = window.innerWidth || document.documentElement.clientWidth;
    var vh = window.innerHeight || document.documentElement.clientHeight;
    var margin = 8;

    var minWidth = Math.max(rect.width, Math.min(240, vw - margin * 2));
    var maxWidth = vw - margin * 2;
    var width = Math.min(Math.max(rect.width, minWidth), maxWidth);

    var left = rect.left;
    if (left + width > vw - margin) {
      left = Math.max(margin, vw - margin - width);
    }
    if (left < margin) left = margin;

    var spaceBelow = vh - rect.bottom - margin;
    var spaceAbove = rect.top - margin;
    var maxHeight = 260;

    var openUpward = spaceBelow < 180 && spaceAbove > spaceBelow;
    var availableHeight = openUpward ? spaceAbove : spaceBelow;
    var listMaxHeight = Math.max(110, Math.min(maxHeight, availableHeight - 8));

    portalList.style.maxHeight = listMaxHeight + 'px';
    portalMenu.style.width = width + 'px';
    portalMenu.style.left = left + 'px';

    if (openUpward) {
      portalMenu.style.top = 'auto';
      portalMenu.style.bottom = (vh - rect.top + 4) + 'px';
      portalMenu.classList.add('ss-open-up');
    } else {
      portalMenu.style.bottom = 'auto';
      portalMenu.style.top = (rect.bottom + 4) + 'px';
      portalMenu.classList.remove('ss-open-up');
    }
  }

  function closeActive(restoreValue) {
    if (!activeInstance) return;
    var inst = activeInstance;
    activeInstance = null;

    if (portalMenu) {
      portalMenu.hidden = true;
      portalMenu.classList.remove('ss-open-up');
    }
    inst.wrapper.classList.remove('ss-open');
    inst.input.setAttribute('aria-expanded', 'false');

    if (restoreValue !== false) {
      inst.syncDisplay();
    }
  }

  function enhanceSelect(select) {
    if (!select || select.dataset.ssEnhanced === '1') return;
    if (select.multiple) return;

    select.dataset.ssEnhanced = '1';
    ensurePortal();

    var wrapper = document.createElement('div');
    wrapper.className = 'ss-wrapper';

    // Pertahankan ukuran lebar/padding kustom bila ada pada <select>
    if (select.style.width) {
      wrapper.style.width = select.style.width;
    }
    if (select.style.minWidth) {
      wrapper.style.minWidth = select.style.minWidth;
    }

    var input = document.createElement('input');
    input.type = 'text';
    input.className = 'form-select ss-input';
    input.setAttribute('autocomplete', 'off');
    input.setAttribute('role', 'combobox');
    input.setAttribute('aria-autocomplete', 'list');
    input.setAttribute('aria-expanded', 'false');

    if (select.style.padding) {
      input.style.padding = select.style.padding;
      input.style.paddingRight = '34px';
    }

    var chevron = document.createElement('span');
    chevron.className = 'ss-chevron';
    chevron.setAttribute('aria-hidden', 'true');
    chevron.innerHTML = '<i class="fas fa-chevron-down"></i>';

    // Sisipkan wrapper sebelum select, lalu pindahkan select ke dalam wrapper
    select.parentNode.insertBefore(wrapper, select);
    wrapper.appendChild(select);
    wrapper.appendChild(input);
    wrapper.appendChild(chevron);

    // Sembunyikan select asli secara visual tapi tetap validasi HTML5 (required)
    select.classList.add('ss-native-select');
    select.tabIndex = -1;
    select.setAttribute('aria-hidden', 'true');

    var highlightedIndex = -1;
    var filteredOptions = [];

    function syncDisplay() {
      var opt = getSelectedOption(select);
      var text = opt ? opt.textContent.trim() : '';
      input.value = text;
      input.placeholder = text || 'Ketik untuk mencari...';
      input.disabled = !!select.disabled;
      wrapper.classList.toggle('ss-disabled', !!select.disabled);
      wrapper.classList.toggle('ss-has-placeholder', !opt || opt.value === '');
    }

    function renderOptions(query) {
      var q = normalizeText(query);
      portalList.innerHTML = '';
      filteredOptions = [];
      highlightedIndex = -1;

      var options = Array.from(select.options);
      for (var i = 0; i < options.length; i++) {
        var opt = options[i];
        if (opt.disabled && opt.value !== '') continue;
        var label = opt.textContent.trim();
        var dataNama = opt.getAttribute('data-nama') || '';
        var searchable = normalizeText(label + ' ' + dataNama + ' ' + opt.value);

        if (!q || searchable.indexOf(q) !== -1) {
          filteredOptions.push({
            index: i,
            value: opt.value,
            label: label,
            selected: i === select.selectedIndex,
          });
        }
      }

      if (filteredOptions.length === 0) {
        var emptyEl = document.createElement('div');
        emptyEl.className = 'ss-empty';
        emptyEl.textContent = getEmptyMessage(select);
        portalList.appendChild(emptyEl);
        return;
      }

      for (var j = 0; j < filteredOptions.length; j++) {
        (function (item, idx) {
          var itemEl = document.createElement('div');
          itemEl.className = 'ss-option';
          if (item.selected) {
            itemEl.classList.add('ss-selected');
            highlightedIndex = idx;
          }
          if (item.value === '') {
            itemEl.classList.add('ss-option-placeholder');
          }
          itemEl.setAttribute('role', 'option');
          itemEl.setAttribute('aria-selected', item.selected ? 'true' : 'false');
          itemEl.textContent = item.label;

          itemEl.addEventListener('click', function () {
            chooseOption(item.index);
          });
          itemEl.addEventListener('mouseenter', function () {
            setHighlight(idx);
          });

          portalList.appendChild(itemEl);
        })(filteredOptions[j], j);
      }

      if (highlightedIndex === -1 && filteredOptions.length > 0) {
        setHighlight(0);
      }
    }

    function setHighlight(idx) {
      var items = portalList.querySelectorAll('.ss-option');
      for (var i = 0; i < items.length; i++) {
        items[i].classList.toggle('ss-highlighted', i === idx);
      }
      highlightedIndex = idx;
      if (idx >= 0 && items[idx]) {
        items[idx].scrollIntoView({ block: 'nearest' });
      }
    }

    function chooseOption(optionIndex) {
      var opt = select.options[optionIndex];
      if (!opt) return;

      var changed = select.selectedIndex !== optionIndex;
      select.selectedIndex = optionIndex;

      closeActive(false);
      syncDisplay();

      if (changed) {
        select.dispatchEvent(new Event('change', { bubbles: true }));
      }
    }

    function openDropdown() {
      if (select.disabled) return;
      if (activeInstance && activeInstance.select !== select) {
        closeActive(true);
      }

      activeInstance = instance;
      wrapper.classList.add('ss-open');
      input.setAttribute('aria-expanded', 'true');

      // Simpan label terpilih sebagai placeholder sementara dan kosongkan input
      // agar pengguna dapat langsung mengetik nama untuk memfilter daftar.
      var currentOpt = getSelectedOption(select);
      input.placeholder = currentOpt ? currentOpt.textContent.trim() : 'Ketik untuk mencari...';
      input.value = '';

      portalMenu.hidden = false;
      renderOptions('');
      positionPortal(wrapper);
    }

    var instance = {
      select: select,
      wrapper: wrapper,
      input: input,
      syncDisplay: syncDisplay,
    };

    // Sinkronkan properti .value jika diubah secara programatis oleh script lain
    var valueDescriptor = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value');
    if (valueDescriptor && valueDescriptor.get && valueDescriptor.set) {
      Object.defineProperty(select, 'value', {
        configurable: true,
        get: function () {
          return valueDescriptor.get.call(this);
        },
        set: function (val) {
          valueDescriptor.set.call(this, val);
          syncDisplay();
        },
      });
    }

    // Pantau penambahan/perubahan <option> atau atribut disabled secara dinamis
    var observer = new MutationObserver(function () {
      syncDisplay();
      if (activeInstance && activeInstance.select === select) {
        renderOptions(input.value);
        positionPortal(wrapper);
      }
    });
    observer.observe(select, { childList: true, attributes: true, attributeFilter: ['disabled'] });

    // Event listeners pada input
    input.addEventListener('focus', function () {
      if (!activeInstance || activeInstance.select !== select) {
        openDropdown();
      }
    });

    input.addEventListener('click', function () {
      if (!activeInstance || activeInstance.select !== select) {
        openDropdown();
      }
    });

    chevron.addEventListener('mousedown', function (e) {
      e.preventDefault();
      if (select.disabled) return;
      if (activeInstance && activeInstance.select === select) {
        closeActive(true);
        input.blur();
      } else {
        input.focus();
      }
    });

    input.addEventListener('input', function () {
      if (!activeInstance || activeInstance.select !== select) {
        openDropdown();
      }
      renderOptions(input.value);
      positionPortal(wrapper);
    });

    input.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown') {
        e.preventDefault();
        if (!activeInstance || activeInstance.select !== select) {
          openDropdown();
          return;
        }
        if (filteredOptions.length > 0) {
          var next = (highlightedIndex + 1) % filteredOptions.length;
          setHighlight(next);
        }
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        if (!activeInstance || activeInstance.select !== select) {
          openDropdown();
          return;
        }
        if (filteredOptions.length > 0) {
          var prev = (highlightedIndex - 1 + filteredOptions.length) % filteredOptions.length;
          setHighlight(prev);
        }
      } else if (e.key === 'Enter') {
        if (activeInstance && activeInstance.select === select) {
          e.preventDefault();
          if (highlightedIndex >= 0 && filteredOptions[highlightedIndex]) {
            chooseOption(filteredOptions[highlightedIndex].index);
          }
        }
      } else if (e.key === 'Escape') {
        if (activeInstance && activeInstance.select === select) {
          e.preventDefault();
          closeActive(true);
          input.blur();
        }
      } else if (e.key === 'Tab') {
        if (activeInstance && activeInstance.select === select) {
          closeActive(true);
        }
      }
    });

    input.addEventListener('blur', function () {
      setTimeout(function () {
        if (activeInstance && activeInstance.select === select && document.activeElement !== input) {
          closeActive(true);
        }
      }, 120);
    });

    // Jika <label for="..."> diklik atau validasi HTML5 memfokuskan select asli
    select.addEventListener('focus', function () {
      input.focus();
    });

    select.addEventListener('change', function () {
      syncDisplay();
    });

    select.addEventListener('invalid', function () {
      input.classList.add('ss-invalid');
      setTimeout(function () {
        input.classList.remove('ss-invalid');
      }, 2500);
    });

    if (select.form) {
      select.form.addEventListener('reset', function () {
        setTimeout(syncDisplay, 0);
      });
    }

    syncDisplay();
  }

  function initAll(root) {
    var scope = root || document;
    var selects = scope.querySelectorAll('select.form-select');
    for (var i = 0; i < selects.length; i++) {
      enhanceSelect(selects[i]);
    }
  }

  // Tutup saat klik di luar
  document.addEventListener('mousedown', function (e) {
    if (!activeInstance) return;
    if (
      !activeInstance.wrapper.contains(e.target) &&
      (!portalMenu || !portalMenu.contains(e.target))
    ) {
      closeActive(true);
    }
  });

  // Reposisi saat scroll atau resize agar tidak terpotong container/sidebar
  window.addEventListener(
    'scroll',
    function () {
      if (activeInstance) {
        positionPortal(activeInstance.wrapper);
      }
    },
    true
  );

  window.addEventListener('resize', function () {
    if (activeInstance) {
      positionPortal(activeInstance.wrapper);
    }
  });

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () {
      initAll(document);
    });
  } else {
    initAll(document);
  }

  window.initSearchableSelects = initAll;
})();
