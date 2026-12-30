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

  var landingSlides = Array.prototype.slice.call(document.querySelectorAll('.landing-container > section'));
  var slidePrev = document.getElementById('landing-slide-prev');
  var slideNext = document.getElementById('landing-slide-next');
  var slidePosition = document.getElementById('landing-slide-position');
  var landingFooter = document.getElementById('landingFooter');
  var activeSlideIndex = 0;
  var guideSection = document.getElementById('step-2');
  var guideRoot = document.getElementById('usage-guide');
  var guideTabs = Array.prototype.slice.call(document.querySelectorAll('.usage-guide-step-link'));
  var guideAutoInterval = null;
  var guideResumeTimer = null;
  var guideHovered = false;
  var guideManualPauseUntil = 0;
  var guideActiveStep = 0;
  var guidePanelExitTimers = [];

  function clearGuideAutoCycle() {
    if (guideAutoInterval !== null) {
      window.clearInterval(guideAutoInterval);
      guideAutoInterval = null;
    }
    if (guideResumeTimer !== null) {
      window.clearTimeout(guideResumeTimer);
      guideResumeTimer = null;
    }
  }

  function startGuideAutoCycle() {
    if (!guideSection || activeSlideIndex !== landingSlides.indexOf(guideSection) || guideHovered) return;
    var pauseRemaining = guideManualPauseUntil - Date.now();
    if (pauseRemaining > 0) {
      if (guideResumeTimer === null) {
        guideResumeTimer = window.setTimeout(function () {
          guideResumeTimer = null;
          startGuideAutoCycle();
        }, pauseRemaining);
      }
      return;
    }
    if (guideAutoInterval !== null || guideTabs.length < 2) return;
    guideAutoInterval = window.setInterval(function () {
      if (activeSlideIndex !== landingSlides.indexOf(guideSection) || guideHovered) {
        clearGuideAutoCycle();
        return;
      }
      var nextStep = (guideActiveStep + 1) % guideTabs.length;
      window.switchGuideStep(nextStep, null, true);
    }, 4500);
  }

  function showLandingSlide(index, direction) {
    if (!landingSlides.length) return;
    activeSlideIndex = Math.max(0, Math.min(index, landingSlides.length - 1));
    landingSlides.forEach(function (slide, slideIndex) {
      var active = slideIndex === activeSlideIndex;
      slide.classList.add('landing-slide');
      slide.classList.toggle('is-current', active);
      slide.classList.remove('slide-enter-next', 'slide-enter-prev');
      if (active && direction === 'next') slide.classList.add('slide-enter-next');
      if (active && direction === 'prev') slide.classList.add('slide-enter-prev');
      slide.setAttribute('aria-hidden', active ? 'false' : 'true');
      if (active) slide.classList.add('is-visible');
    });
    if (slidePrev) slidePrev.disabled = activeSlideIndex === 0;
    if (slideNext) {
      slideNext.disabled = activeSlideIndex === landingSlides.length - 1;
      slideNext.setAttribute('aria-label', activeSlideIndex === landingSlides.length - 1 ? 'Bagian terakhir' : 'Bagian berikutnya');
    }
    if (slidePosition) slidePosition.textContent = (activeSlideIndex + 1) + ' / ' + landingSlides.length;
    if (landingFooter) landingFooter.hidden = activeSlideIndex !== landingSlides.length - 1;
    if (guideSection && activeSlideIndex === landingSlides.indexOf(guideSection)) {
      startGuideAutoCycle();
    } else {
      clearGuideAutoCycle();
    }
    var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    window.scrollTo({ top: 0, behavior: reduceMotion ? 'auto' : 'smooth' });
  }

  function navigateLandingSlide(index, direction) {
    var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduceMotion || typeof document.startViewTransition !== 'function') {
      showLandingSlide(index, direction);
      return;
    }
    document.documentElement.setAttribute('data-landing-slide-direction', direction);
    var transition = document.startViewTransition(function () { showLandingSlide(index); });
    transition.finished.then(function () {
      document.documentElement.removeAttribute('data-landing-slide-direction');
    }, function () {
      document.documentElement.removeAttribute('data-landing-slide-direction');
    });
  }

  if (landingSlides.length) showLandingSlide(0);
  if (slidePrev) slidePrev.addEventListener('click', function () { navigateLandingSlide(activeSlideIndex - 1, 'prev'); });
  if (slideNext) slideNext.addEventListener('click', function () { navigateLandingSlide(activeSlideIndex + 1, 'next'); });

  // Navigasi tautan di header/footer memilih slide yang memuat bagian tujuan.
  document.querySelectorAll('a[href^="#"]').forEach(function (link) {
    link.addEventListener('click', function (event) {
      var hash = link.getAttribute('href');
      if (!hash || hash === '#') return;
      var target = document.getElementById(decodeURIComponent(hash.slice(1)));
      var slide = target && target.closest('.landing-container > section');
      var index = slide ? landingSlides.indexOf(slide) : -1;
      if (index >= 0) {
        event.preventDefault();
        showLandingSlide(index);
      }
    });
  });

  // CTA lama menuju section dengan ID step tetap membuka slide yang sesuai.
  window.goToStep = function (step) {
    if (step < 1 || step > 3) return;
    var targetSection = document.getElementById('step-' + step);
    var index = targetSection ? landingSlides.indexOf(targetSection) : -1;
    if (index >= 0) navigateLandingSlide(index, index >= activeSlideIndex ? 'next' : 'prev');
  };

  // Preview Dashboard Tabs
  window.switchPreviewTab = function (roleKey, tabButton) {
    document.querySelectorAll('.preview-tab').forEach(function (btn) {
      btn.classList.remove('active');
      btn.setAttribute('aria-selected', 'false');
    });
    if (tabButton) {
      tabButton.classList.add('active');
      tabButton.setAttribute('aria-selected', 'true');
    }

    document.querySelectorAll('.preview-panel').forEach(function (panel) {
      panel.classList.remove('active');
      panel.hidden = true;
    });
    var targetPanel = document.getElementById('preview-panel-' + roleKey);
    if (targetPanel) {
      targetPanel.hidden = false;
      targetPanel.classList.add('active');
    }
  };

  window.switchGuideStep = function (step, tabButton, automatic) {
    var guidePanels = document.querySelectorAll('.usage-guide-panel');
    if (step < 0 || step >= guidePanels.length) return;
    var previousStep = guideActiveStep;
    var direction = automatic || step === guideActiveStep || step > guideActiveStep ? 'next' : 'prev';
    guideActiveStep = step;
    guidePanels.forEach(function (panel, index) {
      var active = index === step;
      if (guidePanelExitTimers[index] !== undefined) {
        window.clearTimeout(guidePanelExitTimers[index]);
        guidePanelExitTimers[index] = undefined;
      }
      panel.classList.remove('guide-enter-next', 'guide-enter-prev', 'guide-exit-next', 'guide-exit-prev');
      if (index === previousStep && !active) {
        panel.hidden = false;
        panel.classList.add(direction === 'next' ? 'guide-exit-next' : 'guide-exit-prev');
        guidePanelExitTimers[index] = window.setTimeout(function () {
          if (guideActiveStep !== index) panel.hidden = true;
          panel.classList.remove('guide-exit-next', 'guide-exit-prev');
          guidePanelExitTimers[index] = undefined;
        }, 280);
      } else {
        panel.hidden = !active;
      }
      panel.classList.toggle('is-active', active);
      if (active) panel.classList.add(direction === 'next' ? 'guide-enter-next' : 'guide-enter-prev');
      panel.setAttribute('aria-hidden', active ? 'false' : 'true');
    });
    guideTabs.forEach(function (tab, index) {
      var active = index === step;
      tab.classList.toggle('is-active', active);
      tab.setAttribute('aria-selected', active ? 'true' : 'false');
      if (active) tab.setAttribute('aria-current', 'step');
      else tab.removeAttribute('aria-current');
    });
    if (tabButton) tabButton.focus({ preventScroll: true });
    if (!automatic) {
      guideManualPauseUntil = Date.now() + 6000;
      clearGuideAutoCycle();
      startGuideAutoCycle();
    }
  };

  if (guideRoot) {
    guideRoot.addEventListener('mouseenter', function () {
      guideHovered = true;
      if (guideAutoInterval !== null) {
        window.clearInterval(guideAutoInterval);
        guideAutoInterval = null;
      }
    });
    guideRoot.addEventListener('mouseleave', function () {
      guideHovered = false;
      startGuideAutoCycle();
    });
  }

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
    var addressFields = document.getElementById('registration-address-fields');
    var nameLabel = document.getElementById('registration-name-label');
    var nameInput = document.getElementById('registration-name');

    function updateRegistrationFields() {
      var isPregnant = registrationRole.value === 'Ibu Hamil';
      parentFields.hidden = isPregnant;
      parentFields.disabled = isPregnant;
      pregnancyFields.hidden = !isPregnant;
      pregnancyFields.disabled = !isPregnant;
      addressFields.hidden = false;
      addressFields.disabled = false;
      nameLabel.textContent = isPregnant ? 'Nama Ibu Hamil *' : 'Nama Orang Tua *';
      nameInput.placeholder = isPregnant ? 'Nama lengkap ibu hamil' : 'Nama lengkap orang tua';
    }

    registrationRole.addEventListener('change', updateRegistrationFields);
    updateRegistrationFields();
  }

  var registrationForm = document.getElementById('form-reg');
  var registrationEmail = document.getElementById('registration-email');
  if (registrationForm && registrationEmail) {
    registrationEmail.addEventListener('input', function () {
      registrationEmail.setCustomValidity('');
    });
    registrationForm.addEventListener('submit', function (event) {
      var email = registrationEmail.value.trim();
      if (!email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
        event.preventDefault();
        registrationEmail.setCustomValidity('Masukkan alamat email aktif yang valid.');
        registrationEmail.reportValidity();
      } else {
        registrationEmail.value = email;
        registrationEmail.setCustomValidity('');
      }
    });
  }

  // 1-Click Demo Account Autofill & Submit
  window.fillDemoAccount = function (registeredName, password, autoSubmit) {
    window.goToStep(3);
    window.switchAuthTab('login');

    var nameInput = document.getElementById('login-name');
    var pwInput = document.getElementById('login-password');
    var submitBtn = document.getElementById('login-submit-btn');

    if (nameInput) nameInput.value = registeredName;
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
