(function () {
  'use strict';

  var trigger = document.getElementById('openKaderProfileEdit');
  var modal = document.getElementById('kaderProfileEditModal');
  if (!trigger || !modal) return;

  var dialog = modal.querySelector('.profile-edit-dialog');
  var apiUrl = trigger.getAttribute('data-profile-url');
  var message = document.getElementById('kaderProfileEditMessage');
  var nameInput = document.getElementById('kaderProfileName');
  var usernameInput = document.getElementById('kaderProfileUsername');
  var phoneInput = document.getElementById('kaderProfileWhatsapp');
  var oldPasswordInput = document.getElementById('kaderProfileOldPassword');
  var newPasswordInput = document.getElementById('kaderProfileNewPassword');
  var confirmPasswordInput = document.getElementById('kaderProfileConfirmPassword');
  var saveButton = document.getElementById('saveKaderProfile');

  function showMessage(text, success) {
    message.textContent = text;
    message.className = 'profile-edit-message ' + (success ? 'is-success' : 'is-error');
    message.hidden = false;
  }

  async function requestJson(options) {
    var response = await fetch(apiUrl, options || {});
    var payload = await response.json().catch(function () { return {}; });
    if (!response.ok || payload.success === false) throw new Error(payload.message || 'Permintaan gagal. Silakan coba lagi.');
    return payload;
  }

  function setOpen(open) {
    modal.hidden = !open;
    modal.classList.toggle('is-open', open);
    dialog.classList.toggle('is-open', open);
    modal.setAttribute('aria-hidden', String(!open));
  }

  trigger.addEventListener('click', function () {
    if (modal.parentElement !== document.body) document.body.appendChild(modal);
    setOpen(true);
    message.hidden = true;
    requestJson().then(function (payload) {
      var profile = payload.profile || {};
      nameInput.value = profile.nama || '';
      usernameInput.value = profile.identity_label || profile.username || profile.email || '';
      phoneInput.value = profile.no_wa_norm || '';
      oldPasswordInput.value = '';
      newPasswordInput.value = '';
      confirmPasswordInput.value = '';
      nameInput.focus({ preventScroll: true });
    }).catch(function (error) { showMessage(error.message, false); });
  });

  document.getElementById('closeKaderProfileEdit').addEventListener('click', function () { setOpen(false); });
  modal.addEventListener('click', function (event) { if (event.target === modal) setOpen(false); });
  document.addEventListener('keydown', function (event) { if (event.key === 'Escape' && !modal.hidden) setOpen(false); });

  saveButton.addEventListener('click', async function () {
    var name = nameInput.value.trim();
    var phone = phoneInput.value.trim();
    var digits = phone.replace(/\D/g, '');
    if (!name || name.length > 150) return showMessage('Nama wajib diisi (maksimal 150 karakter).', false);
    if (!/^[+\d\s().-]+$/.test(phone) || digits.length < 10 || digits.length > 15) {
      return showMessage('Masukkan nomor WhatsApp aktif dengan 10–15 digit.', false);
    }
    var oldPassword = oldPasswordInput.value;
    var newPassword = newPasswordInput.value;
    var confirmation = confirmPasswordInput.value;
    if ((oldPassword || newPassword || confirmation) && !(oldPassword && newPassword && confirmation)) {
      return showMessage('Isi password lama, password baru, dan konfirmasi password untuk mengganti password.', false);
    }
    if (newPassword && newPassword.length < 6) return showMessage('Password baru minimal 6 karakter.', false);
    if (newPassword && newPassword !== confirmation) return showMessage('Konfirmasi password baru tidak cocok.', false);

    saveButton.disabled = true;
    try {
      var payload = await requestJson({
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
        body: JSON.stringify({
          nama: name,
          nomor_wa: phone,
          password_lama: oldPassword,
          password_baru: newPassword,
          konfirmasi_password: confirmation,
        }),
      });
      var savedName = (payload.profile && payload.profile.nama) || name;
      var firstLetter = savedName.trim().charAt(0).toUpperCase() || 'K';
      phoneInput.value = (payload.profile && payload.profile.no_wa_norm) || phone;
      oldPasswordInput.value = '';
      newPasswordInput.value = '';
      confirmPasswordInput.value = '';
      document.querySelectorAll('.sp-name, .user-name-sm, [data-profile-name]').forEach(function (node) { node.textContent = savedName; });
      document.querySelectorAll('.sp-avatar').forEach(function (node) { node.textContent = 'K'; });
      document.querySelectorAll('.user-avatar-sm').forEach(function (node) { node.textContent = firstLetter; });
      document.querySelectorAll('[data-kader-whatsapp]').forEach(function (node) {
        node.textContent = phoneInput.value;
      });
      document.querySelectorAll('[data-kader-whatsapp-link]').forEach(function (node) {
        node.href = 'https://wa.me/' + phoneInput.value.replace(/\D/g, '');
      });
      window.dispatchEvent(new CustomEvent('kader-profile-updated', {
        detail: { nama: savedName, nomor_wa: phoneInput.value },
      }));
      showMessage(payload.message || 'Profil Kader berhasil diperbarui.', true);
      window.setTimeout(function () { setOpen(false); }, 650);
    } catch (error) {
      showMessage(error.message, false);
    } finally {
      saveButton.disabled = false;
    }
  });
})();
