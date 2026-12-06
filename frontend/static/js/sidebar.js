/**
 * JEJAK TUMBUH — POSYANDU DIGITAL
 * Interactive Hover Sidebar & Mobile Tap Drawer Engine
 */

(function () {
  'use strict';

  function initSidebar() {
    var sidebar = document.getElementById('sidebar');
    var mobileToggle = document.getElementById('sidebarMobileToggle');
    var backdrop = document.getElementById('sidebarBackdrop');
    if (!sidebar) return;

    var MOBILE_BP = 768;
    var collapseTimer = null;
    var resizeTimer = null;

    function isMobile() {
      return window.innerWidth <= MOBILE_BP;
    }

    function triggerResize() {
      clearTimeout(resizeTimer);
      resizeTimer = setTimeout(function () {
        window.dispatchEvent(new Event('resize'));
      }, 300);
    }

    function expandDesktopSidebar() {
      if (isMobile()) return;
      if (collapseTimer) {
        clearTimeout(collapseTimer);
        collapseTimer = null;
      }
      if (sidebar.classList.contains('mini')) {
        sidebar.classList.remove('mini');
        triggerResize();
      }
    }

    function collapseDesktopSidebar(immediate) {
      if (isMobile()) return;
      if (collapseTimer) {
        clearTimeout(collapseTimer);
        collapseTimer = null;
      }
      var runCollapse = function () {
        if (isMobile()) return;
        if (!sidebar.classList.contains('mini')) {
          sidebar.classList.add('mini');
          triggerResize();
        }
      };
      if (immediate) {
        runCollapse();
      } else {
        // Jeda singkat mencegah kedipan saat cursor melintasi batas anak elemen/submenu
        collapseTimer = setTimeout(runCollapse, 80);
      }
    }

    function closeMobileDrawer() {
      sidebar.classList.remove('mobile-open');
      if (backdrop) backdrop.classList.remove('is-open');
      if (mobileToggle) mobileToggle.setAttribute('aria-expanded', 'false');
    }

    function openMobileDrawer() {
      sidebar.classList.remove('mini');
      sidebar.classList.add('mobile-open');
      if (backdrop) backdrop.classList.add('is-open');
      if (mobileToggle) mobileToggle.setAttribute('aria-expanded', 'true');
    }

    // Inisialisasi desktop vs mobile
    if (isMobile()) {
      sidebar.classList.remove('mini');
    } else {
      sidebar.classList.add('mini');
    }

    // Hover & leave stabil pada elemen #sidebar utama saja
    sidebar.addEventListener('pointerenter', function (e) {
      if (e.pointerType === 'touch' || isMobile()) return;
      expandDesktopSidebar();
    });

    sidebar.addEventListener('pointerleave', function (e) {
      if (e.pointerType === 'touch' || isMobile()) return;
      collapseDesktopSidebar(false);
    });

    // Fallback mouseenter/mouseleave untuk browser tanpa pointer event lengkap
    sidebar.addEventListener('mouseenter', function () {
      if (isMobile()) return;
      expandDesktopSidebar();
    });

    sidebar.addEventListener('mouseleave', function () {
      if (isMobile()) return;
      collapseDesktopSidebar(false);
    });

    // Aksesibilitas keyboard: buka saat fokus masuk, tutup saat fokus keluar
    sidebar.addEventListener('focusin', function () {
      if (!isMobile()) expandDesktopSidebar();
    });

    sidebar.addEventListener('focusout', function (e) {
      if (isMobile()) return;
      if (e.relatedTarget && sidebar.contains(e.relatedTarget)) return;
      if (!sidebar.matches(':hover')) {
        collapseDesktopSidebar(false);
      }
    });

    // Dropdown Kalender & Panduan: buka/tutup saat diklik atau di-tap di semua peran
    sidebar.querySelectorAll('.nav-dropdown details').forEach(function (det) {
      var summary = det.querySelector('summary');
      if (summary) {
        summary.addEventListener('click', function (e) {
          if (!isMobile() && sidebar.classList.contains('mini')) {
            e.preventDefault();
            expandDesktopSidebar();
            det.open = true;
          }
        });
      }
      det.addEventListener('toggle', function () {
        if (det.open) {
          det.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
        }
      });
    });

    // Smartphone: toggle tap drawer
    if (mobileToggle) {
      mobileToggle.addEventListener('click', function (e) {
        e.stopPropagation();
        if (sidebar.classList.contains('mobile-open')) {
          closeMobileDrawer();
        } else {
          openMobileDrawer();
        }
      });
    }

    if (backdrop) {
      backdrop.addEventListener('click', closeMobileDrawer);
    }

    document.addEventListener('click', function (e) {
      if (isMobile() && sidebar.classList.contains('mobile-open')) {
        if (!sidebar.contains(e.target) && e.target !== mobileToggle && (!mobileToggle || !mobileToggle.contains(e.target))) {
          closeMobileDrawer();
        }
      }
    });

    sidebar.querySelectorAll('a.nav-link, .nav-submenu a').forEach(function (link) {
      link.addEventListener('click', function () {
        if (isMobile()) {
          closeMobileDrawer();
        }
      });
    });

    window.addEventListener('resize', function () {
      if (isMobile()) {
        sidebar.classList.remove('mini');
      } else {
        closeMobileDrawer();
        if (!sidebar.matches(':hover')) {
          sidebar.classList.add('mini');
        }
      }
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initSidebar);
  } else {
    initSidebar();
  }
})();
