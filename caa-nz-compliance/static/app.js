/* CAA NZ Compliance & Regulatory Reporting Frontend Application */

const TOKEN_STORAGE_KEY = 'caa_nz_session_token';

let state = {
  token: localStorage.getItem(TOKEN_STORAGE_KEY) || '',
  currentUser: null,
  loginProfile: 'AIRLINE', // 'AIRLINE' | 'CAA_ANALYST'
  publicOperators: [],
  data: null,
  charts: {
    category: null,
    riskBand: null,
    operatorRate: null,
    rulePart: null,
  },
};

function todayISO() {
  return new Date().toISOString().slice(0, 10);
}

function addDaysISO(dateStr, days) {
  const dt = new Date(dateStr + 'T00:00:00');
  dt.setDate(dt.getDate() + days);
  return dt.toISOString().slice(0, 10);
}

function escapeHtml(text) {
  if (text === null || text === undefined) return '';
  return String(text)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function showToast(msg, isError = false) {
  const el = document.getElementById('toastBanner');
  if (!el) return;
  el.textContent = msg;
  el.className = `fixed bottom-5 right-5 z-50 max-w-md px-4 py-3 rounded-xl shadow-2xl border text-sm font-medium transition-all ${
    isError
      ? 'bg-rose-950 text-rose-100 border-rose-500'
      : 'bg-[#142B54] text-white border-sky-400'
  }`;
  el.classList.remove('hidden');
  setTimeout(() => {
    el.classList.add('hidden');
  }, 4500);
}

async function apiFetch(url, options = {}) {
  const headers = Object.assign({}, options.headers || {});
  if (state.token) {
    headers['Authorization'] = `Bearer ${state.token}`;
  }
  const res = await fetch(url, Object.assign({}, options, { headers }));
  if (res.status === 401 && !url.startsWith('/api/auth/')) {
    clearSessionAndShowLogin('Your session has expired. Please sign in again.');
  }
  return res;
}

// ==========================================
// AUTHENTICATION & LOGIN GATEWAY
// ==========================================
async function loadPublicOperators() {
  try {
    const res = await fetch('/api/public/operators');
    if (!res.ok) return;
    const body = await res.json();
    state.publicOperators = body.operators || [];
    const regOpSel = document.getElementById('regOperatorId');
    if (regOpSel) {
      regOpSel.innerHTML = state.publicOperators
        .map((op) => `<option value="${op.id}">${escapeHtml(op.name)} (${escapeHtml(op.aoc_number)})</option>`)
        .join('');
    }
  } catch (err) {
    console.error('Could not load operators list:', err);
  }
}

function clearSessionAndShowLogin(noticeMsg = '') {
  state.token = '';
  state.currentUser = null;
  state.data = null;
  localStorage.removeItem(TOKEN_STORAGE_KEY);
  document.getElementById('appShell').classList.add('hidden');
  document.getElementById('loginView').classList.remove('hidden');
  closeUsersModal();
  closeInspectorModal();
  if (noticeMsg) {
    showToast(noticeMsg, true);
  }
}

function switchAuthTab(tab) {
  const loginForm = document.getElementById('loginForm');
  const regForm = document.getElementById('registerForm');
  const btnLogin = document.getElementById('btnAuthTabLogin');
  const btnReg = document.getElementById('btnAuthTabRegister');

  document.getElementById('loginErrorBox').classList.add('hidden');
  document.getElementById('registerErrorBox').classList.add('hidden');

  if (tab === 'LOGIN') {
    loginForm.classList.remove('hidden');
    regForm.classList.add('hidden');
    btnLogin.className = 'py-3.5 text-sm font-bold text-[#142B54] tab-active';
    btnReg.className = 'py-3.5 text-sm font-bold text-slate-500 hover:text-[#142B54]';
  } else {
    loginForm.classList.add('hidden');
    regForm.classList.remove('hidden');
    btnReg.className = 'py-3.5 text-sm font-bold text-[#142B54] tab-active';
    btnLogin.className = 'py-3.5 text-sm font-bold text-slate-500 hover:text-[#142B54]';
  }
}

function selectLoginProfile(profile) {
  state.loginProfile = profile;
  const btnAir = document.getElementById('loginProfileBtnAirline');
  const btnCaa = document.getElementById('loginProfileBtnCAA');
  if (profile === 'AIRLINE') {
    btnAir.className = 'p-3 rounded-xl border-2 border-[#234388] bg-sky-50 text-left transition';
    btnCaa.className = 'p-3 rounded-xl border-2 border-slate-200 bg-white hover:border-slate-300 text-left transition';
  } else {
    btnCaa.className = 'p-3 rounded-xl border-2 border-amber-500 bg-amber-50 text-left transition';
    btnAir.className = 'p-3 rounded-xl border-2 border-slate-200 bg-white hover:border-slate-300 text-left transition';
  }
}

function quickFillLogin(profile, username, password) {
  switchAuthTab('LOGIN');
  selectLoginProfile(profile);
  document.getElementById('loginUsername').value = username;
  document.getElementById('loginPassword').value = password;
  document.getElementById('loginErrorBox').classList.add('hidden');
}

function toggleRegisterOperatorField() {
  const checked = document.querySelector('input[name="regProfileType"]:checked');
  const val = checked ? checked.value : 'AIRLINE';
  const wrap = document.getElementById('regOperatorWrapper');
  if (val === 'AIRLINE') wrap.classList.remove('hidden');
  else wrap.classList.add('hidden');
}

async function submitLoginForm(e) {
  e.preventDefault();
  const errBox = document.getElementById('loginErrorBox');
  errBox.classList.add('hidden');

  const payload = {
    expected_profile: state.loginProfile,
    username: document.getElementById('loginUsername').value.trim(),
    password: document.getElementById('loginPassword').value,
  };

  try {
    const res = await fetch('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const body = await res.json();
    if (!res.ok) {
      errBox.textContent = body.error || 'Authentication failed.';
      errBox.classList.remove('hidden');
      return;
    }

    state.token = body.token;
    state.currentUser = body.user;
    localStorage.setItem(TOKEN_STORAGE_KEY, state.token);
    document.getElementById('loginForm').reset();
    showAuthenticatedApp();
    await loadBootstrap();
    showToast(`Signed in as ${body.user.full_name} (${body.user.profile_type === 'AIRLINE' ? 'Profile 1: Airline' : 'Profile 2: CAA NZ'}).`);
  } catch (err) {
    errBox.textContent = 'Network error connecting to CAA NZ authentication service.';
    errBox.classList.remove('hidden');
  }
}

async function submitRegisterForm(e) {
  e.preventDefault();
  const errBox = document.getElementById('registerErrorBox');
  errBox.classList.add('hidden');

  const profileType = document.querySelector('input[name="regProfileType"]:checked').value;
  const payload = {
    profile_type: profileType,
    operator_id: profileType === 'AIRLINE' ? document.getElementById('regOperatorId').value : '',
    full_name: document.getElementById('regFullName').value.trim(),
    role_title: document.getElementById('regRoleTitle').value.trim(),
    username: document.getElementById('regUsername').value.trim(),
    password: document.getElementById('regPassword').value,
  };

  try {
    const res = await fetch('/api/auth/register', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const body = await res.json();
    if (!res.ok) {
      errBox.textContent = body.error || 'Could not register account.';
      errBox.classList.remove('hidden');
      return;
    }

    state.token = body.token;
    state.currentUser = body.user;
    localStorage.setItem(TOKEN_STORAGE_KEY, state.token);
    document.getElementById('registerForm').reset();
    toggleRegisterOperatorField();
    showAuthenticatedApp();
    await loadBootstrap();
    showToast(`Created account '${body.user.username}' and signed in.`);
  } catch (err) {
    errBox.textContent = 'Network error during user registration.';
    errBox.classList.remove('hidden');
  }
}

async function logoutUser() {
  try {
    if (state.token) {
      await apiFetch('/api/auth/logout', { method: 'POST' });
    }
  } catch {
    // Ignore logout network error
  }
  clearSessionAndShowLogin();
  showToast('Signed out cleanly.');
}

function showAuthenticatedApp() {
  document.getElementById('loginView').classList.add('hidden');
  document.getElementById('appShell').classList.remove('hidden');
  renderAuthHeaderAndProfileView();
}

function renderAuthHeaderAndProfileView() {
  const user = state.currentUser;
  if (!user) return;

  const isAirline = user.profile_type === 'AIRLINE';
  const badge = document.getElementById('headerProfileBadge');
  badge.textContent = isAirline ? '✈️ Profile 1: Airline' : '🛡️ Profile 2: CAA NZ';
  badge.className = isAirline
    ? 'text-[11px] font-bold px-2 py-0.5 rounded bg-sky-500 text-white'
    : 'text-[11px] font-bold px-2 py-0.5 rounded bg-amber-400 text-slate-900';

  document.getElementById('headerUserName').textContent = user.full_name;
  document.getElementById('headerUserMeta').textContent = `${user.role_title} • @${user.username}`;

  const airSec = document.getElementById('viewProfileAirline');
  const caaSec = document.getElementById('viewProfileCAA');
  const ctxAir = document.getElementById('contextAirlineBar');
  const ctxCaa = document.getElementById('contextCAABar');

  if (isAirline) {
    airSec.classList.remove('hidden');
    caaSec.classList.add('hidden');
    ctxAir.classList.remove('hidden');
    ctxAir.classList.add('flex');
    ctxCaa.classList.add('hidden');
    ctxCaa.classList.remove('flex');
    document.getElementById('activeAirlineLabel').textContent = `${user.operator_name} (${user.aoc_number})`;
  } else {
    airSec.classList.add('hidden');
    caaSec.classList.remove('hidden');
    ctxCaa.classList.remove('hidden');
    ctxCaa.classList.add('flex');
    ctxAir.classList.add('hidden');
    ctxAir.classList.remove('flex');
    document.getElementById('activeInspectorLabel').textContent = `${user.full_name} — ${user.role_title}`;
  }
}

async function initApp() {
  await loadPublicOperators();
  if (!state.token) {
    clearSessionAndShowLogin();
    return;
  }
  try {
    const res = await apiFetch('/api/auth/me');
    if (!res.ok) {
      clearSessionAndShowLogin();
      return;
    }
    const body = await res.json();
    state.currentUser = body.user;
    showAuthenticatedApp();
    await loadBootstrap();
  } catch {
    clearSessionAndShowLogin();
  }
}

async function loadBootstrap() {
  if (!state.token) return;
  try {
    const res = await apiFetch('/api/bootstrap');
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    state.data = await res.json();
    if (state.data.current_user) {
      state.currentUser = state.data.current_user;
    }
    populateSelectors();
    renderAll();
  } catch (err) {
    console.error('Failed to load CAA data:', err);
    showToast('Could not connect to CAA compliance backend.', true);
  }
}

function populateSelectors() {
  const ops = state.data.operators || [];
  const triageOpSel = document.getElementById('triageFilterOperator');
  if (triageOpSel) {
    const prev = triageOpSel.value || 'ALL';
    triageOpSel.innerHTML =
      '<option value="ALL">All Operators</option>' +
      ops.map((op) => `<option value="${op.id}">${escapeHtml(op.name)}</option>`).join('');
    triageOpSel.value = prev;
  }

  const modalOpSel = document.getElementById('modalUserOperatorId');
  if (modalOpSel) {
    modalOpSel.innerHTML = ops
      .map((op) => `<option value="${op.id}">${escapeHtml(op.name)} (${escapeHtml(op.aoc_number)})</option>`)
      .join('');
  }

  const adSel = document.getElementById('occAerodrome');
  if (adSel && adSel.options.length === 0) {
    adSel.innerHTML = (state.data.aerodromes || [])
      .map((a) => `<option value="${a.icao}">${a.icao} — ${escapeHtml(a.name)}</option>`)
      .join('');
  }

  const ataSel = document.getElementById('occATA');
  if (ataSel && ataSel.options.length === 0) {
    ataSel.innerHTML = (state.data.ata_chapters || [])
      .map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`)
      .join('');
  }

  const dateInput = document.getElementById('occDate');
  if (dateInput && !dateInput.value) {
    dateInput.value = todayISO();
  }
  const dueInput = document.getElementById('statDueDate');
  if (dueInput && !dueInput.value) {
    dueInput.value = addDaysISO(todayISO(), 20);
  }
}

function exportOccurrencesCsv() {
  if (!state.token) return;
  window.location.href = `/api/export/occurrences.csv?token=${encodeURIComponent(state.token)}`;
}

// ==========================================
// USER DIRECTORY & ADD USER MODAL
// ==========================================
function openUsersModal() {
  if (!state.currentUser || !state.data) return;
  const isCaa = state.currentUser.profile_type === 'CAA_ANALYST';
  const profSel = document.getElementById('modalUserProfileType');
  const opSel = document.getElementById('modalUserOperatorId');
  const scopeNote = document.getElementById('addUserScopeNote');

  if (isCaa) {
    profSel.disabled = false;
    opSel.disabled = false;
    scopeNote.textContent = 'CAA NZ Directorate Authority: you can provision users for any Airline AOC or CAA Analyst profile.';
  } else {
    profSel.value = 'AIRLINE';
    profSel.disabled = true;
    opSel.value = state.currentUser.operator_id;
    opSel.disabled = true;
    scopeNote.textContent = `Scoped to ${state.currentUser.operator_name}. To register under another profile, sign out to the Login gateway.`;
  }

  toggleModalUserOperatorField();
  renderUsersDirectory();
  document.getElementById('usersModal').classList.remove('hidden');
}

function closeUsersModal() {
  const modal = document.getElementById('usersModal');
  if (modal) modal.classList.add('hidden');
}

function toggleModalUserOperatorField() {
  const val = document.getElementById('modalUserProfileType').value;
  const wrap = document.getElementById('modalUserOperatorWrapper');
  if (val === 'AIRLINE') wrap.classList.remove('hidden');
  else wrap.classList.add('hidden');
}

function renderUsersDirectory() {
  const users = (state.data && state.data.users) || [];
  const tbody = document.getElementById('usersDirectoryBody');
  const isCaa = state.currentUser && state.currentUser.profile_type === 'CAA_ANALYST';

  if (!tbody) return;
  tbody.innerHTML = users
    .map((u) => {
      const profBadge =
        u.profile_type === 'CAA_ANALYST'
          ? '<span class="px-2 py-0.5 rounded bg-amber-100 text-amber-900 font-bold text-[10px]">Profile 2: CAA NZ</span>'
          : '<span class="px-2 py-0.5 rounded bg-sky-100 text-sky-900 font-bold text-[10px]">Profile 1: Airline</span>';
      const statusBadge = u.is_active
        ? '<span class="text-emerald-700 font-bold">Active</span>'
        : '<span class="text-rose-700 font-bold">Disabled</span>';
      const canToggle = isCaa && state.currentUser.id !== u.id;
      const actionBtn = canToggle
        ? `<button onclick="toggleUserActive(${u.id}, ${!u.is_active})" class="px-2 py-1 rounded border text-[11px] font-semibold ${
            u.is_active ? 'border-rose-300 text-rose-700 hover:bg-rose-50' : 'border-emerald-300 text-emerald-700 hover:bg-emerald-50'
          }">${u.is_active ? 'Deactivate' : 'Activate'}</button>`
        : '<span class="text-[11px] text-slate-400">—</span>';

      return `
        <tr class="hover:bg-slate-50">
          <td class="py-2 px-3">
            <div class="font-bold text-[#142B54]">${escapeHtml(u.full_name)}</div>
            <div class="font-mono text-[11px] text-slate-500">@${escapeHtml(u.username)}</div>
          </td>
          <td class="py-2 px-3">${profBadge}</td>
          <td class="py-2 px-3">${escapeHtml(u.operator_name)}</td>
          <td class="py-2 px-3">${escapeHtml(u.role_title)}</td>
          <td class="py-2 px-3">${statusBadge}</td>
          <td class="py-2 px-3">${actionBtn}</td>
        </tr>
      `;
    })
    .join('');
}

async function submitAddUserModal(e) {
  e.preventDefault();
  const profileType = document.getElementById('modalUserProfileType').value;
  const payload = {
    profile_type: profileType,
    operator_id: profileType === 'AIRLINE' ? document.getElementById('modalUserOperatorId').value : '',
    full_name: document.getElementById('modalUserFullName').value.trim(),
    role_title: document.getElementById('modalUserRole').value.trim(),
    username: document.getElementById('modalUserUsername').value.trim(),
    password: document.getElementById('modalUserPassword').value,
  };

  try {
    const res = await apiFetch('/api/users', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const body = await res.json();
    if (!res.ok) {
      showToast(body.error || 'Could not add user.', true);
      return;
    }
    showToast(`Added user '@${body.user.username}' to ${body.user.profile_type} profile.`);
    document.getElementById('addUserModalForm').reset();
    if (state.currentUser.profile_type === 'AIRLINE') {
      document.getElementById('modalUserProfileType').value = 'AIRLINE';
      document.getElementById('modalUserOperatorId').value = state.currentUser.operator_id;
    }
    toggleModalUserOperatorField();
    await loadBootstrap();
    renderUsersDirectory();
  } catch {
    showToast('Network error adding user.', true);
  }
}

async function toggleUserActive(userId, nextActive) {
  try {
    const res = await apiFetch(`/api/users/${userId}/status`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ is_active: nextActive }),
    });
    const body = await res.json();
    if (!res.ok) {
      showToast(body.error || 'Failed to update user status.', true);
      return;
    }
    showToast(`Updated '${body.user.username}' status.`);
    await loadBootstrap();
    renderUsersDirectory();
  } catch {
    showToast('Network error updating user.', true);
  }
}

// ==========================================
// SUB-TAB SWITCHING
// ==========================================
function switchAirlineTab(tabId) {
  ['tabAirlineOccurrence', 'tabAirlineStats', 'tabAirlineSMS', 'tabAirlineDocket'].forEach((id) => {
    document.getElementById(id).classList.add('hidden');
  });
  document.getElementById(tabId).classList.remove('hidden');

  const btnMap = {
    tabAirlineOccurrence: 'btnAirOcc',
    tabAirlineStats: 'btnAirStats',
    tabAirlineSMS: 'btnAirSMS',
    tabAirlineDocket: 'btnAirDocket',
  };
  Object.entries(btnMap).forEach(([tid, bid]) => {
    const b = document.getElementById(bid);
    if (!b) return;
    if (tid === tabId) b.classList.add('tab-active');
    else b.classList.remove('tab-active');
  });
}

function switchCAATab(tabId) {
  ['tabCAADashboard', 'tabCAATriage', 'tabCAAStatsSms', 'tabCAARulesAudit'].forEach((id) => {
    document.getElementById(id).classList.add('hidden');
  });
  document.getElementById(tabId).classList.remove('hidden');

  const btnMap = {
    tabCAADashboard: 'btnCaaDash',
    tabCAATriage: 'btnCaaTriage',
    tabCAAStatsSms: 'btnCaaStatsSms',
    tabCAARulesAudit: 'btnCaaRules',
  };
  Object.entries(btnMap).forEach(([tid, bid]) => {
    const b = document.getElementById(bid);
    if (!b) return;
    if (tid === tabId) b.classList.add('tab-active');
    else b.classList.remove('tab-active');
  });

  if (tabId === 'tabCAADashboard') {
    setTimeout(renderCharts, 50);
  }
}

function renderAll() {
  if (!state.data || !state.currentUser) return;
  renderAuthHeaderAndProfileView();
  updateOccurrenceFormRules();
  if (state.currentUser.profile_type === 'AIRLINE') {
    renderAirlineProfile();
  } else {
    renderCAAProfile();
  }
}

// ==========================================
// PROFILE 1: AIRLINE OPERATOR LOGIC
// ==========================================
function updateOccurrenceFormRules() {
  const formType = document.getElementById('occFormType').value;
  const severity = document.getElementById('occSeverity').value;
  const occDate = document.getElementById('occDate').value || todayISO();

  const due14 = addDaysISO(occDate, 14);
  const due90 = addDaysISO(occDate, 90);
  const elapsed = Math.max(
    0,
    Math.round((new Date(todayISO() + 'T00:00:00') - new Date(occDate + 'T00:00:00')) / 86400000)
  );

  const chkCompWrap = document.getElementById('chkComponentWrapper');
  const chkWreckWrap = document.getElementById('chkWreckageWrapper');

  if (formType === 'CA005D') chkCompWrap.classList.remove('hidden');
  else chkCompWrap.classList.add('hidden');

  if (severity === 'Accident') chkWreckWrap.classList.remove('hidden');
  else chkWreckWrap.classList.add('hidden');

  const box = document.getElementById('occRuleNoticeBox');
  const lateWarning =
    elapsed > 14
      ? `<span class="text-rose-700 font-bold">⚠️ Notice: Occurrence is ${elapsed} days old — exceeds Rule 12.57 14-day limit. Immediate submission required with late justification.</span>`
      : `<span class="text-emerald-700 font-semibold">✅ Within Rule 12.57 14-day statutory window (Day ${elapsed} of 14; due ${due14}).</span>`;

  const immediateNotice =
    severity === 'Accident' || severity === 'Serious Incident'
      ? `<div class="mt-1 text-rose-800 font-semibold">🚨 CAR 12.55 / Civil Aviation Act 2023: ${severity} requires immediate notification ("as soon as practicable") to CAA NZ on 0508 472 338 in addition to this filing.</div>`
      : '';

  box.innerHTML = `
    <div>
      <strong>Applicable Deadlines:</strong> Rule 12.57 Details Due: <strong>${due14}</strong> • Rule 12.59 Investigation Report Due (90d): <strong>${due90}</strong>
    </div>
    <div class="mt-1">${lateWarning}</div>
    ${immediateNotice}
  `;
}

function renderAirlineProfile() {
  const ops = state.data.operators || [];
  const opId = state.currentUser.operator_id;
  const op = ops.find((o) => o.id === opId) || ops[0];
  if (!op) return;

  document.getElementById('operatorBadgeMeta').textContent = `${op.cert_parts} • Base: ${op.base_aerodrome}`;
  document.getElementById('opCardAOC').textContent = op.aoc_number;
  document.getElementById('opCardMaturity').textContent = op.sms_maturity_tier;
  document.getElementById('opCardName').textContent = op.name;
  document.getElementById('opCardRules').textContent = op.cert_parts;
  document.getElementById('opCardBase').textContent = op.base_aerodrome;
  document.getElementById('opCardCE').textContent = op.chief_executive;
  document.getElementById('opCardSafety').textContent = op.safety_manager;
  document.getElementById('opCardMaint').textContent = op.maintenance_controller;

  const myOcc = (state.data.occurrences || []).filter((o) => o.operator_id === op.id);
  const myStats = (state.data.operating_stats || []).filter((s) => s.operator_id === op.id);
  const mySms = (state.data.sms_declarations || []).filter((d) => d.operator_id === op.id);

  const onTimePct = myOcc.length
    ? Math.round((myOcc.filter((o) => o.on_time_12_57).length / myOcc.length) * 100)
    : 100;
  const openCount = myOcc.filter((o) => !o.status.includes('Closed')).length;

  document.getElementById('opStatOnTime').textContent = `${onTimePct}%`;
  document.getElementById('opStatOpen').textContent = openCount;

  const smsSp = document.getElementById('smsSeniorPerson');
  if (smsSp && !smsSp.value) {
    smsSp.value = `${state.currentUser.full_name} (${state.currentUser.role_title})`;
  }

  const docketBody = document.getElementById('airlineDocketBody');
  docketBody.innerHTML = '';
  if (myOcc.length === 0) {
    docketBody.innerHTML =
      '<tr><td colspan="7" class="py-5 text-center text-slate-400">No occurrences filed yet for this AOC holder.</td></tr>';
  } else {
    myOcc.forEach((o) => {
      const tr = document.createElement('tr');
      tr.className = 'hover:bg-slate-50';
      tr.innerHTML = `
        <td class="py-2.5 px-3">
          <div class="font-bold text-[#142B54]">${escapeHtml(o.caa_ref)}</div>
          <span class="text-[11px] font-semibold px-1.5 py-0.5 rounded bg-slate-100 border border-slate-300">${escapeHtml(o.form_type)}</span>
        </td>
        <td class="py-2.5 px-3">
          <div class="font-semibold">${escapeHtml(o.occurrence_date)}</div>
          <div class="text-xs text-slate-500 font-mono">${escapeHtml(o.aircraft_reg)} (${escapeHtml(o.aerodrome)})</div>
        </td>
        <td class="py-2.5 px-3 max-w-xs">
          <div class="font-semibold text-slate-800">${escapeHtml(o.title)}</div>
          <div class="text-[11px] text-slate-500">${escapeHtml(o.rule_part)} • ${escapeHtml(o.severity)}</div>
        </td>
        <td class="py-2.5 px-3 text-xs">
          ${
            o.on_time_12_57
              ? `<span class="text-emerald-700 font-semibold">✅ ${o.days_to_submit}d</span>`
              : `<span class="text-rose-700 font-bold">⚠️ Late (${o.days_to_submit}d)</span>`
          }
        </td>
        <td class="py-2.5 px-3 text-xs">
          <div>Due ${escapeHtml(o.rule_12_59_due)}</div>
          <span class="text-[11px] text-slate-500">${o.days_remaining_90d}d remaining</span>
        </td>
        <td class="py-2.5 px-3">
          ${riskBadge(o.risk_band, o.risk_score)}
        </td>
        <td class="py-2.5 px-3 text-xs">
          <div class="font-semibold text-[#142B54]">${escapeHtml(o.status)}</div>
          ${
            o.finding_issued
              ? `<div class="text-rose-700 font-bold mt-0.5">⚠️ CAR Finding Issued (Due: ${escapeHtml(o.corrective_action_due || 'TBD')})</div>`
              : ''
          }
          ${
            o.inspector_notes
              ? `<div class="text-slate-600 mt-0.5 italic">"${escapeHtml(o.inspector_notes)}"</div>`
              : '<div class="text-slate-400">Awaiting CAA Inspector notes</div>'
          }
        </td>
      `;
      docketBody.appendChild(tr);
    });
  }

  const statsBody = document.getElementById('airlineStatsBody');
  statsBody.innerHTML = myStats.length
    ? myStats
        .map(
          (s) => `
      <tr>
        <td class="py-2 px-3">
          <div class="font-bold text-[#142B54]">${escapeHtml(s.stat_ref)}</div>
          <div class="text-[11px] text-slate-500">${escapeHtml(s.reporting_period)}</div>
        </td>
        <td class="py-2 px-3 font-semibold">${Number(s.hours_flown).toLocaleString()} hrs</td>
        <td class="py-2 px-3">${Number(s.flights_a_to_b).toLocaleString()} / ${Number(s.flights_same_aerodrome).toLocaleString()}</td>
        <td class="py-2 px-3">
          <span class="px-2 py-0.5 rounded text-[11px] font-semibold ${
            s.status.includes('Verified') ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-amber-50 text-amber-800 border border-amber-200'
          }">${escapeHtml(s.status)}</span>
        </td>
      </tr>`
        )
        .join('')
    : '<tr><td colspan="4" class="py-4 text-center text-slate-400">No Rule 12.151 statistical returns submitted yet.</td></tr>';

  const smsBody = document.getElementById('airlineSmsBody');
  smsBody.innerHTML = mySms.length
    ? mySms
        .map(
          (d) => `
      <tr>
        <td class="py-2 px-3">
          <div class="font-bold text-[#142B54]">${escapeHtml(d.decl_ref)}</div>
          <div class="text-[11px] text-slate-500">${escapeHtml(d.submission_type)}</div>
        </td>
        <td class="py-2 px-3 font-bold">${d.audit_score}% <span class="text-[11px] text-slate-500 font-normal">(${d.open_cars} CARs)</span></td>
        <td class="py-2 px-3">
          <span class="px-2 py-0.5 rounded text-[11px] font-semibold ${
            d.status.includes('Accepted') ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-blue-50 text-blue-800 border border-blue-200'
          }">${escapeHtml(d.status)}</span>
        </td>
      </tr>`
        )
        .join('')
    : '<tr><td colspan="3" class="py-4 text-center text-slate-400">No Part 100/119 filings yet.</td></tr>';
}

async function submitOccurrenceForm(e) {
  e.preventDefault();
  const payload = {
    operator_id: state.currentUser.operator_id,
    form_type: document.getElementById('occFormType').value,
    severity: document.getElementById('occSeverity').value,
    occurrence_date: document.getElementById('occDate').value,
    aircraft_reg: document.getElementById('occReg').value,
    aircraft_type: document.getElementById('occType').value,
    aerodrome: document.getElementById('occAerodrome').value,
    rule_part: document.getElementById('occRulePart').value,
    category: document.getElementById('occCategory').value,
    phase_of_flight: document.getElementById('occPhase').value,
    ata_chapter: document.getElementById('occATA').value,
    title: document.getElementById('occTitle').value,
    sms_hazard_id: document.getElementById('occSmsId').value,
    description: document.getElementById('occDesc').value,
    immediate_action: document.getElementById('occAction').value,
    component_retained_14d: document.getElementById('occComponentRetained').checked,
    wreckage_preserved: document.getElementById('occWreckagePreserved').checked,
  };

  try {
    const res = await apiFetch('/api/occurrences', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const body = await res.json();
    if (!res.ok) {
      showToast(body.error || 'Submission rejected by NZCAR validation.', true);
      return;
    }
    showToast(`Submitted ${body.record.caa_ref} (${body.record.form_type}) to CAA NZ.`);
    document.getElementById('occurrenceForm').reset();
    document.getElementById('occDate').value = todayISO();
    await loadBootstrap();
    switchAirlineTab('tabAirlineDocket');
  } catch (err) {
    showToast('Network error submitting occurrence.', true);
  }
}

async function submitStatsForm(e) {
  e.preventDefault();
  const payload = {
    operator_id: state.currentUser.operator_id,
    reporting_period: document.getElementById('statPeriod').value,
    return_schedule: document.getElementById('statSchedule').value,
    due_date: document.getElementById('statDueDate').value,
    hours_flown: document.getElementById('statHours').value,
    flights_a_to_b: document.getElementById('statFlightsAB').value,
    flights_same_aerodrome: document.getElementById('statFlightsSame').value,
    passengers_carried: document.getElementById('statPassengers').value,
    freight_only_flights: document.getElementById('statFreightFlights').value,
    freight_tonnes: document.getElementById('statFreightTonnes').value,
  };

  try {
    const res = await apiFetch('/api/operating-stats', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const body = await res.json();
    if (!res.ok) {
      showToast(body.error || 'Validation failed.', true);
      return;
    }
    showToast(`Submitted ${body.record.stat_ref} under CAR Part 12.151.`);
    document.getElementById('statsForm').reset();
    document.getElementById('statDueDate').value = addDaysISO(todayISO(), 20);
    await loadBootstrap();
    switchAirlineTab('tabAirlineDocket');
  } catch (err) {
    showToast('Network error submitting statistics.', true);
  }
}

async function submitSmsForm(e) {
  e.preventDefault();
  const payload = {
    operator_id: state.currentUser.operator_id,
    submission_type: document.getElementById('smsType').value,
    rule_part: document.getElementById('smsRulePart').value,
    senior_person: document.getElementById('smsSeniorPerson').value,
    audit_score: document.getElementById('smsAuditScore').value,
    open_cars: document.getElementById('smsOpenCars').value,
    summary: document.getElementById('smsSummary').value,
  };

  try {
    const res = await apiFetch('/api/sms-compliance', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const body = await res.json();
    if (!res.ok) {
      showToast(body.error || 'Validation failed.', true);
      return;
    }
    showToast(`Submitted ${body.record.decl_ref} (CAR Part 100 / 119).`);
    document.getElementById('smsForm').reset();
    await loadBootstrap();
    switchAirlineTab('tabAirlineDocket');
  } catch (err) {
    showToast('Network error submitting SMS filing.', true);
  }
}

// ==========================================
// PROFILE 2: CAA NZ ANALYSIS & SURVEILLANCE
// ==========================================
function riskBadge(band, score) {
  const cls =
    band === 'Critical'
      ? 'badge-critical'
      : band === 'High'
      ? 'badge-high'
      : band === 'Medium'
      ? 'badge-medium'
      : 'badge-low';
  return `<span class="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-bold ${cls}">${escapeHtml(
    band
  )} (${score}/25)</span>`;
}

function renderCAAProfile() {
  const analytics = state.data.analytics || {};
  const kpis = analytics.kpis || {};

  document.getElementById('caaKpiTotal').textContent = kpis.total_occurrences ?? 0;
  document.getElementById('caaKpiPending').textContent = kpis.pending_triage ?? 0;
  document.getElementById('caaKpiHighRisk').textContent = kpis.high_risk_count ?? 0;
  document.getElementById('caaKpiOnTime').textContent = `${kpis.rule_12_57_on_time_pct ?? 100}%`;
  document.getElementById('caaKpiRate').textContent = Number(kpis.occurrence_rate_per_10k_hrs ?? 0).toFixed(2);
  document.getElementById('caaKpiHours').textContent = `${Number(kpis.total_hours_flown ?? 0).toLocaleString()} hrs tracked`;
  document.getElementById('caaKpiFindings').textContent = kpis.active_findings ?? 0;

  renderScorecardTable();
  renderCAATriageTable();
  renderCAAStatsAndSmsTables();
  renderRulesAndAuditLog();
  renderCharts();
}

function renderCharts() {
  const analytics = state.data && state.data.analytics;
  if (!analytics) return;

  Object.keys(state.charts).forEach((k) => {
    if (state.charts[k]) {
      state.charts[k].destroy();
      state.charts[k] = null;
    }
  });

  const catCtx = document.getElementById('chartCategory');
  if (catCtx) {
    const catEntries = Object.entries(analytics.by_category || {});
    state.charts.category = new Chart(catCtx, {
      type: 'bar',
      data: {
        labels: catEntries.map((e) => e[0]),
        datasets: [
          {
            label: 'Occurrences',
            data: catEntries.map((e) => e[1]),
            backgroundColor: '#234388',
            borderRadius: 6,
          },
        ],
      },
      options: {
        indexAxis: 'y',
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: { x: { beginAtZero: true, ticks: { stepSize: 1 } } },
      },
    });
  }

  const riskCtx = document.getElementById('chartRiskBand');
  if (riskCtx) {
    const rb = analytics.by_risk_band || {};
    state.charts.riskBand = new Chart(riskCtx, {
      type: 'doughnut',
      data: {
        labels: ['Critical (16-25)', 'High (10-15)', 'Medium (5-9)', 'Low (1-4)'],
        datasets: [
          {
            data: [rb.Critical || 0, rb.High || 0, rb.Medium || 0, rb.Low || 0],
            backgroundColor: ['#DC2626', '#EA580C', '#CA8A04', '#059669'],
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: 'right' } },
      },
    });
  }

  const opCtx = document.getElementById('chartOperatorRate');
  if (opCtx) {
    const sc = analytics.operator_scorecards || [];
    state.charts.operatorRate = new Chart(opCtx, {
      type: 'bar',
      data: {
        labels: sc.map((s) => s.operator_name.replace(' Ltd', '').replace(' Pty (NZ Domestic Ops)', '')),
        datasets: [
          {
            label: 'Occurrences / 10k Flight Hrs',
            data: sc.map((s) => s.rate_per_10k_hrs),
            backgroundColor: '#336699',
            borderRadius: 6,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: true } },
        scales: { y: { beginAtZero: true } },
      },
    });
  }

  const rpCtx = document.getElementById('chartRulePart');
  if (rpCtx) {
    const rpEntries = Object.entries(analytics.by_rule_part || {});
    state.charts.rulePart = new Chart(rpCtx, {
      type: 'bar',
      data: {
        labels: rpEntries.map((e) => e[0]),
        datasets: [
          {
            label: 'Filings by NZCAR Part',
            data: rpEntries.map((e) => e[1]),
            backgroundColor: '#0F766E',
            borderRadius: 6,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: { y: { beginAtZero: true, ticks: { stepSize: 1 } } },
      },
    });
  }
}

function renderScorecardTable() {
  const sc = (state.data.analytics && state.data.analytics.operator_scorecards) || [];
  const tbody = document.getElementById('caaScorecardBody');
  tbody.innerHTML = sc
    .map((s) => {
      const postureCls =
        s.surveillance_posture === 'Routine Surveillance'
          ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
          : s.surveillance_posture === 'Enhanced Surveillance'
          ? 'bg-rose-50 text-rose-800 border-rose-200'
          : 'bg-amber-50 text-amber-800 border-amber-200';
      return `
        <tr class="hover:bg-slate-50">
          <td class="py-2.5 px-3">
            <div class="font-bold text-[#142B54]">${escapeHtml(s.operator_name)}</div>
            <div class="text-[11px] text-slate-500">${escapeHtml(s.aoc_number)} • ${escapeHtml(s.cert_parts)}</div>
          </td>
          <td class="py-2.5 px-3 font-bold">${s.total_occurrences}</td>
          <td class="py-2.5 px-3">${Number(s.hours_flown).toLocaleString()} hrs</td>
          <td class="py-2.5 px-3 font-mono font-bold text-[#234388]">${s.rate_per_10k_hrs}</td>
          <td class="py-2.5 px-3 font-semibold ${s.on_time_12_57_pct < 90 ? 'text-rose-700' : 'text-emerald-700'}">${s.on_time_12_57_pct}%</td>
          <td class="py-2.5 px-3 font-semibold">${s.sms_audit_score}%</td>
          <td class="py-2.5 px-3 font-bold ${s.open_findings > 0 ? 'text-rose-700' : 'text-slate-600'}">${s.open_findings}</td>
          <td class="py-2.5 px-3 font-extrabold text-[#142B54]">${s.compliance_index}/100</td>
          <td class="py-2.5 px-3"><span class="px-2 py-0.5 rounded border text-[11px] font-bold ${postureCls}">${escapeHtml(s.surveillance_posture)}</span></td>
        </tr>
      `;
    })
    .join('');
}

function renderCAATriageTable() {
  const opFilter = document.getElementById('triageFilterOperator').value;
  const riskFilter = document.getElementById('triageFilterRisk').value;
  const statusFilter = document.getElementById('triageFilterStatus').value;

  const occs = (state.data.occurrences || []).filter((o) => {
    if (opFilter !== 'ALL' && o.operator_id !== opFilter) return false;
    if (riskFilter !== 'ALL' && o.risk_band !== riskFilter) return false;
    if (statusFilter === 'PENDING' && !o.status.includes('Pending')) return false;
    if (statusFilter === 'BREACH' && o.on_time_12_57 && (!o.compliance_flags || o.compliance_flags.length === 0))
      return false;
    return true;
  });

  const tbody = document.getElementById('caaTriageBody');
  if (occs.length === 0) {
    tbody.innerHTML = '<tr><td colspan="7" class="py-5 text-center text-slate-400">No filings match the selected filters.</td></tr>';
    return;
  }

  tbody.innerHTML = occs
    .map((o) => {
      const flagsHtml = (o.compliance_flags || [])
        .map((f) => `<div class="text-[11px] text-rose-700 font-semibold">⚠️ ${escapeHtml(f)}</div>`)
        .join('');
      return `
        <tr class="hover:bg-slate-50">
          <td class="py-2.5 px-3">
            <div class="font-bold text-[#142B54]">${escapeHtml(o.caa_ref)}</div>
            <span class="text-[11px] font-semibold px-1.5 py-0.5 rounded bg-blue-50 text-[#234388] border border-blue-200">${escapeHtml(o.form_type)}</span>
            <div class="text-[11px] text-slate-500 mt-0.5">${escapeHtml(o.occurrence_date)}</div>
          </td>
          <td class="py-2.5 px-3">
            <div class="font-semibold text-slate-800">${escapeHtml(o.operator_name)}</div>
            <div class="text-xs font-mono text-slate-600">${escapeHtml(o.aircraft_reg)} • ${escapeHtml(o.aircraft_type)}</div>
          </td>
          <td class="py-2.5 px-3 max-w-xs">
            <div class="font-semibold text-slate-800">${escapeHtml(o.title)}</div>
            <div class="text-[11px] text-slate-500">${escapeHtml(o.aerodrome)} • ${escapeHtml(o.category)} • ${escapeHtml(o.rule_part)}</div>
          </td>
          <td class="py-2.5 px-3 text-xs">
            <div>${
              o.on_time_12_57
                ? `<span class="text-emerald-700 font-semibold">✅ 12.57 OK (${o.days_to_submit}d)</span>`
                : `<span class="text-rose-700 font-bold">❌ 12.57 Late (${o.days_to_submit}d)</span>`
            }</div>
            <div class="text-[11px] text-slate-500">12.59 Due: ${escapeHtml(o.rule_12_59_due)}</div>
            ${flagsHtml}
          </td>
          <td class="py-2.5 px-3">${riskBadge(o.risk_band, o.risk_score)}</td>
          <td class="py-2.5 px-3 text-xs">
            <div class="font-semibold text-[#142B54]">${escapeHtml(o.status)}</div>
            ${o.finding_issued ? '<div class="text-[11px] text-rose-700 font-bold">CAR Finding Active</div>' : ''}
            ${o.inspector_name ? `<div class="text-[11px] text-slate-500">${escapeHtml(o.inspector_name)}</div>` : ''}
          </td>
          <td class="py-2.5 px-3">
            <button onclick="openInspectorModal(${o.id})" class="caa-primary-btn px-3 py-1.5 rounded-lg text-xs font-semibold whitespace-nowrap">
              Inspect &amp; Assess
            </button>
          </td>
        </tr>
      `;
    })
    .join('');
}

function openInspectorModal(occId) {
  const o = (state.data.occurrences || []).find((x) => x.id === occId);
  if (!o) return;

  document.getElementById('modalOccId').value = o.id;
  document.getElementById('modalOccTitle').textContent = `${o.caa_ref} (${o.form_type}) — ${o.operator_name}`;
  document.getElementById('modalOccDetails').innerHTML = `
    <div><strong>Title:</strong> ${escapeHtml(o.title)}</div>
    <div><strong>Aircraft / Aerodrome:</strong> ${escapeHtml(o.aircraft_reg)} (${escapeHtml(o.aircraft_type)}) at ${escapeHtml(o.aerodrome)} • ${escapeHtml(o.phase_of_flight)}</div>
    <div><strong>Rule Part / Severity:</strong> ${escapeHtml(o.rule_part)} • ${escapeHtml(o.severity)} • ATA: ${escapeHtml(o.ata_chapter || 'N/A')}</div>
    <div><strong>Narrative:</strong> ${escapeHtml(o.description)}</div>
    <div><strong>Operator Containment:</strong> ${escapeHtml(o.immediate_action || 'None noted')}</div>
    <div><strong>Part 12 Checklist:</strong> Submitted in ${o.days_to_submit}d (Rule 12.57 due ${escapeHtml(o.rule_12_57_due)}) • 14-day Component Retention: ${o.component_retained_14d ? 'Confirmed' : 'N/A'} • Rule 12.101 Wreckage Preserved: ${o.wreckage_preserved ? 'Confirmed' : 'N/A'}</div>
  `;

  document.getElementById('modalLikelihood').value = o.likelihood || 2;
  document.getElementById('modalSeverityScore').value = o.severity_score || 2;
  document.getElementById('modalStatus').value = o.status;
  document.getElementById('modalCarDue').value = o.corrective_action_due || addDaysISO(todayISO(), 14);
  document.getElementById('modalFindingIssued').checked = !!o.finding_issued;
  document.getElementById('modalNotes').value = o.inspector_notes || '';

  document.getElementById('inspectorModal').classList.remove('hidden');
}

function closeInspectorModal() {
  const modal = document.getElementById('inspectorModal');
  if (modal) modal.classList.add('hidden');
}

async function submitInspectorReview(e) {
  e.preventDefault();
  const occId = document.getElementById('modalOccId').value;
  const payload = {
    likelihood: parseInt(document.getElementById('modalLikelihood').value, 10),
    severity_score: parseInt(document.getElementById('modalSeverityScore').value, 10),
    status: document.getElementById('modalStatus').value,
    corrective_action_due: document.getElementById('modalCarDue').value,
    finding_issued: document.getElementById('modalFindingIssued').checked,
    inspector_notes: document.getElementById('modalNotes').value,
  };

  try {
    const res = await apiFetch(`/api/occurrences/${occId}/review`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const body = await res.json();
    if (!res.ok) {
      showToast(body.error || 'Failed to save assessment.', true);
      return;
    }
    closeInspectorModal();
    showToast(`Saved CAA surveillance assessment for ${body.record.caa_ref}.`);
    await loadBootstrap();
  } catch (err) {
    showToast('Network error saving assessment.', true);
  }
}

function renderCAAStatsAndSmsTables() {
  const stats = state.data.operating_stats || [];
  document.getElementById('caaStatsVerifyBody').innerHTML = stats
    .map(
      (s) => `
    <tr class="hover:bg-slate-50">
      <td class="py-2.5 px-3">
        <div class="font-bold text-[#142B54]">${escapeHtml(s.stat_ref)}</div>
        <div class="text-xs text-slate-600">${escapeHtml(s.operator_name)}</div>
      </td>
      <td class="py-2.5 px-3 text-xs">
        <div class="font-semibold">${escapeHtml(s.reporting_period)}</div>
        <div class="text-slate-500">${escapeHtml(s.return_schedule)}</div>
      </td>
      <td class="py-2.5 px-3 font-bold">${Number(s.hours_flown).toLocaleString()} hrs</td>
      <td class="py-2.5 px-3 text-xs">${Number(s.flights_a_to_b).toLocaleString()} A→B / ${Number(s.flights_same_aerodrome).toLocaleString()} Same AD</td>
      <td class="py-2.5 px-3 text-xs">${Number(s.passengers_carried).toLocaleString()} pax / ${Number(s.freight_tonnes).toLocaleString()} t</td>
      <td class="py-2.5 px-3 text-xs">${s.on_time ? '<span class="text-emerald-700 font-semibold">✅ On Time</span>' : '<span class="text-rose-700 font-bold">⚠️ Late</span>'}</td>
      <td class="py-2.5 px-3 text-xs">
        <div class="font-semibold mb-1">${escapeHtml(s.status)}</div>
        ${
          s.status.includes('Pending')
            ? `<button onclick="verifyStatReturn(${s.id})" class="caa-primary-btn px-2.5 py-1 rounded text-[11px] font-semibold">Verify Return</button>`
            : `<span class="text-[11px] text-slate-500">By ${escapeHtml(s.verified_by || 'CAA')}</span>`
        }
      </td>
    </tr>
  `
    )
    .join('');

  const sms = state.data.sms_declarations || [];
  document.getElementById('caaSmsVerifyBody').innerHTML = sms
    .map(
      (d) => `
    <tr class="hover:bg-slate-50">
      <td class="py-2.5 px-3">
        <div class="font-bold text-[#142B54]">${escapeHtml(d.decl_ref)}</div>
        <div class="text-xs text-slate-600">${escapeHtml(d.operator_name)}</div>
      </td>
      <td class="py-2.5 px-3 text-xs">
        <div class="font-semibold">${escapeHtml(d.submission_type)}</div>
        <div class="text-slate-500">${escapeHtml(d.rule_part)}</div>
      </td>
      <td class="py-2.5 px-3 text-xs">${escapeHtml(d.senior_person)}</td>
      <td class="py-2.5 px-3 text-xs font-bold">${d.audit_score}% <span class="text-slate-500 font-normal">(${d.open_cars} CARs)</span></td>
      <td class="py-2.5 px-3 text-xs max-w-xs text-slate-600">${escapeHtml(d.summary)}</td>
      <td class="py-2.5 px-3 text-xs space-y-1">
        <div class="font-semibold">${escapeHtml(d.status)}</div>
        ${
          d.status.includes('Assessment')
            ? `<div class="flex gap-1">
                <button onclick="assessSms(${d.id}, 'Accepted — Compliant')" class="bg-emerald-700 hover:bg-emerald-800 text-white px-2 py-1 rounded text-[11px] font-semibold">Accept</button>
                <button onclick="assessSms(${d.id}, 'RFI / Exposition Revision Required')" class="bg-amber-600 hover:bg-amber-700 text-white px-2 py-1 rounded text-[11px] font-semibold">Request Revision</button>
               </div>`
            : `<span class="text-[11px] text-slate-500">Assessed by ${escapeHtml(d.inspector_name || 'CAA')}</span>`
        }
      </td>
    </tr>
  `
    )
    .join('');
}

async function verifyStatReturn(statId) {
  try {
    const res = await apiFetch(`/api/operating-stats/${statId}/verify`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        status: 'Verified by CAA',
        inspector_notes: 'Reconciled against NZ airspace movement logs.',
      }),
    });
    if (!res.ok) throw new Error();
    showToast('Rule 12.151 statistical return verified.');
    await loadBootstrap();
  } catch {
    showToast('Failed to verify return.', true);
  }
}

async function assessSms(declId, newStatus) {
  try {
    const res = await apiFetch(`/api/sms-compliance/${declId}/review`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        status: newStatus,
        inspector_notes: `Assessed under CAR Part 100/119: ${newStatus}`,
      }),
    });
    if (!res.ok) throw new Error();
    showToast(`Updated SMS/Exposition filing to '${newStatus}'.`);
    await loadBootstrap();
  } catch {
    showToast('Failed to update SMS filing.', true);
  }
}

function renderRulesAndAuditLog() {
  const rules = state.data.rules_reference || [];
  document.getElementById('rulesReferenceGrid').innerHTML = rules
    .map(
      (r) => `
    <div class="bg-slate-50 border border-slate-200 rounded-xl p-4 space-y-2">
      <div class="flex items-center justify-between gap-2">
        <span class="px-2 py-0.5 rounded bg-[#142B54] text-white text-xs font-bold">${escapeHtml(r.code)}</span>
        <span class="text-[11px] font-semibold text-[#336699]">${escapeHtml(r.category)}</span>
      </div>
      <h5 class="text-sm font-bold text-[#142B54]">${escapeHtml(r.title)}</h5>
      <p class="text-xs text-slate-600 leading-relaxed">${escapeHtml(r.summary)}</p>
      <ul class="list-disc list-inside text-xs text-slate-700 space-y-1">
        ${(r.key_obligations || []).map((ob) => `<li>${escapeHtml(ob)}</li>`).join('')}
      </ul>
      <div class="pt-1">
        <a href="${escapeHtml(r.reference_url)}" target="_blank" rel="noopener noreferrer" class="text-xs font-semibold text-[#336699] hover:underline">
          View Official aviation.govt.nz Rule Page ↗
        </a>
      </div>
    </div>
  `
    )
    .join('');

  const logs = state.data.audit_log || [];
  document.getElementById('auditLogBody').innerHTML = logs
    .map(
      (l) => `
    <tr class="hover:bg-slate-50">
      <td class="py-2 px-3 font-mono text-[11px] text-slate-500 whitespace-nowrap">${escapeHtml(l.timestamp)}</td>
      <td class="py-2 px-3">
        <span class="px-1.5 py-0.5 rounded text-[10px] font-bold ${
          l.actor_profile === 'CAA_ANALYST' ? 'bg-amber-100 text-amber-900' : 'bg-sky-100 text-sky-900'
        }">${escapeHtml(l.actor_profile)}</span>
        <span class="ml-1 font-medium">${escapeHtml(l.actor_name)}</span>
      </td>
      <td class="py-2 px-3 font-mono font-semibold text-[#142B54]">${escapeHtml(l.action)}</td>
      <td class="py-2 px-3 font-bold">${escapeHtml(l.target_ref)}</td>
      <td class="py-2 px-3 text-slate-600">${escapeHtml(l.details)}</td>
    </tr>
  `
    )
    .join('');
}

window.addEventListener('DOMContentLoaded', () => {
  initApp();
});
