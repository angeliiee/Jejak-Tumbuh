/**
 * JEJAK TUMBUH — POSYANDU DIGITAL
 * Smooth Scrolling Landing Page, Flexible Usage Guide, Preview Tabs & Demo Auto-Fill
 */

(function () {
  'use strict';

  var parallaxFrame = null;
  var parallaxState = [];

  function computeParallaxTarget(element) {
    if (!element.classList.contains('bg-decor')) return 0;
    var compactMotion = window.matchMedia('(max-width: 860px)').matches;
    var speed = Number(element.getAttribute('data-parallax')) || 0;
    var offset = -window.scrollY * speed;
    var limit = compactMotion ? 8 : 18;
    return Math.max(-limit, Math.min(limit, offset));
  }

  function stepParallax() {
    parallaxFrame = null;
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

    var needsNextFrame = false;
    parallaxState.forEach(function (item) {
      item.target = computeParallaxTarget(item.el);
      var diff = item.target - item.current;
      if (Math.abs(diff) <= 0.05) {
        item.current = item.target;
      } else {
        item.current += diff * 0.16;
        needsNextFrame = true;
      }
      item.el.style.setProperty('--parallax-y', item.current.toFixed(2) + 'px');
    });

    if (needsNextFrame) {
      parallaxFrame = window.requestAnimationFrame(stepParallax);
    }
  }

  function updateParallax(immediate) {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    if (!parallaxState.length) {
      var targets = document.querySelectorAll('.bg-decor[data-parallax]');
      targets.forEach(function (element) {
        var initial = computeParallaxTarget(element);
        parallaxState.push({ el: element, current: initial, target: initial });
        element.style.setProperty('--parallax-y', initial.toFixed(2) + 'px');
      });
      return;
    }
    if (immediate) {
      parallaxState.forEach(function (item) {
        item.target = computeParallaxTarget(item.el);
        item.current = item.target;
        item.el.style.setProperty('--parallax-y', item.current.toFixed(2) + 'px');
      });
      return;
    }
    if (parallaxFrame === null && parallaxState.length) {
      parallaxFrame = window.requestAnimationFrame(stepParallax);
    }
  }

  window.addEventListener('scroll', function () {
    updateParallax(false);
  }, { passive: true });
  window.addEventListener('resize', function () {
    updateParallax(true);
  }, { passive: true });
  updateParallax(true);

  // Scroll Reveal Observer (tanpa menggeser posisi scroll)
  var revealElements = document.querySelectorAll('.reveal-on-scroll');
  if ('IntersectionObserver' in window && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-visible');
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.08 });
    revealElements.forEach(function (el) { observer.observe(el); });
  } else {
    revealElements.forEach(function (el) { el.classList.add('is-visible'); });
  }

  // Mobile Navbar Drawer
  var mobileMenuBtn = document.getElementById('landingMobileToggle');
  var mobileDrawer = document.getElementById('landingMobileDrawer');
  window.closeLandingDrawer = function () {
    if (mobileDrawer) mobileDrawer.setAttribute('hidden', '');
    if (mobileMenuBtn) mobileMenuBtn.setAttribute('aria-expanded', 'false');
  };
  if (mobileMenuBtn && mobileDrawer) {
    mobileMenuBtn.addEventListener('click', function () {
      var isHidden = mobileDrawer.hasAttribute('hidden');
      if (isHidden) {
        mobileDrawer.removeAttribute('hidden');
        mobileMenuBtn.setAttribute('aria-expanded', 'true');
      } else {
        window.closeLandingDrawer();
      }
    });
  }

  function setStepperActive(step) {
    for (var i = 1; i <= 3; i++) {
      var pillEl = document.getElementById('stepper-pill-' + i);
      if (pillEl) {
        pillEl.classList.remove('active', 'done');
        if (i === step) pillEl.classList.add('active');
        else if (i < step) pillEl.classList.add('done');
      }
    }
  }

  // Smooth Stepper Scroll ke Section Tujuan (tanpa lock/lompatan balik)
  window.goToStep = function (step) {
    if (step < 1 || step > 3) return;
    setStepperActive(step);

    var targetSection = document.getElementById('step-' + step);
    if (targetSection) {
      var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      targetSection.scrollIntoView({
        behavior: reduceMotion ? 'auto' : 'smooth',
        block: 'start'
      });
    }
  };

  // Update visual highlight stepper secara pasif mengikuti posisi section saat scroll
  if ('IntersectionObserver' in window) {
    var stepSections = [
      document.getElementById('step-1'),
      document.getElementById('step-2'),
      document.getElementById('step-3')
    ].filter(Boolean);

    if (stepSections.length) {
      var stepObserver = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            var num = Number(entry.target.id.replace('step-', ''));
            if (num >= 1 && num <= 3) setStepperActive(num);
          }
        });
      }, { rootMargin: '-25% 0px -55% 0px', threshold: 0 });
      stepSections.forEach(function (sec) { stepObserver.observe(sec); });
    }
  }

  // Preview Dashboard Tabs
  window.switchPreviewTab = function (roleKey, tabButton) {
    document.querySelectorAll('.preview-tab').forEach(function (btn) {
      btn.classList.remove('active');
    });
    if (tabButton) tabButton.classList.add('active');

    document.querySelectorAll('.preview-panel').forEach(function (panel) {
      panel.classList.remove('active');
    });
    var targetPanel = document.getElementById('preview-panel-' + roleKey);
    if (targetPanel) targetPanel.classList.add('active');
  };

  // Auth Tab Switcher (Login vs Register)
  window.switchAuthTab = function (tab) {
    var tabLogin = document.getElementById('tab-btn-login');
    var tabReg = document.getElementById('tab-btn-reg');
    var formLogin = document.getElementById('form-login');
    var formReg = document.getElementById('form-reg');

    if (tab === 'login') {
      if (tabLogin) tabLogin.classList.add('active');
      if (tabReg) tabReg.classList.remove('active');
      if (formLogin) formLogin.style.display = 'block';
      if (formReg) formReg.style.display = 'none';
    } else {
      if (tabLogin) tabLogin.classList.remove('active');
      if (tabReg) tabReg.classList.add('active');
      if (formLogin) formLogin.style.display = 'none';
      if (formReg) formReg.style.display = 'block';
    }
  };

  // Role-scoped registration fields
  var registrationRole = document.getElementById('registration-role');
  if (registrationRole) {
    var parentFields = document.getElementById('registration-fields-ortu');
    var pregnancyFields = document.getElementById('registration-fields-ibu');
    var nameLabel = document.getElementById('registration-name-label');

    function updateRegistrationFields() {
      var isPregnant = registrationRole.value === 'Ibu Hamil';
      parentFields.hidden = isPregnant;
      parentFields.disabled = isPregnant;
      pregnancyFields.hidden = !isPregnant;
      pregnancyFields.disabled = !isPregnant;
      nameLabel.textContent = isPregnant ? 'Nama Ibu Hamil *' : 'Nama Orang Tua *';
    }

    registrationRole.addEventListener('change', updateRegistrationFields);
    updateRegistrationFields();
  }

  // Interactive six-stage usage guide (in-place switch, tanpa memaksa scroll layar)
  var usageGuide = document.getElementById('usage-guide');
  if (usageGuide) {
    var guidePanels = Array.prototype.slice.call(usageGuide.querySelectorAll('[data-guide-panel]'));
    var guideLinks = Array.prototype.slice.call(usageGuide.querySelectorAll('[data-guide-go]'));
    var guidePrev = document.getElementById('usage-guide-prev');
    var guideNext = document.getElementById('usage-guide-next');
    var guideProgress = document.getElementById('usage-guide-progressbar');
    var guideProgressFill = document.getElementById('usage-guide-progress-fill');
    var guideCount = document.getElementById('usage-guide-count');
    var guidePercent = document.getElementById('usage-guide-percent');
    var activeGuideStep = -1;

    function showGuideStep(step) {
      if (step < 0 || step >= guidePanels.length || step === activeGuideStep) return;
      activeGuideStep = step;

      guidePanels.forEach(function (panel, index) {
        var isActive = index === step;
        panel.removeAttribute('hidden');
        panel.classList.toggle('is-active', isActive);
        panel.setAttribute('aria-hidden', isActive ? 'false' : 'true');
      });

      guideLinks.forEach(function (link, index) {
        link.classList.toggle('is-active', index === step);
        link.classList.toggle('is-done', index < step);
        if (index === step) link.setAttribute('aria-current', 'step');
        else link.removeAttribute('aria-current');
      });

      var current = step + 1;
      var percent = Math.round((current / guidePanels.length) * 100);
      if (guideCount) guideCount.textContent = 'Tahap ' + current + ' dari ' + guidePanels.length;
      if (guidePercent) guidePercent.textContent = percent + '% selesai';
      if (guideProgress) guideProgress.setAttribute('aria-valuenow', String(current));
      if (guideProgressFill) guideProgressFill.style.width = percent + '%';

      if (guidePrev) {
        guidePrev.disabled = step === 0;
        guidePrev.style.opacity = step === 0 ? '0.55' : '1';
      }
      if (guideNext) {
        var nextLabel = guideNext.querySelector('span');
        if (nextLabel) {
          nextLabel.textContent = step === guidePanels.length - 1
            ? 'Lanjut ke Autentikasi'
            : 'Selanjutnya';
        }
      }
    }

    guideLinks.forEach(function (link) {
      link.addEventListener('click', function () {
        var step = Number(link.getAttribute('data-guide-go'));
        showGuideStep(step);
      });
    });

    if (guidePrev) {
      guidePrev.addEventListener('click', function () {
        if (activeGuideStep > 0) {
          showGuideStep(activeGuideStep - 1);
        }
      });
    }

    if (guideNext) {
      guideNext.addEventListener('click', function () {
        if (activeGuideStep >= guidePanels.length - 1) {
          window.goToStep(3);
          return;
        }
        showGuideStep(activeGuideStep + 1);
      });
    }

    showGuideStep(0);
  }

  // 1-Click Demo Account Autofill & Submit
  window.fillDemoAccount = function (emailOrUsername, password, autoSubmit) {
    window.goToStep(3);
    window.switchAuthTab('login');

    var emailInput = document.getElementById('login-email');
    var pwInput = document.getElementById('login-password');
    var submitBtn = document.getElementById('login-submit-btn');

    if (emailInput) emailInput.value = emailOrUsername;
    if (pwInput) pwInput.value = password;
    if (autoSubmit && submitBtn) submitBtn.click();
  };

  // Interactive spotlight trigger for 4 character animations
  var charFocusTimer = null;
  window.triggerCharFocus = function (role) {
    var svg = document.querySelector('.posyandu-animation-svg');
    if (!svg) return;
    var selectorMap = {
      dokter: '.anim-dokter',
      kader: '.anim-kader',
      pregnant: '.anim-pregnant',
      child: '.anim-child'
    };
    document.querySelectorAll('.char-pill').forEach(function (pill) {
      var onclickStr = pill.getAttribute('onclick') || '';
      pill.classList.toggle('is-active', onclickStr.indexOf("'" + role + "'") !== -1);
    });
    var targetElem = svg.querySelector(selectorMap[role] || '.anim-kader');
    if (targetElem) {
      targetElem.focus({ preventScroll: true });
      targetElem.style.filter = 'drop-shadow(0 0 14px rgba(166, 138, 118, 0.8))';
      var tooltip = targetElem.nextElementSibling;
      if (tooltip && tooltip.classList.contains('tooltip-bubble')) {
        tooltip.style.opacity = '1';
        tooltip.style.transform = 'translateY(0)';
      }
      if (charFocusTimer) clearTimeout(charFocusTimer);
      charFocusTimer = setTimeout(function () {
        targetElem.style.filter = '';
        if (tooltip && tooltip.classList.contains('tooltip-bubble')) {
          tooltip.style.opacity = '';
          tooltip.style.transform = '';
        }
        document.querySelectorAll('.char-pill').forEach(function (pill) {
          pill.classList.remove('is-active');
        });
      }, 3200);
    }
  };
})();
