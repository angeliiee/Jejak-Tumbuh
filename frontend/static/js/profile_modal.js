(function () {
  'use strict';

  var trigger = document.getElementById('openProfileEdit');
  var modal = document.getElementById('profileEditModal');
  if (!trigger || !modal) return;

  var dialog = modal.querySelector('.profile-edit-dialog');
  var closeButton = document.getElementById('closeProfileEdit');
  var message = document.getElementById('profileEditMessage');
  var apiUrl = trigger.getAttribute('data-profile-url') || '/profile';
  var activeProfile = null;

  function showMessage(text, kind) {
    message.textContent = text;
    message.className = 'profile-edit-message ' + (kind === 'success' ? 'is-success' : 'is-error');
    message.hidden = false;
  }

  function setBusy(button, busy) {
    button.disabled = busy;
    button.classList.toggle('is-loading', busy);
  }

  async function requestJson(url, options) {
    var response = await fetch(url, options || {});
    var payload = await response.json().catch(function () { return {}; });
    if (!response.ok || payload.success === false) {
      throw new Error(payload.message || 'Permintaan gagal. Silakan coba lagi.');
    }
    return payload;
  }

  function formatAgeMonths(birthDate) {
    if (!birthDate) return '';
    var parts = birthDate.split('-').map(Number);
    var born = new Date(parts[0], parts[1] - 1, parts[2]);
    if (Number.isNaN(born.getTime())) return '';
    var now = new Date();
    var months = Math.max(0, (now.getFullYear() - born.getFullYear()) * 12 + now.getMonth() - born.getMonth() - (now.getDate() < born.getDate() ? 1 : 0));
    return 'Usia saat ini sekitar ' + months + ' bulan.';
  }

  function fillProfile(profile) {
    activeProfile = profile;
    document.getElementById('profileEditName').value = profile.nama || '';
    document.getElementById('profileEditDusun').value = profile.alamat_dusun || 'Melati';
    document.getElementById('profileEditAddress').value = profile.alamat_lengkap || '';
    var parentField = document.getElementById('profileParentChildField');
    var motherAgeField = document.getElementById('profileMotherAgeField');
    var birthField = document.getElementById('profileBirthField');
    var birthInput = document.getElementById('profileEditBirthDate');
    var birthLabel = document.getElementById('profileBirthLabel');
    var birthHelp = document.getElementById('profileBirthHelp');
    parentField.hidden = profile.role !== 'Orang Tua Balita';
    motherAgeField.hidden = profile.role !== 'Ibu Hamil';
    birthField.hidden = false;

    if (profile.role === 'Orang Tua Balita') {
      birthLabel.textContent = 'Tanggal Lahir Balita';
      var childSelect = document.getElementById('profileEditChild');
      childSelect.replaceChildren();
      (profile.kids || []).forEach(function (kid) {
        var option = document.createElement('option');
        option.value = kid.id_peserta;
        option.textContent = kid.nama + ' (' + kid.id_peserta + ')';
        option.dataset.birthDate = (kid.tanggal_lahir || '').slice(0, 10);
        childSelect.appendChild(option);
      });
      var firstKid = (profile.kids || [])[0];
      birthInput.value = firstKid ? (firstKid.tanggal_lahir || '').slice(0, 10) : '';
      birthHelp.textContent = firstKid ? formatAgeMonths(birthInput.value) : 'Belum ada data balita terhubung.';
    } else {
      birthLabel.textContent = 'Tanggal Lahir Ibu (opsional)';
      birthInput.value = (profile.tanggal_lahir || '').slice(0, 10);
      birthHelp.textContent = 'Usia Ibu dapat diisi langsung bila tanggal lahir tidak tersedia.';
      document.getElementById('profileEditMotherAge').value = profile.usia_ibu_tahun || '';
    }
    message.hidden = true;
    message.textContent = '';
  }

  function openModal() {
    if (modal.parentElement !== document.body) document.body.appendChild(modal);
    modal.hidden = false;
    modal.classList.add('is-open');
    dialog.classList.add('is-open');
    modal.setAttribute('aria-hidden', 'false');
    activeProfile = null;
    requestJson(apiUrl).then(function (payload) {
      fillProfile(payload.profile || {});
      document.getElementById('profileEditName').focus({ preventScroll: true });
    }).catch(function (error) {
      showMessage(error.message, 'error');
    });
  }

  function closeModal() {
    modal.classList.remove('is-open');
    dialog.classList.remove('is-open');
    modal.setAttribute('aria-hidden', 'true');
    modal.hidden = true;
  }

  function postData(data, button) {
    setBusy(button, true);
    requestJson(apiUrl, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
      body: JSON.stringify(data),
    }).then(function (payload) {
      showMessage(payload.message || 'Perubahan berhasil disimpan.', 'success');
      if (data.action === 'password') {
        document.getElementById('profileOldPassword').value = '';
        document.getElementById('profileNewPassword').value = '';
        document.getElementById('profileConfirmPassword').value = '';
      }
      if (data.action === 'biodata') {
        var savedProfile = payload.profile || data;
        var savedName = savedProfile.nama || data.nama;
        var initial = savedName.trim().charAt(0).toUpperCase() || 'U';
        document.querySelectorAll('.sp-name, .user-name-sm, [data-profile-name]').forEach(function (node) {
          node.textContent = savedName;
        });
        document.querySelectorAll('.sp-avatar, .user-avatar-sm').forEach(function (node) {
          node.textContent = initial;
        });
        document.querySelectorAll('[data-profile-dusun]').forEach(function (node) {
          node.textContent = savedProfile.alamat_dusun || data.alamat_dusun || '-';
        });
        if (activeProfile && activeProfile.role === 'Ibu Hamil') {
          document.querySelectorAll('[data-profile-age]').forEach(function (node) {
            node.textContent = savedProfile.usia_ibu_tahun || data.usia_ibu_tahun || '-';
          });
        }
        activeProfile = Object.assign({}, activeProfile, savedProfile);
        window.setTimeout(function () {
          closeModal();
        }, 650);
      }
    }).catch(function (error) {
      showMessage(error.message, 'error');
    }).finally(function () {
      setBusy(button, false);
    });
  }

  trigger.addEventListener('click', openModal);
  closeButton.addEventListener('click', closeModal);
  modal.addEventListener('click', function (event) {
    if (event.target === modal) closeModal();
  });
  document.addEventListener('keydown', function (event) {
    if (event.key === 'Escape' && !modal.hidden) closeModal();
  });

  var childSelect = document.getElementById('profileEditChild');
  var birthInput = document.getElementById('profileEditBirthDate');
  var birthHelp = document.getElementById('profileBirthHelp');
  childSelect.addEventListener('change', function () {
    var option = childSelect.options[childSelect.selectedIndex];
    birthInput.value = option ? option.dataset.birthDate || '' : '';
    birthHelp.textContent = formatAgeMonths(birthInput.value);
  });
  birthInput.addEventListener('change', function () {
    if (activeProfile && activeProfile.role === 'Orang Tua Balita') {
      birthHelp.textContent = formatAgeMonths(birthInput.value);
    }
  });

  document.getElementById('saveProfileBiodata').addEventListener('click', function (event) {
    if (!activeProfile) return showMessage('Data profil belum selesai dimuat.', 'error');
    var data = {
      action: 'biodata',
      nama: document.getElementById('profileEditName').value.trim(),
      alamat_dusun: document.getElementById('profileEditDusun').value,
      alamat_lengkap: document.getElementById('profileEditAddress').value.trim(),
    };
    if (activeProfile.role === 'Orang Tua Balita') {
      data.id_peserta = childSelect.value;
      data.tanggal_lahir = birthInput.value;
    } else {
      data.usia_ibu_tahun = document.getElementById('profileEditMotherAge').value;
      data.tanggal_lahir = birthInput.value;
    }
    postData(data, event.currentTarget);
  });

  document.getElementById('saveProfilePassword').addEventListener('click', function (event) {
    var oldPassword = document.getElementById('profileOldPassword').value;
    var newPassword = document.getElementById('profileNewPassword').value;
    var confirmation = document.getElementById('profileConfirmPassword').value;
    if (!oldPassword || !newPassword || !confirmation) {
      showMessage('Isi password lama, password baru, dan konfirmasi password.', 'error');
      return;
    }
    postData({
      action: 'password',
      password_lama: oldPassword,
      password_baru: newPassword,
      konfirmasi_password: confirmation,
    }, event.currentTarget);
  });
})();
