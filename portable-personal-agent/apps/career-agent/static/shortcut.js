'use strict';

const shortcutButton = document.getElementById('keyboard-shortcut-toggle');
const agentToken = document.querySelector('meta[name="agent-token"]')?.content || '';
let shortcutState = null;

async function fetchShortcut(method = 'GET', enabled) {
  const headers = { 'X-Agent-Token': agentToken };
  const options = { method, headers };
  if (method === 'POST') {
    headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify({ enabled });
  }
  const response = await fetch('/api/assistant/shortcut', options);
  const body = await response.json();
  if (!response.ok) throw Error(body.error || 'Shortcut settings are unavailable');
  return body;
}

function renderShortcut() {
  if (!shortcutButton || !shortcutState) return;
  shortcutButton.disabled = !shortcutState.supported;
  shortcutButton.setAttribute('aria-pressed', String(shortcutState.enabled));
  shortcutButton.textContent = !shortcutState.supported
    ? '999 shortcut · Windows only'
    : `999 shortcut · ${shortcutState.enabled ? (shortcutState.active ? 'ready' : 'starting') : 'off'}`;
  shortcutButton.title = shortcutState.message;
}

async function refreshShortcut() {
  try {
    shortcutState = await fetchShortcut();
    renderShortcut();
  } catch {
    if (shortcutButton) shortcutButton.textContent = '999 shortcut · unavailable';
  }
}

shortcutButton?.addEventListener('click', async () => {
  if (!shortcutState?.supported) return;
  shortcutButton.disabled = true;
  try {
    shortcutState = await fetchShortcut('POST', !shortcutState.enabled);
    renderShortcut();
  } catch (error) {
    shortcutButton.textContent = error.message;
  } finally {
    shortcutButton.disabled = false;
  }
});

refreshShortcut();
window.setInterval(refreshShortcut, 15000);
