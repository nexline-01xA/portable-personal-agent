'use strict';

let deviceToken = localStorage.getItem('waypoint-device') || sessionStorage.getItem('waypoint-device') || '';
let session = null;
let result = null;
let pendingId = null;
let installPrompt = null;
let phoneBusy = false;
let nineKeys = [];
if (deviceToken) localStorage.setItem('waypoint-device', deviceToken);

const $ = selector => document.querySelector(selector);
const esc = value => String(value ?? '').replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);

function toast(message) {
  const element = $('#toast');
  element.textContent = message;
  element.style.display = 'block';
  setTimeout(() => { element.style.display = 'none'; }, 8000);
}

async function request(path, body = {}) {
  const response = await fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Device-Token': deviceToken },
    body: JSON.stringify(body)
  });
  const data = await response.json();
  if (!response.ok) {
    if (response.status === 401) {
      session = null;
      deviceToken = '';
      localStorage.removeItem('waypoint-device');
      sessionStorage.removeItem('waypoint-device');
      render();
    }
    throw Error(data.error || 'Phone request failed');
  }
  return data;
}

function installCard() {
  return `<section class="card install-card"><h2>Put Waypoint on this phone</h2>
    <p class="muted">Install this secure companion on Android or iPhone for a home-screen icon and quick launch.</p>
    <div class="actions"><button class="secondary" type="button" id="install-app">${installPrompt ? 'Install Waypoint' : 'Install / show instructions'}</button></div>
    <details><summary>Install steps</summary>
      <p><strong>Android:</strong> open this page in Chrome, then choose <em>Install app</em> from the menu.</p>
      <p><strong>iPhone:</strong> open this page in Safari, tap <em>Share</em>, then <em>Add to Home Screen</em>.</p>
      <p class="footnote">The computer and phone link must stay available. A temporary phone link can change after Waypoint restarts; start phone access again and use its new link if the icon stops connecting. A physical keyboard can use 999 while this phone app is open.</p>
    </details></section>`;
}

function updateInstallButton() {
  const button = $('#install-app');
  if (button) button.textContent = installPrompt ? 'Install Waypoint' : 'Install / show instructions';
}

function renderResult(response) {
  if (!response) return '<div class="note">Try “Computer status” first. Writes, launches, and file previews wait for review. Trusted phones can approve their own requests.</div>';
  if (!response.result) {
    const approval = response.status === 'pending' ? `<pre class="file-preview">${esc(JSON.stringify(response.action.params, null, 2))}</pre>${session?.trusted ? '<div class="actions"><button class="primary" id="approve-remote">Approve this action</button><button class="secondary" id="reject-remote">Reject</button></div>' : ''}` : '';
    const message = response.status === 'pending' && session?.trusted ? 'Review the exact action below, then approve it on this phone.' : response.message || response.status;
    return `<div class="note">${esc(message)}</div>${approval}`;
  }
  const value = response.result;
  if (value.files) {
    return `<h3>${value.files.length} files${value.limited ? ' · partial results' : ''}</h3>${value.files.map(file => `<div class="file-item"><h3>${esc(file.name)}</h3><p class="path-label">${esc(file.path)}</p>${file.can_preview ? `<button class="secondary" data-preview="${esc(file.path)}">Request preview</button>` : ''}</div>`).join('')}<p class="footnote">${esc(value.message)}</p>`;
  }
  return `<pre class="file-preview">${esc(value.text ?? value.message ?? JSON.stringify(value, null, 2))}${value.path ? '\n' + esc(value.path) : ''}</pre>`;
}

function render() {
  const connected = Boolean(session);
  $('#phone-view').innerHTML = `<div class="eyebrow">WAYPOINT / PHONE COMPANION</div>
    <h1>${connected ? 'Your computer. In reach.' : 'Connect to your assistant.'}</h1>
    ${connected ? `<p class="muted">${esc(session.computer)} · ${esc(session.name)}</p>` : ''}
    ${installCard()}
    ${connected ? `<section class="card"><form id="command-form"><label for="command">What do you want to do?</label>
      <textarea id="command" placeholder="Call a WhatsApp contact, share a file, or play a song" required maxlength="4000"></textarea>
      <div class="actions"><button class="primary">Send to computer</button><button type="button" id="dictate" class="secondary">Microphone</button></div>
      <p class="footnote">Phone commands control the paired PC. Calls, messages, and file sharing require exact review before they run. Audio passes through the HTTPS relay to your own PC for transcription.</p>
    </form><div class="chips"><button class="secondary" data-command="Computer status">Computer status</button><button class="secondary" data-command="Recent files">Recent files</button></div>
    <div id="result">${renderResult(result)}</div>${pendingId ? '<button class="secondary" id="refresh-result">Check approval</button>' : ''}</section>
    <button id="disconnect" class="subtle">Forget this browser session</button>` : `<section class="card"><h2>Pair this browser</h2><p class="muted">On your computer, open Phone access and generate a five-minute code.</p>
      <form id="pair-form"><label for="device-name">Device name</label><input id="device-name" placeholder="My iPhone or Android" maxlength="80" required>
      <label for="code">Pairing code</label><input id="code" autocomplete="off" autocapitalize="characters" spellcheck="false" maxlength="12" required><button class="primary">Pair this browser</button></form>
      <div class="note">Pairing grants computer status and filenames in enabled folders. File contents, writes, and launches require approval on this computer. Trusted pairing lets you approve your own requests here. Access expires after 24 hours or server restart.</div></section>`}
    <p class="footnote">Keep the computer and phone link running. This companion cannot control other phone apps or listen in the background.</p>`;
  updateInstallButton();
}

async function sendCommand(body) {
  result = await request('/command', body);
  pendingId = result.status === 'pending' ? result.action.id : null;
  render();
}

async function installWaypoint() {
  if (!installPrompt) {
    toast(/iPhone|iPad|iPod/i.test(navigator.userAgent)
      ? 'In Safari, tap Share, then Add to Home Screen.'
      : 'In your browser menu, choose Install app or Add to Home screen.');
    return;
  }
  await installPrompt.prompt();
  const choice = await installPrompt.userChoice;
  installPrompt = null;
  updateInstallButton();
  if (choice?.outcome === 'accepted') toast('Waypoint was added to your home screen.');
}

document.addEventListener('submit', async event => {
  event.preventDefault();
  if (phoneBusy) return;
  const form = event.target;
  const button = form.querySelector('button');
  phoneBusy = true;
  if (button) button.disabled = true;
  try {
    if (form.id === 'pair-form') {
      const data = await request('/pair', { name: $('#device-name').value, code: $('#code').value });
      deviceToken = data.token;
      localStorage.setItem('waypoint-device', deviceToken);
      session = await request('/session');
      render();
      if (new URLSearchParams(location.search).get('action') === 'command') $('#command')?.focus();
    } else if (form.id === 'command-form') {
      await sendCommand({ command: $('#command').value });
    }
  } catch (error) {
    toast(error.message);
  } finally {
    phoneBusy = false;
    if (button) button.disabled = false;
  }
});

document.addEventListener('click', async event => {
  const button = event.target.closest('button');
  if (!button) return;
  try {
    if (button.id === 'install-app') await installWaypoint();
    if (button.dataset.command) await sendCommand({ command: button.dataset.command });
    if (button.dataset.preview) await sendCommand({ tool: 'read_file', params: { path: button.dataset.preview } });
    if (button.id === 'approve-remote' || button.id === 'reject-remote') {
      button.disabled = true;
      result = await request('/approve', { id: pendingId, approve: button.id === 'approve-remote' });
      pendingId = null;
      render();
    }
    if (button.id === 'refresh-result') {
      result = await request('/result', { id: pendingId });
      if (result.status !== 'pending') pendingId = null;
      render();
    }
    if (button.id === 'disconnect') {
      deviceToken = '';
      session = null;
      result = null;
      pendingId = null;
      localStorage.removeItem('waypoint-device');
      sessionStorage.removeItem('waypoint-device');
      render();
    }
    if (button.id === 'dictate') {
      await WaypointMic.toggle({ button, endpoint: '/transcribe', headers: { 'X-Device-Token': deviceToken }, onText: text => { $('#command').value = text; }, onStatus: toast });
    }
  } catch (error) {
    toast(error.message);
    button.disabled = false;
  }
});

document.addEventListener('keydown', event => {
  const editable = event.target.closest('input,textarea,select,[contenteditable="true"]');
  if (event.key !== '9' || event.ctrlKey || event.altKey || event.metaKey || editable) {
    if (!['Shift', 'Control', 'Alt', 'Meta'].includes(event.key)) nineKeys = [];
    return;
  }
  const now = performance.now();
  nineKeys = nineKeys.filter(time => now - time < 1500);
  nineKeys.push(now);
  if (nineKeys.length >= 3) {
    nineKeys = [];
    if (session) $('#command')?.focus();
  }
});

window.addEventListener('beforeinstallprompt', event => {
  event.preventDefault();
  installPrompt = event;
  updateInstallButton();
});
window.addEventListener('appinstalled', () => {
  installPrompt = null;
  updateInstallButton();
  toast('Waypoint was added to your home screen.');
});

if ('serviceWorker' in navigator) navigator.serviceWorker.register('/service-worker.js').catch(() => {});
if (deviceToken) {
  request('/session').then(data => {
    session = data;
    render();
    if (new URLSearchParams(location.search).get('action') === 'command') $('#command')?.focus();
  }).catch(error => { toast(error.message); render(); });
} else {
  render();
}
