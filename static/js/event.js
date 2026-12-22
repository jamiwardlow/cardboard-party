const EVENT_ID = JSON.parse(document.getElementById('event-data').textContent);
// Moxfield blocks automated API access from our servers, so the import UI is
// Moxfield API access granted (MoxKey User-Agent in Secret Manager), so the
// import box is enabled. Manual paste still works too.
const MOXFIELD_IMPORT = true;
let state        = null;
let me           = null;
let myPlayer     = null;
let decklistOrgPlayerId = null;  // non-null when organiser is editing a player's decklist
let editingRound = null;
let pendingResult = null;
let roundCollapsed = {};   // round index -> explicit collapsed state (user override)
let guestToken   = null;   // self-report token for a non-Google (guest) player
let guestPlayerId = null;  // which player that token maps to in this event
let lastCelebratedRound = 0;  // round count already shown a confetti burst for
let champCelebrated = false;  // whether the champion banner already got its burst

const GUEST_KEY = `cbp_guest_${EVENT_ID}`;

async function init() {
  const [eRes, mRes] = await Promise.all([
    fetch(`/api/events/${EVENT_ID}`),
    fetch('/auth/me'),
  ]);
  state = await eRes.json();
  me    = await mRes.json();
  if (!me.signed_in) await resolveGuest();
  myPlayer = me.signed_in
    ? (state.players.find(p => p.google_id === me.user.id) || null)
    : (guestPlayerId ? (state.players.find(p => p.id === guestPlayerId) || null) : null);
  lastCelebratedRound = state.rounds.length;  // don't celebrate rounds already posted before this visit
  {
    const lastRound = state.rounds[state.rounds.length - 1];
    champCelebrated = !!(isBracketRound(lastRound) && lastRound.length === 1 && lastRound[0].winner_id);
  }
  applyStageCollapse();   // completed events open collapsed except Standings
  render();
  _maybeAutoRegister();
}

function _maybeAutoRegister() {
  if (new URLSearchParams(window.location.search).get('register') !== '1') return;
  history.replaceState(null, '', window.location.pathname);  // clean URL to prevent re-trigger
  if (!me.signed_in) return;
  if (myPlayer && !myPlayer.dropped) return;
  if (selfRegBlockedReason()) return;
  if (state.is_full) { joinWaitlist(); return; }
  if (state.entry_code_required || !me.has_discord) { showRegisterForm(); return; }
  submitRegister();
}

// On a completed event, collapse the other collapsible sections on load so
// Standings is what's front-and-centre. Runs once (the user can re-expand).
function applyStageCollapse() {
  if (eventStage() !== 'completed') return;
  ['players', 'waitlist-section'].forEach(id => document.getElementById(id)?.removeAttribute('open'));
  const t = document.getElementById('activity-toggle');
  const b = document.getElementById('activity-body');
  if (!t || !b) return;
  t.classList.add('collapsed');
  b.classList.add('collapsed');
  t.setAttribute('aria-expanded', 'false');
}

async function deleteEvent() {
  if (!await confirmDialog(`Permanently delete "${state.name}"? This cannot be undone.`,
                           { okLabel: 'Delete event', danger: true })) return;
  const res = await fetch(`/api/events/${EVENT_ID}`, { method: 'DELETE' });
  if (res.ok) { window.location.href = '/'; }
  else { const e = await res.json().catch(() => ({})); alertDialog(e.error || 'Failed to delete event.'); }
}

// Open the create form pre-filled with this event's settings (the home page
// reads ?duplicate and populates the modal); the user reviews, then creates.
function duplicateEvent() {
  window.location.href = '/events/new?duplicate=' + encodeURIComponent(EVENT_ID);
}

// Identify a returning guest from a magic-link token (?t=) or one saved in this
// browser, and resolve it to their player in this event.
async function resolveGuest() {
  guestToken = null; guestPlayerId = null;
  const url = new URL(window.location.href);
  // Read from hash fragment (#t=) so the token is never sent to the server in
  // HTTP requests or referrer headers. Fall back to localStorage for repeat visits.
  let token = url.hash.startsWith('#t=') ? decodeURIComponent(url.hash.slice(3)) : null;
  if (token) {
    localStorage.setItem(GUEST_KEY, token);
    history.replaceState({}, '', url.pathname + url.search);   // keep the URL clean
  } else {
    token = localStorage.getItem(GUEST_KEY);
  }
  if (!token) return;
  const r = await fetch(`/api/events/${EVENT_ID}/guest?token=${encodeURIComponent(token)}`);
  if (r.ok) { const g = await r.json(); guestToken = token; guestPlayerId = g.player_id; }
  else { localStorage.removeItem(GUEST_KEY); }           // stale/invalid token
}

function canManage() {
  // Mirrors backend _can_manage: the event owner OR any global admin.
  return !!(state && state.can_manage);
}

function isDraftPreRound1() {
  return (state.format || '').toLowerCase() === 'draft' && !state.rounds.length;
}

// Share the event: native share sheet where available (mobile), otherwise
// copy the link to the clipboard with brief on-button feedback.
async function shareEvent(btn) {
  const url = window.location.href;
  if (navigator.share) {
    try { await navigator.share({ title: document.title, url }); return; }
    catch (err) { if (err.name === 'AbortError') return; }  // user dismissed
  }
  try {
    await navigator.clipboard.writeText(url);
    const orig = btn.textContent;
    btn.textContent = 'Link copied!';
    btn.disabled = true;
    setTimeout(() => { btn.textContent = orig; btn.disabled = false; }, 1500);
  } catch (err) {
    await promptDialog('Copy this link:', url, { okLabel: 'Done' });
  }
}

// ── Add to calendar ──────────────────────────────────────────────────────────
// We store a date and an optional start time but no timezone or end time, so the
// time is treated as floating local (as it's displayed) with a 3-hour default
// block; events with no start time become all-day.
const CAL_DEFAULT_HOURS = 3;

function _calRange() {
  const [y, mo, d] = (state.date || '').split('-').map(Number);
  if (!y) return null;
  if (state.start_time) {
    const [h, mi] = state.start_time.split(':').map(Number);
    const start = new Date(y, mo - 1, d, h || 0, mi || 0);
    return { start, end: new Date(start.getTime() + CAL_DEFAULT_HOURS * 3600000), allDay: false };
  }
  const start = new Date(y, mo - 1, d);
  return { start, end: new Date(start.getTime() + 86400000), allDay: true };
}
function _pad(n) { return String(n).padStart(2, '0'); }
function _calDate(dt) { return `${dt.getFullYear()}${_pad(dt.getMonth() + 1)}${_pad(dt.getDate())}`; }
function _calLocal(dt) { return `${_calDate(dt)}T${_pad(dt.getHours())}${_pad(dt.getMinutes())}00`; }
function _calDetails() {
  const bits = [];
  const meta = [state.format, state.game].filter(Boolean).join(' · ');
  if (meta) bits.push(meta);
  if (state.entry_cost) bits.push('Entry: ' + state.entry_cost);
  if (state.description) bits.push(state.description);
  bits.push(window.location.origin + '/events/' + EVENT_ID);
  return bits.join('\n\n');
}
function _closeCalMenu() { document.querySelector('.cal-menu')?.removeAttribute('open'); }

function addToGoogleCal() {
  _closeCalMenu();
  const r = _calRange();
  if (!r) return;
  const dates = r.allDay ? `${_calDate(r.start)}/${_calDate(r.end)}`
                         : `${_calLocal(r.start)}/${_calLocal(r.end)}`;
  const p = new URLSearchParams({ action: 'TEMPLATE', text: state.name || 'Event',
                                  dates, details: _calDetails() });
  window.open('https://calendar.google.com/calendar/render?' + p.toString(), '_blank', 'noopener');
}

function downloadIcs() {
  _closeCalMenu();
  const r = _calRange();
  if (!r) return;
  const esc = s => String(s).replace(/\\/g, '\\\\').replace(/;/g, '\\;')
                            .replace(/,/g, '\\,').replace(/\n/g, '\\n');
  const when = r.allDay
    ? `DTSTART;VALUE=DATE:${_calDate(r.start)}\r\nDTEND;VALUE=DATE:${_calDate(r.end)}`
    : `DTSTART:${_calLocal(r.start)}\r\nDTEND:${_calLocal(r.end)}`;
  const stamp = new Date().toISOString().replace(/[-:]/g, '').replace(/\.\d+/, '');
  const ics = [
    'BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Cardboard Party//EN', 'CALSCALE:GREGORIAN',
    'BEGIN:VEVENT', `UID:${EVENT_ID}@cardboardparty.gg`, `DTSTAMP:${stamp}`, when,
    `SUMMARY:${esc(state.name || 'Event')}`, `DESCRIPTION:${esc(_calDetails())}`,
    `URL:${window.location.origin}/events/${EVENT_ID}`, 'END:VEVENT', 'END:VCALENDAR',
  ].join('\r\n');
  const blob = new Blob([ics], { type: 'text/calendar;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = (state.name || 'event').replace(/[^\w]+/g, '_') + '.ics';
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function render() {
  // Run each section independently so one failing section can't blank the rest
  // of the page (e.g. registration/decklist controls staying hidden).
  for (const fn of [renderStatus, renderOrganizer, renderOwnerActions, renderBanners,
                    renderIdBanner, renderSeatConflicts, renderRounds, renderRoundTimer,
                    renderYourMatch, renderMastCount, renderRail, renderBoard,
                    renderPlayers, renderWaitlist, renderStandings, renderStage]) {
    try { fn(); } catch (err) { console.error(`render: ${fn.name} failed`, err); }
  }
}

// ── Page stage ─────────────────────────────────────────────────────────────────
// #event-flow is one column; CSS reorders its sections by data-stage
// (not started → players first; completed → standings first).
function renderStage() {
  const flow = document.getElementById('event-flow');
  if (flow) flow.dataset.stage = eventStage();
}

// The current player's final placing as an ordinal ('1st', '2nd', …), from their
// rank in the standings, or null if they're not ranked / standings aren't out.
function eventPlacement() {
  if (!myPlayer) return null;
  const idx = (state.standings || []).findIndex(s => s.id === myPlayer.id);
  return idx >= 0 ? ordinal(idx + 1) : null;
}
function ordinal(n) {
  const s = ['th', 'st', 'nd', 'rd'], v = n % 100;
  return n + (s[(v - 20) % 10] || s[v] || s[0]);
}

function eventStage() {
  const rounds = state.rounds || [];
  if (!rounds.length) return 'notstarted';
  const last = rounds[rounds.length - 1];
  if (state.status === 'finished') return 'completed';
  if (isBracketRound(last)) return (last.length === 1 && last[0].winner_id) ? 'completed' : 'inprogress';
  if (swissComplete()) return 'completed';
  return 'inprogress';
}

// Show who's running the event so players know who to contact for help. Only
// shown to non-staff of this event — the owner/co-organizers already know who
// they are. A global admin who isn't this event's owner/co-organizer still
// sees it, same as any other viewer.
function renderOrganizer() {
  const el = document.getElementById('organizer-info');
  if (!el) return;
  if (state.is_event_staff) { el.style.display = 'none'; el.innerHTML = ''; return; }
  el.style.display = '';
  const staffLine = (label, name, discord) =>
    `<span>${label}: <strong>${escapeHtml(name)}</strong>`
    + (discord ? ` · <strong>${escapeHtml(discord)}</strong>` : '')
    + '</span>';
  const lines = [staffLine('Organizer', state.owner_name || 'Unknown', state.owner_discord)];
  for (const c of (state.co_organizers || []).filter(c => !c.pending))
    lines.push(staffLine('Co-organizer', c.name, c.discord));
  el.innerHTML = lines.join('<br>');
}

let coOrgPickedId = null, coOrgSearchTimer = null;

function openCoOrgModal() {
  coOrgPickedId = null;
  document.getElementById('co-org-input').value = '';
  document.getElementById('co-org-msg').textContent = '';
  renderCoOrgList();
  document.getElementById('co-org-modal').classList.remove('hidden');
  document.getElementById('co-org-input').focus();
}
function closeCoOrgModal() {
  document.getElementById('co-org-modal').classList.add('hidden');
  hideCoOrgSuggestions();
}
function renderCoOrgList() {
  const el = document.getElementById('co-org-list');
  const list = state.co_organizers || [];
  if (!list.length) {
    el.innerHTML = '<p style="color:var(--muted);font-size:0.85rem;margin:0 0 0.5rem">No co-organizers yet.</p>';
    return;
  }
  el.innerHTML = '<ul style="list-style:none;padding:0;margin:0 0 0.5rem;display:flex;flex-direction:column;gap:0.4rem">'
    + list.map(c =>
        `<li style="display:flex;align-items:center;justify-content:space-between;gap:0.5rem">
          <span>${escapeHtml(c.name)}${c.pending ? ' <span style="color:var(--muted);font-size:0.8rem">(pending sign-in)</span>' : ''}</span>
          <button class="btn btn-sm btn-danger" data-coid="${escapeHtml(c.id)}" onclick="removeCoOrganizer(this.dataset.coid)">Remove</button>
        </li>`).join('')
    + '</ul>';
}
function onCoOrgInput() {
  coOrgPickedId = null;
  const q = document.getElementById('co-org-input').value.trim();
  clearTimeout(coOrgSearchTimer);
  if (q.length < 2) { hideCoOrgSuggestions(); return; }
  coOrgSearchTimer = setTimeout(() => searchCoOrgs(q), 200);
}
async function searchCoOrgs(q) {
  const res = await fetch(`/api/events/${EVENT_ID}/co-organizer-search?q=${encodeURIComponent(q)}`);
  if (!res.ok) { hideCoOrgSuggestions(); return; }
  const matches = await res.json();
  const ul = document.getElementById('co-org-suggestions');
  if (!matches.length) { hideCoOrgSuggestions(); return; }
  ul.innerHTML = matches.map((m, i) =>
    `<li data-i="${i}">
      <span class="ac-name">${escapeHtml(m.name)}</span>
      ${m.discord ? `<span class="ac-discord">${escapeHtml(m.discord)}</span>` : ''}
    </li>`).join('');
  ul.querySelectorAll('li').forEach((li, i) => li.addEventListener('mousedown', ev => {
    ev.preventDefault();
    const m = matches[i];
    document.getElementById('co-org-input').value = m.name;
    coOrgPickedId = m.google_id;
    hideCoOrgSuggestions();
  }));
  ul.classList.remove('hidden');
}
function hideCoOrgSuggestions() {
  document.getElementById('co-org-suggestions').classList.add('hidden');
}
async function addCoOrganizer() {
  const input = document.getElementById('co-org-input');
  const msg   = document.getElementById('co-org-msg');
  const query = input.value.trim();
  if (!query) return;
  hideCoOrgSuggestions();
  msg.style.color = 'var(--muted)'; msg.textContent = 'Adding…';
  const body = coOrgPickedId ? { google_id: coOrgPickedId } : { query };
  const res = await fetch(`/api/events/${EVENT_ID}/co-organizers`, {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(body),
  });
  const d = await res.json().catch(() => ({}));
  if (!res.ok) { msg.style.color = 'var(--danger)'; msg.textContent = d.error || 'Could not add.'; return; }
  state.co_organizers = (state.co_organizers || []).concat([d]);
  input.value = ''; coOrgPickedId = null;
  msg.style.color = 'var(--green)';
  msg.textContent = `Added ${d.name}` + (d.pending ? ' — will activate when they next sign in.' : '.');
  renderCoOrgList();
}
async function removeCoOrganizer(id) {
  const msg = document.getElementById('co-org-msg');
  msg.style.color = 'var(--muted)'; msg.textContent = 'Removing…';
  const res = await fetch(`/api/events/${EVENT_ID}/co-organizers/${encodeURIComponent(id)}`, {
    method: 'DELETE',
  });
  if (!res.ok) {
    const d = await res.json().catch(() => ({}));
    msg.style.color = 'var(--danger)'; msg.textContent = d.error || 'Could not remove.'; return;
  }
  state.co_organizers = (state.co_organizers || []).filter(c => c.id !== id);
  msg.style.color = ''; msg.textContent = '';
  renderCoOrgList();
}

// Status pill shown to everyone — mirrors the color coding on the Events page.
function renderStatus() {
  // The status pill (Registration open / Round X of Y / Completed / champion) was
  // removed from the event page — the sections themselves convey the state. The
  // celebratory champion banner still shows when a playoff final is decided.
  const el = document.getElementById('reg-status');
  if (el) { el.style.display = 'none'; el.textContent = ''; }
  const champ = document.getElementById('champion-banner');
  if (!champ) return;
  const last = state.rounds[state.rounds.length - 1] || null;
  if (isBracketRound(last) && last.length === 1 && last[0].winner_id) {
    champ.querySelector('#champion-msg').innerHTML =
      `<span class="champ-label">Champion:</span> <span class="champ-label">${escapeHtml(seededName(last[0].winner_id))}</span>`;
    champ.classList.remove('hidden');
    // Earned once — never re-celebrate a champion already decided before this visit.
    if (!champCelebrated) { champCelebrated = true; burstConfetti(champ); }
  } else {
    champ.classList.add('hidden');
  }
}

// ── Owner controls ─────────────────────────────────────────────────────────────

function renderOwnerActions() {
  // Duplicate is available to any signed-in user, not just the organiser.
  document.getElementById('btn-duplicate').classList.toggle('hidden', !me.signed_in);
  const dlBtn = document.getElementById('btn-decklists');
  if (dlBtn && canManage()) {
    const active    = state.players.filter(p => !p.dropped);
    const submitted = active.filter(p => p.has_decklist).length;
    dlBtn.textContent = `Decklists (${submitted}/${active.length})`;
  }
  if (!canManage()) return;
  document.getElementById('owner-actions').classList.remove('hidden');
  document.getElementById('player-actions').classList.remove('hidden');
  document.getElementById('draft-seat-actions').classList.toggle('hidden', !isDraftPreRound1());

  // Neutral action button — the current state is conveyed by the status pill,
  // so this just states what clicking will do. Hidden once the event is complete
  // (reopening registration on a finished event makes no sense).
  const regBtn = document.getElementById('btn-toggle-reg');
  regBtn.classList.toggle('hidden', eventStage() === 'completed');
  regBtn.textContent = state.registration === 'open'
    ? 'Close registration'
    : 'Open registration';

  const pairBtn = document.getElementById('btn-pair');
  const cutEl   = document.getElementById('cut-controls');
  pairBtn.classList.remove('hidden');
  cutEl.classList.add('hidden');
  cutEl.innerHTML = '';

  const last = state.rounds[state.rounds.length - 1] || null;

  if (isBracketRound(last)) {
    // Playoff under way: advance by pairing the winners, or it's the final.
    if (last.length === 1) {
      pairBtn.textContent = 'Event complete';
      pairBtn.disabled    = true;
    } else {
      pairBtn.textContent = `Pair ${bracketRoundName(last.length / 2)}`;
      pairBtn.disabled    = false;
    }
  } else if (!swissComplete()) {
    const swissDone = state.rounds.filter(r => !isBracketRound(r)).length;
    pairBtn.textContent = `Pair round ${swissDone + 1}`;
    pairBtn.disabled    = false;
  } else {
    // Swiss is done — offer a cut to playoff (sizes that fit the field), else
    // the event is simply complete.
    const active = state.players.filter(p => !p.dropped).length;
    const sizes  = state.structure === 'swiss' ? [] : [4, 8, 16].filter(n => n <= active);
    if (sizes.length) {
      pairBtn.classList.add('hidden');
      // The cut buttons replace the pair-next button here, so they carry the same
      // primary emphasis — the swiss is done and a cut is the next action.
      cutEl.innerHTML =
        '<span class="muted">Cut to playoff:</span>' +
        sizes.map(n => `<button class="btn" onclick="cutToTop(${n})">Top ${n}</button>`).join('');
      cutEl.classList.remove('hidden');
    } else {
      pairBtn.textContent = 'Event complete';
      pairBtn.disabled    = true;
    }
  }

  // Hide 'Add myself' if already in the player list
  const addSelfBtn = document.getElementById('btn-add-self');
  if (addSelfBtn) {
    const alreadyIn = state.players.some(p => p.google_id === me.user.id);
    addSelfBtn.style.display = alreadyIn ? 'none' : '';
  }


  // Standings release stays in the standings section; pairings release moved into
  // the latest round's action box (see renderRounds).
  document.getElementById('btn-release-standings').classList.toggle(
    'hidden', !(state.delay_standings && state.standings_released === false && state.rounds.length));
  renderDiscordRole();
}

// Organiser control to give all members a Discord role (only when the event is
// linked to a Discord channel).
function renderDiscordRole() {
  const el = document.getElementById('discord-role-controls');
  el.style.display = '';
  if (!state.discord_channel_id) {
    // Not connected — offer the web channel picker (server → channel → Link).
    el.innerHTML = `
      <button class="btn btn-sm" type="button" onclick="showChannelPicker()">Connect Discord</button>
      <span class="dc-state">Post announcements and give players an event role.</span>
      <div id="discord-picker" class="dc-wide hidden">
        <select id="dc-guild" class="discord-select" onchange="loadDiscordChannels()"><option value="">Select a server…</option></select>
        <select id="dc-channel" class="discord-select"><option value="">Select a channel…</option></select>
        <button class="btn btn-sm" type="button" onclick="linkDiscordChannel()">Link</button>
      </div>
      <span id="dc-msg" class="field-help dc-wide"></span>`;
    return;
  }
  const chan = '#' + (state.discord_channel_name || 'channel');
  const server = state.discord_guild_name ? ` on ${escapeHtml(state.discord_guild_name)}` : '';
  const roleName = escapeHtml(state.discord_role_name || 'event role');
  const role = state.discord_role_id
    ? ` · role <span class="pill role">@${roleName}</span>` : '';
  const roleLinks = state.discord_role_id
    ? `<button class="link" type="button" onclick="assignDiscordRole(true)">Re-sync role</button>
       <button class="link muted" type="button" onclick="removeDiscordRole()">Remove role</button>`
    : `<button class="link" type="button" onclick="assignDiscordRole(false)">Create role</button>`;
  const roleCheckbox = state.discord_role_id
    ? `<label style="font-size:0.85rem;font-weight:400"><input type="checkbox" id="announce-mention">
         @mention ${roleName}</label>`
    : '';
  el.innerHTML = `
    <span class="dc-state"><b>${escapeHtml(chan)}</b>${server}${role}</span>
    <button class="link" type="button" onclick="showAnnounceForm()">Post announcement</button>
    ${roleLinks}
    <button class="link muted" type="button" onclick="unlinkDiscord()">Disconnect</button>
    <div id="discord-announce" class="dc-wide hidden" style="flex-direction:column;gap:0.4rem;max-width:420px">
      <textarea id="announce-msg" rows="2" placeholder="Optional message posted above the event card"
                style="width:100%;padding:0.4rem 0.6rem;border:1px solid var(--border);font-size:0.9rem;font-family:inherit"></textarea>
      ${roleCheckbox}
      <div><button class="btn btn-sm" type="button" onclick="sendAnnounce()">Post</button></div>
    </div>
    <span id="dc-msg" class="field-help dc-wide"></span>`;
}

async function showChannelPicker() {
  const res = await fetch(`/api/events/${EVENT_ID}/discord/guilds`);
  const data = res.ok ? await res.json() : { linked: false, guilds: [] };
  // We can only tell which servers you administer if your Discord is linked —
  // send you to link it first.
  if (!data.linked) {
    await alertDialog('Link your Discord account first so we can show the servers you administer.');
    window.location = '/auth/login/discord?link=1&next=' + encodeURIComponent(location.pathname);
    return;
  }
  const guilds = data.guilds || [];
  // No servers → the bot isn't installed in any server you administer: send you
  // to the install/help page instead of showing an empty picker.
  if (!guilds.length) {
    window.open('/discord-bot', '_blank', 'noopener');
    return;
  }
  const sel = document.getElementById('dc-guild');
  sel.innerHTML = '<option value="">Select a server…</option>' +
    guilds.map(g => `<option value="${escapeHtml(g.id)}">${escapeHtml(g.name)}</option>`).join('');
  document.getElementById('discord-picker').classList.remove('hidden');
}

async function loadDiscordChannels() {
  const gid = document.getElementById('dc-guild').value;
  const sel = document.getElementById('dc-channel');
  if (!gid) { sel.innerHTML = '<option value="">Select a channel…</option>'; return; }
  sel.innerHTML = '<option value="">Loading…</option>';
  const res = await fetch(`/api/events/${EVENT_ID}/discord/channels?guild_id=${encodeURIComponent(gid)}`);
  const chans = res.ok ? await res.json() : [];
  sel.innerHTML = '<option value="">Select a channel…</option>' +
    chans.map(c => `<option value="${escapeHtml(c.id)}" data-name="${escapeHtml(c.name)}">#${escapeHtml(c.name)}</option>`).join('');
}

async function linkDiscordChannel() {
  const gid = document.getElementById('dc-guild').value;
  const chSel = document.getElementById('dc-channel');
  const channel_id = chSel.value;
  if (!channel_id) { document.getElementById('dc-msg').textContent = 'Choose a channel.'; return; }
  const channel_name = chSel.options[chSel.selectedIndex].dataset.name || '';
  const gSel = document.getElementById('dc-guild');
  const guild_name = gSel.options[gSel.selectedIndex].textContent || '';
  const res = await fetch(`/api/events/${EVENT_ID}/discord/link`, {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ channel_id, guild_id: gid, channel_name, guild_name }),
  });
  if (res.ok) await init();
  else { const e = await res.json().catch(() => ({})); document.getElementById('dc-msg').textContent = e.error || 'Link failed.'; }
}

function showAnnounceForm() {
  document.getElementById('discord-announce').classList.toggle('hidden');
}

async function sendAnnounce() {
  const message = document.getElementById('announce-msg').value.trim();
  const mentionEl = document.getElementById('announce-mention');
  const res = await fetch(`/api/events/${EVENT_ID}/discord/announce`, {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ message, mention_role: !!(mentionEl && mentionEl.checked) }),
  });
  const d = await res.json().catch(() => ({}));
  document.getElementById('dc-msg').textContent = res.ok ? '✓ Posted to Discord.' : (d.error || 'Could not post.');
}

async function unlinkDiscord() {
  if (!await confirmDialog('Disconnect Discord? The event role (if any) is removed and pairings '
      + 'stop auto-posting to the channel.', { okLabel: 'Disconnect', danger: true })) return;
  const res = await fetch(`/api/events/${EVENT_ID}/discord/unlink`, { method: 'POST' });
  if (res.ok) await init();
  else { const e = await res.json().catch(() => ({})); alertDialog(e.error || 'Could not disconnect.'); }
}

async function assignDiscordRole(isResync) {
  const res = await fetch(`/api/events/${EVENT_ID}/discord-role`, {
    method: 'POST', headers: {'Content-Type':'application/json'}, body: '{}',
  });
  const d = await res.json().catch(() => ({}));
  if (!res.ok) { await alertDialog(d.error || 'Could not set up the Discord role.'); return; }
  await alertDialog(`${isResync ? 'Re-syncing' : 'Created'} @${d.role_name}. Members with a linked `
        + `Discord are being added — a summary will post to your linked channel. Mention `
        + `@${d.role_name} there to announce to everyone.`);
  await init();
}

async function removeDiscordRole() {
  if (!await confirmDialog('Remove the event role from your Discord server?',
                           { okLabel: 'Remove role', danger: true })) return;
  const res = await fetch(`/api/events/${EVENT_ID}/discord-role`, { method: 'DELETE' });
  if (res.ok) await init();
  else { const e = await res.json().catch(() => ({})); alertDialog(e.error || 'Could not remove the role.'); }
}

async function releaseDelivery(what) {
  const res = await fetch(`/api/events/${EVENT_ID}/release`, {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ what }),
  });
  if (res.ok) await init();
  else { const e = await res.json().catch(() => ({})); alertDialog(e.error || 'Release failed.'); }
}

async function toggleRegistration() {
  const next = state.registration === 'open' ? 'closed' : 'open';
  const res  = await fetch(`/api/events/${EVENT_ID}`, {
    method: 'PUT', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ registration: next }),
  });
  if (res.ok) { state.registration = next; render(); }
}

async function pairNextRound() {
  const res = await fetch(`/api/events/${EVENT_ID}/pair`, { method: 'POST' });
  if (res.ok) await init();
  else { const e = await res.json(); alertDialog(e.error || 'Pairing failed.'); }
}

// ── Registration banners ───────────────────────────────────────────────────────

function renderBanners() {
  const regBanner    = document.getElementById('register-banner');
  const playerBanner = document.getElementById('player-banner');
  const waitlistBanner = document.getElementById('waitlist-banner');
  regBanner.classList.add('hidden');
  playerBanner.classList.add('hidden');
  waitlistBanner.classList.add('hidden');

  // Already a participant (Google account or guest) — show the participant
  // banner even to managers, so an organiser who registered can still withdraw.
  if (myPlayer && !myPlayer.dropped) {
    playerBanner.classList.remove('hidden');
    const isGuest = !myPlayer.google_id && guestToken;
    // Self-service drops may be turned off, or the drop deadline may have passed —
    // in either case hide Withdraw and tell the player to reach the organiser.
    const dropBlocked = state.self_service_drop_enabled === false
      ? "Self-service drops are off for this event — contact the organizer to drop."
      : (state.unenroll_end && new Date().toISOString().slice(0, 10) > state.unenroll_end)
        ? `The drop deadline (${state.unenroll_end}) has passed — contact the organizer to drop.`
        : '';
    const msgEl = document.getElementById('player-banner-msg');
    // Once the event is over, congratulate them with their final placing (plus a
    // link to their decklist) instead of the "you're registered" / withdraw copy.
    if (eventStage() === 'completed') {
      const place = eventPlacement();
      msgEl.innerHTML = place ? `You finished <strong>${place}</strong> in this event. GGs!`
                              : 'This event is complete. GGs!';
      document.getElementById('withdraw-btn').style.display = 'none';
      document.getElementById('guest-link-btn').style.display = isGuest ? '' : 'none';
      const dbtn = document.getElementById('btn-decklist');
      const visLink = document.getElementById('decklist-visibility-link');
      if (state.requires_decklists && myPlayer.has_decklist) {
        dbtn.textContent = 'View decklist';
        dbtn.style.display = '';
        if (visLink) { visLink.textContent = 'View your decklist →'; visLink.style.display = ''; }
      } else {
        dbtn.style.display = 'none';
        if (visLink) visLink.style.display = 'none';
      }
      return;
    }
    let bannerMsg = isGuest
      ? "You're in! Save your private link to report results from another device."
      : "You're registered for this event.";
    if (dropBlocked) bannerMsg += ' ' + dropBlocked;
    msgEl.textContent = bannerMsg;
    // Guests have no Google session, so they can't use the Withdraw endpoint;
    // offer the private link instead (organiser can drop them if needed).
    document.getElementById('withdraw-btn').style.display   = (isGuest || dropBlocked) ? 'none' : '';
    document.getElementById('guest-link-btn').style.display = isGuest ? '' : 'none';
    renderDecklistButton();
    return;
  }

  // Already on the waitlist — show position + a way to leave.
  if (state.my_waitlist) {
    waitlistBanner.classList.remove('hidden');
    const w = state.my_waitlist;
    document.getElementById('waitlist-banner-msg').textContent =
      `You're on the waitlist — position ${w.position} of ${w.total}. `
      + 'The organizer will promote players as spots open up.';
    return;
  }

  if (canManage()) return;  // managers who aren't playing don't register

  // A finished event has nothing to offer a non-participant — skip the
  // "Registration is closed" banner entirely.
  if (eventStage() === 'completed') return;

  // Not yet a participant — offer to join (or join the waitlist when full).
  regBanner.classList.remove('hidden');
  const blocked = selfRegBlockedReason();
  const signinBtn = document.getElementById('register-signin-btn');
  const selfBtn   = document.getElementById('register-self-btn');
  const waitBtn   = document.getElementById('join-waitlist-btn');
  signinBtn.style.display = selfBtn.style.display = waitBtn.style.display = 'none';
  if (!blocked) {
    const cap     = state.registration_cap || 0;
    const active  = state.players.filter(p => !p.dropped).length;
    const capText = cap ? ` (${active}/${cap} spots taken)` : '';
    const full    = state.is_full;
    let msg = full ? `This event is full${capText}.` : `Registration is open${capText}.`;
    if (state.registration_end) msg += ` Closes ${state.registration_end}.`;
    if (full) {
      msg += me.signed_in ? ' Join the waitlist to claim a spot if one opens.'
                          : ' Sign in to join the waitlist.';
    } else if (!me.signed_in) {
      msg += ' Sign in or create an account to register.';
    }
    document.getElementById('register-banner-msg').textContent = msg;
    const _regNext = window.location.pathname +
      (window.location.search ? window.location.search + '&register=1' : '?register=1');
    signinBtn.href = '/auth/login?next=' + encodeURIComponent(_regNext);
    signinBtn.textContent = full ? 'Sign in to join the waitlist' : 'Register for this event';
    if (!me.signed_in)   signinBtn.style.display = '';
    else if (full)       waitBtn.style.display = '';
    else                 selfBtn.style.display = '';
    document.getElementById('register-buttons').classList.remove('hidden');
    document.getElementById('register-form').classList.add('hidden');
    regBanner.classList.remove('banner-closed');
  } else {
    document.getElementById('register-banner-msg').textContent = blocked;
    document.getElementById('register-buttons').classList.add('hidden');
    document.getElementById('register-form').classList.add('hidden');
    regBanner.classList.add('banner-closed');
  }
}

// ── Decklists ────────────────────────────────────────────────────────────────
function _guestHeaders() {
  return guestToken ? { 'X-Guest-Token': guestToken } : {};
}
function _decklistLocked() {
  const dd = state.decklist_deadline;
  return !!dd && new Date().toISOString().slice(0, 10) > dd;
}

// The participant's own Submit/Edit/View button in the player banner.
function renderDecklistButton() {
  const btn = document.getElementById('btn-decklist');
  const visLink = document.getElementById('decklist-visibility-link');
  if (!state.requires_decklists || !myPlayer) {
    btn.style.display = 'none';
    if (visLink) visLink.style.display = 'none';
    return;
  }
  const locked = _decklistLocked();
  btn.textContent = locked ? 'View decklist'
                  : (myPlayer.has_decklist ? 'Edit decklist' : 'Submit decklist');
  btn.style.display = '';
  if (visLink) {
    visLink.textContent = myPlayer.has_decklist ? 'Edit your decklist →' : 'Submit your decklist →';
    visLink.style.display = '';
  }
}

const VALIDATION_LABELS = { premodern: 'Premodern' };

function renderDecklistValidation(v, flash) {
  const el = document.getElementById('decklist-result');
  if (!v) { el.innerHTML = flash ? `<p class="dl-ok">${escapeHtml(flash)}</p>` : ''; return; }
  let html = '';
  if (flash) html += `<p class="dl-ok">${escapeHtml(flash)}</p>`;
  html += `<p class="dl-counts">Maindeck: <strong>${v.maindeck_count}</strong> · Sideboard: ${v.sideboard_count}</p>`;
  if (v.note) html += `<p class="dl-note">${escapeHtml(v.note)}</p>`;
  if (v.format && v.format !== 'none') {
    if (v.status === 'valid')
      html += `<p class="dl-ok">✓ Legal for ${escapeHtml(VALIDATION_LABELS[v.format] || v.format)}.</p>`;
    else if (v.issues && v.issues.length)
      html += `<ul class="dl-issues">${v.issues.map(i =>
        `<li class="dl-${i.severity}">${escapeHtml(i.message)}</li>`).join('')}</ul>`;
  }
  el.innerHTML = html;
}

async function openMyDecklist() {
  const res = await fetch(`/api/events/${EVENT_ID}/decklist`, { headers: _guestHeaders() });
  if (!res.ok) { const e = await res.json().catch(() => ({})); alertDialog(e.error || 'Could not load your decklist.'); return; }
  const d = await res.json();
  document.getElementById('decklist-name').value = d.name || '';
  setDecklistMode(!!d.locked, d.text || '');   // locked = read-only display
  document.getElementById('decklist-modal-title').textContent =
    d.locked ? 'Your decklist' : (d.text ? 'Edit your decklist' : 'Submit your decklist');
  const noteParts = [];
  if (state.validation_format && state.validation_format !== 'none')
    noteParts.push(`Validated for ${VALIDATION_LABELS[state.validation_format] || state.validation_format}.`);
  if (d.locked) noteParts.push(`The deadline (${d.deadline}) has passed — your list is read-only.`);
  else if (state.decklist_deadline) noteParts.push(`Due by ${state.decklist_deadline}.`);
  document.getElementById('decklist-modal-note').textContent = noteParts.join(' ');
  renderPrintHelp(d.locked);
  document.getElementById('decklist-save-btn').style.display = d.locked ? 'none' : '';
  document.getElementById('decklist-save-close-btn').style.display = d.locked ? 'none' : '';
  document.getElementById('moxfield-import').style.display = (MOXFIELD_IMPORT && !d.locked) ? 'flex' : 'none';
  document.getElementById('moxfield-url').value = '';
  renderDecklistValidation(d.validation);
  document.getElementById('decklist-modal').classList.remove('hidden');
  if (!d.locked) autoGrowDecklist(document.getElementById('decklist-text'));
}

// Grow the decklist textarea to fit its content (up to ~60% of the viewport, then
// it scrolls), so the field expands instead of staying a fixed height.
function autoGrowDecklist(el) {
  el.style.height = 'auto';
  el.style.height = Math.min(el.scrollHeight + 2, Math.round(window.innerHeight * 0.6)) + 'px';
}

// Show which print-legality tags this event allows + how to mark a card line.
function renderPrintHelp(locked) {
  const el = document.getElementById('decklist-print-help');
  el.style.display = 'none'; el.innerHTML = '';
  if (locked) return;
  const tags = [];
  if (state.allow_proxies) {
    let label = 'Proxies';
    if (state.proxy_policy === 'limited' && state.proxy_limit) label += ` (up to ${state.proxy_limit})`;
    else if (state.proxy_policy === 'unlimited') label += ' (no limit)';
    tags.push([label, 'Proxy']);
  }
  if (state.allow_gold_border) tags.push(['Gold-border', 'Gold Border']);
  if (state.allow_ce) tags.push(['Collector’s Edition', 'CE']);
  if (state.allow_ie) tags.push(['International Edition', 'IE']);
  if (!tags.length) return;
  const items = tags.map(t => `<li>${escapeHtml(t[0])}</li>`).join('');
  let body = `<ul class="print-allowed">${items}</ul>`
    + `<p class="print-mark">Mark a card by adding its tag at the end of the line — e.g. `
    + `<code>${escapeHtml('4 Lightning Bolt [' + tags[0][1] + ']')}</code>. `
    + `Untagged cards count as normal printings.</p>`;
  if (state.allow_proxies && state.proxy_note)
    body += `<p class="print-proxy"><strong>Proxy policy:</strong> ${escapeHtml(state.proxy_note)}</p>`;
  el.innerHTML = `<summary>Allowed printings</summary><div class="print-body">${body}</div>`;
  el.open = true;
  el.style.display = '';
}

// Switch the modal between editable (textarea) and read-only (static text block).
function setDecklistMode(readonly, text) {
  const ta = document.getElementById('decklist-text');
  const view = document.getElementById('decklist-view');
  const nameField = document.getElementById('decklist-name-field');
  if (nameField) nameField.style.display = readonly ? 'none' : '';
  if (readonly) {
    ta.style.display = 'none';
    const has = (text || '').trim();
    // When empty, hide the block entirely — the modal note already says so.
    view.style.display = has ? 'block' : 'none';
    view.textContent = has ? text : '';
  } else {
    view.style.display = 'none';
    ta.style.display = '';
    ta.readOnly = false;
    ta.value = text || '';
  }
}

async function importMoxfield(btn) {
  const url = document.getElementById('moxfield-url').value.trim();
  if (!url) return;
  const orig = btn.textContent;
  btn.disabled = true; btn.textContent = 'Importing…';
  try {
    const endpoint = decklistOrgPlayerId
      ? `/api/events/${EVENT_ID}/players/${encodeURIComponent(decklistOrgPlayerId)}/decklist/import-moxfield`
      : `/api/events/${EVENT_ID}/decklist/import-moxfield`;
    const headers = {'Content-Type': 'application/json'};
    if (!decklistOrgPlayerId) Object.assign(headers, _guestHeaders());
    const res = await fetch(endpoint, { method: 'POST', headers, body: JSON.stringify({ url }) });
    const d = await res.json().catch(() => ({}));
    if (!res.ok) { alertDialog(d.error || 'Could not import from Moxfield.'); return; }
    document.getElementById('decklist-text').value = d.text || '';
    if (d.name) document.getElementById('decklist-name').value = d.name;
    document.getElementById('decklist-result').innerHTML =
      '<p class="dl-note">Imported from Moxfield — review and Save to submit.</p>';
  } finally { btn.disabled = false; btn.textContent = orig; }
}

// `close` true → save and close the modal ("Save"); false → save and stay open
// to keep editing ("Save and continue editing").
async function saveMyDecklist(close) {
  const saveBtn  = document.getElementById('decklist-save-btn');
  const closeBtn = document.getElementById('decklist-save-close-btn');
  const active = close ? closeBtn : saveBtn;
  const orig = active.textContent;
  saveBtn.disabled = closeBtn.disabled = true;
  active.textContent = 'Saving…';
  try {
    const text = document.getElementById('decklist-text').value;
    const name = document.getElementById('decklist-name').value;
    const url = decklistOrgPlayerId
      ? `/api/events/${EVENT_ID}/players/${encodeURIComponent(decklistOrgPlayerId)}/decklist`
      : `/api/events/${EVENT_ID}/decklist`;
    const headers = {'Content-Type': 'application/json'};
    if (!decklistOrgPlayerId) Object.assign(headers, _guestHeaders());
    const res = await fetch(url, { method: 'POST', headers, body: JSON.stringify({ text, name }) });
    const d = await res.json().catch(() => ({}));
    if (!res.ok) {
      if (d.validation) renderDecklistValidation(d.validation);
      else alertDialog(d.error || 'Could not save the decklist.');
      return;
    }
    if (decklistOrgPlayerId) {
      const p = state.players.find(x => x.id === decklistOrgPlayerId);
      if (p) { p.has_decklist = d.has_decklist; p.decklist_status = d.validation ? d.validation.status : null; }
      renderPlayers();
      renderOwnerActions();
    } else {
      if (myPlayer) myPlayer.has_decklist = d.has_decklist;
      const p = state.players.find(x => x.id === (myPlayer && myPlayer.id));
      if (p) { p.has_decklist = d.has_decklist; p.decklist_status = d.validation ? d.validation.status : null; }
      renderPlayers();
      renderDecklistButton();   // first save flips "Submit decklist" → "Edit decklist"
    }
    if (close) closeDecklistModal();
    else renderDecklistValidation(d.validation, 'Saved.');   // keep modal open to show feedback
  } finally { saveBtn.disabled = closeBtn.disabled = false; active.textContent = orig; }
}

function closeDecklistModal() {
  decklistOrgPlayerId = null;
  document.getElementById('decklist-modal').classList.add('hidden');
}

// Organiser: view/edit a specific player's decklist.
async function openPlayerDecklist(playerId) {
  const res = await fetch(`/api/events/${EVENT_ID}/players/${playerId}/decklist`);
  if (!res.ok) { const e = await res.json().catch(() => ({})); alertDialog(e.error || 'Could not load that decklist.'); return; }
  const d = await res.json();
  decklistOrgPlayerId = playerId;
  document.getElementById('decklist-modal-title').textContent = `${d.name}'s decklist`;
  document.getElementById('decklist-modal-note').textContent =
    d.updated_at ? `Submitted ${new Date(d.updated_at).toLocaleString()}.` : 'No decklist submitted yet.';
  document.getElementById('decklist-name').value = d.deck_name || '';
  setDecklistMode(false, d.text || '');
  document.getElementById('decklist-save-btn').style.display = '';
  document.getElementById('decklist-save-close-btn').style.display = '';
  document.getElementById('moxfield-import').style.display = MOXFIELD_IMPORT ? 'flex' : 'none';
  document.getElementById('moxfield-url').value = '';
  renderPrintHelp(false);
  renderDecklistValidation(d.validation);
  document.getElementById('decklist-modal').classList.remove('hidden');
  autoGrowDecklist(document.getElementById('decklist-text'));
}

// Mirrors the backend gate: why self-registration is unavailable, or null if open.
function selfRegBlockedReason() {
  if (state.registration !== 'open') return 'Registration is closed.';
  if (state.registration_type === 'invite_only')
    return 'This event is by invitation — contact the organiser to be added.';
  const today = new Date().toISOString().slice(0, 10);
  if (state.registration_start && today < state.registration_start)
    return `Registration opens on ${state.registration_start}.`;
  if (state.registration_end && today > state.registration_end)
    return `Registration closed on ${state.registration_end}.`;
  return null;
}

// Round-timer widget. A timer no longer auto-starts on pairing: the organiser
// starts it with the Start-timer button, after which it counts down live.
let roundTimerInterval = null;
// Drives the masthead clock (and the "left" text on the Your match card). Players
// see it once the timer starts; organisers also see it before, showing the round
// length and a Start timer button (a quiet Restart link while it runs).
function renderRoundTimer() {
  if (roundTimerInterval) { clearInterval(roundTimerInterval); roundTimerInterval = null; }
  const el = document.getElementById('round-timer');
  if (!el) return;
  const txt = document.getElementById('timer-text');
  const mins = state.round_timer_minutes || 0;
  const last = state.rounds[state.rounds.length - 1] || null;
  const started = !!state.round_started_at, mgr = canManage();
  if (pairingsHeld() || !mins || !last || roundFinished(last) || !(started || mgr)) {
    el.classList.add('hidden');
    return;
  }

  el.classList.remove('hidden', 'timer-up');
  document.getElementById('clock-round').textContent = roundLabel(state.rounds.length - 1);
  document.getElementById('clock-label').textContent = started ? 'Time left' : 'Round time';
  document.getElementById('clock-start').classList.toggle('hidden', started || !mgr);
  document.getElementById('clock-restart').classList.toggle('hidden', !started || !mgr);
  if (!started) { txt.textContent = `${mins}:00`; return; }
  const endMs = new Date(state.round_started_at).getTime() + mins * 60000;
  const tick = () => {
    const remaining = endMs - Date.now();
    if (remaining > 0) {
      const m = Math.floor(remaining / 60000), s = Math.floor((remaining % 60000) / 1000);
      txt.textContent = `${m}:${String(s).padStart(2, '0')}`;
      el.classList.remove('timer-up');
    } else {
      txt.textContent = "Time!";
      el.classList.add('timer-up');
    }
    const yt = document.getElementById('yours-time');
    if (yt) yt.textContent = remaining > 0 ? ` · ${txt.textContent} left` : ' · time';
  };
  tick();
  roundTimerInterval = setInterval(tick, 1000);
}

// Start (or restart) the round timer — both stamp the start time to now.
async function startTimer() {
  const res = await fetch(`/api/events/${EVENT_ID}/timer`, { method: 'POST' });
  if (res.ok) { const d = await res.json(); state.round_started_at = d.round_started_at; render(); }
  else { alertDialog('Could not start the timer.'); }
}

// Tell a registered player when an intentional draw this round locks their cut.
function renderIdBanner() {
  const el = document.getElementById('id-banner');
  el.classList.add('hidden');
  // The advisory only makes sense while a cut is still being raced for: hide it
  // once the top cut has started, and when there aren't more active players than
  // cut slots (everyone's already in, so there's nothing to draw into).
  const cut = state.planned_cut_size || 0;
  const activeCount = state.players.filter(p => !p.dropped).length;
  if (state.cut_size > 0 || !cut || activeCount <= cut) return;
  if (myPlayer && !myPlayer.dropped && (state.id_safe_ids || []).includes(myPlayer.id)) {
    document.getElementById('id-banner-msg').textContent =
      `You can intentionally draw this round and make the Top ${state.planned_cut_size}. You legend!`;
    el.classList.remove('hidden');
  }
}

// Organiser-only alert: when two players fixed to different tables are paired,
// assign_tables seats the match at the lower table — flag it so the organiser can
// physically adjust or manually move the match (the banner clears if they move it
// to a neutral table). Persists while the clash stands, for the latest round.
function renderSeatConflicts() {
  const el = document.getElementById('seat-conflict-banner');
  el.classList.add('hidden');
  if (!canManage() || !state.tables_enabled || !state.rounds.length) return;
  const round = state.rounds[state.rounds.length - 1];
  const fixedOf = {};
  state.players.forEach(p => { if (p.fixed_table) fixedOf[p.id] = p.fixed_table; });
  const conflicts = [];
  for (const m of round) {
    if (m.is_bye) continue;
    const f1 = fixedOf[m.player1_id], f2 = fixedOf[m.player2_id];
    // A clash only when both are fixed to *different* tables and the match is still
    // seated at one of them (a manual move to a neutral table resolves it).
    if (f1 && f2 && f1 !== f2 && (m.table === f1 || m.table === f2)) {
      conflicts.push({ table: m.table, a: m.player1_id, b: m.player2_id });
    }
  }
  if (!conflicts.length) return;
  document.getElementById('seat-conflict-msg').innerHTML = conflicts.map(c =>
    `<strong>Fixed Seating Conflict:</strong> Table ${c.table} assigned. ` +
    `Physical adjustment may be required for ${escapeHtml(playerName(c.a))} or ${escapeHtml(playerName(c.b))}.`
  ).join('<br>');
  el.classList.remove('hidden');
}


function showRegisterForm() {
  document.getElementById('register-buttons').classList.add('hidden');
  const form = document.getElementById('register-form');
  form.classList.remove('hidden');
  form.style.display = 'flex';
  // Signed-in users register under their account name (not editable here).
  document.getElementById('display-name-input').style.display = 'none';
  // Show the entry-code box only when the event requires one.
  document.getElementById('entry-code-input').classList.toggle('hidden', !state.entry_code_required);
  // Only ask for a Discord handle if we don't already have one on file.
  const discordInput = document.getElementById('discord-input');
  discordInput.style.display = me.has_discord ? 'none' : '';
  if (!me.has_discord) discordInput.focus();
}

function cancelRegister() {
  document.getElementById('register-form').classList.add('hidden');
  document.getElementById('register-buttons').classList.remove('hidden');
}

async function submitRegister() {
  // Registration is account-based (guest "join by name" was removed). Display
  // name comes from the account, so we only send the optional discord/entry code.
  const discord = document.getElementById('discord-input').value.trim();
  const entry_code = document.getElementById('entry-code-input').value.trim();
  const res = await fetch(`/api/events/${EVENT_ID}/register`, {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ discord, entry_code }),
  });
  if (res.ok) {
    myPlayer = await res.json();
    // Upsert: re-registering re-activates an existing (dropped) entry, so
    // replace it in place rather than pushing a duplicate.
    const i = state.players.findIndex(p => p.id === myPlayer.id);
    if (i >= 0) state.players[i] = myPlayer; else state.players.push(myPlayer);
    render();
    burstConfetti(document.querySelector('.banner-player') || document.querySelector('.mast h1'), "You're registered!");
  } else { const e = await res.json(); alertDialog(e.error || 'Registration failed.'); }
}

function copyGuestLink(btn) {
  const link = `${window.location.origin}/events/${EVENT_ID}#t=${guestToken}`;
  const done = () => {
    const orig = btn.textContent;
    btn.textContent = 'Link copied!'; btn.disabled = true;
    setTimeout(() => { btn.textContent = orig; btn.disabled = false; }, 1500);
  };
  navigator.clipboard.writeText(link).then(done, () => promptDialog('Your private link:', link, { okLabel: 'Done' }));
}

function dropConfirmMessage() {
  const lines = ['Withdraw from this event?'];
  if (state.unenroll_end) lines.push(`\nDrop deadline: ${state.unenroll_end}`);
  if (state.drop_policy_text)   lines.push(`\n${state.drop_policy_text}`);
  if (state.refund_policy_text || state.refund_window_end) {
    let r = `\nRefund policy: ${state.refund_policy_text || ''}`.trimEnd();
    if (state.refund_window_end) r += ` (refunds offered through ${state.refund_window_end})`;
    lines.push(r);
  }
  return lines.join('\n');
}

async function unregister() {
  if (!await confirmDialog(dropConfirmMessage(), { okLabel: 'Withdraw', danger: true })) return;
  const res = await fetch(`/api/events/${EVENT_ID}/unregister`, { method: 'POST' });
  if (res.ok) {
    if (state.rounds.length) { myPlayer.dropped = true; }
    else { state.players = state.players.filter(p => p.google_id !== me.user.id); myPlayer = null; }
    render();
  } else {
    const e = await res.json().catch(() => ({}));
    alertDialog(e.error || 'Could not withdraw.');
  }
}

// Re-fetch the event and re-render (after a waitlist action changes server state).
async function reloadState() {
  state = await (await fetch(`/api/events/${EVENT_ID}`)).json();
  myPlayer = me.signed_in
    ? (state.players.find(p => p.google_id === me.user.id) || null)
    : (guestPlayerId ? (state.players.find(p => p.id === guestPlayerId) || null) : null);
  render();
}

// ── Waitlist ─────────────────────────────────────────────────────────────────

async function joinWaitlist() {
  const body = {};
  const code = document.getElementById('entry-code-input');
  if (code && code.value.trim()) body.entry_code = code.value.trim();
  const res = await fetch(`/api/events/${EVENT_ID}/waitlist`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  });
  const d = await res.json().catch(() => ({}));
  if (res.ok) await reloadState();
  else alertDialog(d.error || 'Could not join the waitlist.');
}

async function leaveWaitlist() {
  if (!await confirmDialog('Leave the waitlist for this event?',
                           { okLabel: 'Leave Waitlist', danger: true })) return;
  const res = await fetch(`/api/events/${EVENT_ID}/waitlist/leave`, { method: 'POST' });
  const d = await res.json().catch(() => ({}));
  if (res.ok) await reloadState();
  else alertDialog(d.error || 'Could not leave the waitlist.');
}

async function promoteWaitlist(wid, name) {
  if (!await confirmDialog(`Promote ${name} into the event?`, { okLabel: 'Promote' })) return;
  const res = await fetch(`/api/events/${EVENT_ID}/waitlist/${wid}/promote`, { method: 'POST' });
  const d = await res.json().catch(() => ({}));
  if (res.ok) { await reloadState(); }
  else alertDialog(d.error || 'Could not promote that player.');
}

async function removeWaitlist(wid, name) {
  if (!await confirmDialog(`Remove ${name} from the waitlist?`,
                           { okLabel: 'Remove', danger: true })) return;
  const res = await fetch(`/api/events/${EVENT_ID}/waitlist/${wid}/remove`, { method: 'POST' });
  const d = await res.json().catch(() => ({}));
  if (res.ok) await reloadState();
  else alertDialog(d.error || 'Could not remove that player.');
}

// Organiser-only waitlist roster: active queue (oldest first) with promote/remove.
function renderWaitlist() {
  const section = document.getElementById('waitlist-section');
  const activity = document.getElementById('activity-section');
  if (!section) return;
  if (!canManage()) { section.classList.add('hidden'); if (activity) activity.classList.add('hidden'); return; }
  if (activity) activity.classList.remove('hidden');
  const active = (state.waitlist || []).filter(w => w.status === 'waitlisted')
                    .sort((a, b) => (a.joined_at || '').localeCompare(b.joined_at || ''));
  // Nothing waiting → no section at all (organisers only see it when it matters).
  if (!active.length) { section.classList.add('hidden'); return; }
  section.classList.remove('hidden');
  document.getElementById('waitlist-count').textContent = active.length;
  const q = (document.getElementById('waitlist-search').value || '').trim().toLowerCase();
  const shown = q ? active.filter(w =>
      (w.name || '').toLowerCase().includes(q) ||
      (w.email || '').toLowerCase().includes(q) ||
      (w.discord || '').toLowerCase().includes(q)) : active;
  const body = document.getElementById('waitlist-list');
  body.innerHTML = shown.map(w => `<li>
      <span class="hd">${active.indexOf(w) + 1}</span>
      <button class="nm" type="button" onclick="openWaitlistDetails('${w.id}')">${escapeHtml(w.name)}</button>
      ${w.discord ? `<span class="hd">${escapeHtml(atHandle(w.discord))}</span>` : ''}
      <span class="sp"></span></li>`).join('')
    || '<li class="empty">No waitlisted players match your search.</li>';
}

// Waitlist "Details" — info + Promote/Remove for one waitlisted player (mirrors
// the roster's player-details modal so mobile rows stay compact).
let wlDetailsId = null;
function openWaitlistDetails(wid) {
  const w = (state.waitlist || []).find(x => x.id === wid && x.status === 'waitlisted');
  if (!w) return;
  wlDetailsId = wid;
  document.getElementById('wld-title').textContent = w.name;
  const meta = [w.email, w.discord ? '@' + w.discord : '', fmtJoined(w.joined_at)].filter(Boolean).join(' · ');
  const metaEl = document.getElementById('wld-meta');
  metaEl.textContent = meta;
  metaEl.style.display = meta ? '' : 'none';
  const promote = state.is_full
    ? `<button class="btn" disabled title="Event is at capacity — drop a player first">Promote into event</button>`
    : `<button class="btn" onclick="wldRun('promote')">Promote into event</button>`;
  document.getElementById('wld-actions').innerHTML = promote
    + `<button class="btn btn-danger" onclick="wldRun('remove')">Remove from waitlist</button>`;
  document.getElementById('waitlist-details-modal').classList.remove('hidden');
}
function closeWaitlistDetails() {
  document.getElementById('waitlist-details-modal').classList.add('hidden');
}
function wldRun(action) {
  const w = (state.waitlist || []).find(x => x.id === wlDetailsId);
  closeWaitlistDetails();
  if (!w) return;
  if (action === 'promote') promoteWaitlist(w.id, w.name);
  else if (action === 'remove') removeWaitlist(w.id, w.name);
}

// 'YYYY-MM-DDTHH:MM...' → short, local date+time for the joined-at column.
function fmtJoined(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  return isNaN(d) ? '' : `joined ${d.toLocaleDateString()} ${d.toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'})}`;
}
function escapeAttr(s) { return escapeHtml(s).replace(/'/g, '&#39;'); }

// Toggle the activity section, loading its entries the first time it's opened.
function toggleActivity() {
  toggleSection('activity');
  const open = !document.getElementById('activity-body').classList.contains('collapsed');
  if (open && !activityLoaded) loadActivityLog();
}

// Organiser-only activity log (lazy-loaded the first time the section opens, then
// filtered client-side by the search box).
let activityLoaded = false;
let activityEntries = [];
async function loadActivityLog() {
  if (!canManage()) return;
  const res = await fetch(`/api/events/${EVENT_ID}/log`);
  if (!res.ok) return;
  activityEntries = await res.json();
  activityLoaded = true;
  renderActivityLog();
}

function renderActivityLog() {
  const list = document.getElementById('activity-list');
  if (!list) return;
  const q = (document.getElementById('activity-search').value || '').trim().toLowerCase();
  const shown = q
    ? activityEntries.filter(en => `${en.actor_name || ''} ${en.detail || ''} ${en.action || ''}`
        .toLowerCase().includes(q))
    : activityEntries;
  if (!activityEntries.length) {
    list.innerHTML = '<li class="empty">No activity recorded yet.</li>';
    return;
  }
  list.innerHTML = shown.length
    ? shown.map(en => `<li><span class="act-when">${escapeHtml(fmtJoined(en.at).replace(/^joined /, ''))}</span>
        <span class="act-text">${escapeHtml(en.actor_name || 'Someone')}: ${escapeHtml(en.detail || en.action)}</span></li>`).join('')
    : '<li class="empty">No activity matches your search.</li>';
}

// ── Rounds & matches ───────────────────────────────────────────────────────────

function renderRounds() {
  // Hide the whole Rounds section from players until the first round is paired
  // (organisers keep it — that's where the "Pair round 1" button lives).
  const roundsBlock = document.getElementById('rounds');
  if (roundsBlock) roundsBlock.classList.toggle('hidden', !canManage() && !state.rounds.length);
  const el = document.getElementById('rounds-container');
  // When pairings are delayed and not yet released, players see a placeholder
  // in place of the latest (hidden) round.
  const hiddenCard = state.pairings_hidden
    ? `<div class="round-card"><div class="round-header"><strong>Next round</strong></div>
         <p class="empty" style="padding:0.75rem 1rem">Pairings haven't been posted yet — check back soon.</p></div>`
    : '';
  if (!state.rounds.length) {
    el.innerHTML = hiddenCard || '<p class="empty">No rounds yet. Add players and pair the first round.</p>';
    return;
  }
  el.innerHTML = state.rounds.map((round, i) => {
    const bracket = isBracketRound(round);
    // Playoff pairings are set by the bracket (winners advance), so they can't
    // be hand-edited or re-paired like Swiss rounds.
    const canEdit = !bracket && canManage();
    const isLatest = i === state.rounds.length - 1;
    const finished  = roundFinished(round);
    const collapsed = isRoundCollapsed(i, round);
    const label = roundLabel(i);
    // Keep original indices (matches are reported by index), but in the current
    // in-progress round float the signed-in player's own match to the top.
    const ordered = round.map((m, mi) => ({ m, mi }));
    if (isLatest && !finished)
      ordered.sort((a, b) => (isMyMatch(b.m) ? 1 : 0) - (isMyMatch(a.m) ? 1 : 0));
    const matchesHtml = ordered.map(({ m, mi }) => renderMatch(m, i, mi)).join('');
    return `<div class="round-card ${collapsed ? 'collapsed' : ''}">
      <div class="round-header" onclick="toggleRound(${i})" role="button" tabindex="0"
           aria-expanded="${!collapsed}">
        <strong>${label}${finished ? ' <span class="round-done">✓ done</span>' : ''}</strong>
        <span class="round-caret" aria-hidden="true">▾</span>
      </div>
      ${collapsed ? '' : `${roundActionsBox(round, i, {bracket, canEdit, isLatest, finished})}
      <table class="pairings"><tbody>
        ${matchesHtml}
      </tbody></table>`}
    </div>`;
  }).join('') + hiddenCard;
  // Signature moment: a freshly posted round that includes your own match, found
  // for the first time this visit — never on the initial page load.
  if (state.rounds.length > lastCelebratedRound) {
    lastCelebratedRound = state.rounds.length;
    const latest = state.rounds[state.rounds.length - 1];
    if (latest.some(isMyMatch)) {
      const row = el.querySelector('tr.my-match');
      if (row) burstConfetti(row);
    }
  }
}

// The per-round action box below the "Round X" heading. Manager-only. Release
// pairings and the timer live on the live board (racts row) and the clock.
function roundActionsBox(round, i, {bracket, canEdit, isLatest}) {
  if (!canManage()) return '';
  const btns = [];
  if (canEdit)
    btns.push(`<button class="btn btn-sm" onclick="openEditModal(${i})">Edit pairings</button>`);
  if (!bracket && isLatest)
    btns.push(`<button class="btn btn-sm" onclick="repairRound(${i + 1})">Re-pair</button>`);
  btns.push(`<a class="btn btn-sm" href="/events/${EVENT_ID}/rounds/${i + 1}/pairings/print" target="_blank" rel="noopener">Print</a>`);
  return `<div class="round-actions-box">${btns.join('')}</div>`;
}

// Results that mean a match is done with no winner (ordinary + intentional draw).
function isDrawResult(r) { return r === 'draw' || r === '0-0-3'; }

// A round is finished once every match has a result (byes count as done).
function roundFinished(round) {
  return round.every(m => m.is_bye || m.winner_id || isDrawResult(m.result));
}

// Finished rounds collapse by default, except the latest (keep current visible).
// An explicit user toggle takes precedence.
function isRoundCollapsed(i, round) {
  if (i in roundCollapsed) return roundCollapsed[i];
  const isLatest = i === state.rounds.length - 1;
  return roundFinished(round) && !isLatest;
}

function toggleRound(i) {
  roundCollapsed[i] = !isRoundCollapsed(i, state.rounds[i]);
  renderRounds();
}

// Collapse/expand the Players and Standings sections (header click toggles).
function toggleSection(name) {
  const header = document.getElementById(name + '-toggle');
  const body   = document.getElementById(name + '-body');
  const collapsed = body.classList.toggle('collapsed');
  header.classList.toggle('collapsed', collapsed);
  header.setAttribute('aria-expanded', String(!collapsed));
}

// A non-bye match the signed-in player is in (for floating it to the top and
// highlighting its Enter-result button).
function isMyMatch(m) {
  return !!(myPlayer && !myPlayer.dropped && !m.is_bye &&
            (myPlayer.id === m.player1_id || myPlayer.id === m.player2_id));
}

function renderMatch(m, roundIdx, matchIdx) {
  const p1 = seededName(m.player1_id);
  const p2 = m.is_bye ? '— Bye —' : seededName(m.player2_id);
  const mine = isMyMatch(m);
  const canReport = !m.is_bye && (
    canManage() ||
    (myPlayer && !myPlayer.dropped &&
     (myPlayer.id === m.player1_id || myPlayer.id === m.player2_id))
  );

  let resultCell;
  if (m.is_bye) {
    resultCell = '<span class="result-bye">Bye</span>';
  } else if (m.result === 'draw' || m.result === '0-0-3') {
    const editBtn = canManage()
      ? `<div class="result-actions">
           <button class="btn btn-sm" onclick="openResultModal(${roundIdx},${matchIdx},true)">Edit</button>
           <button class="btn btn-sm" onclick="deleteResult(${roundIdx},${matchIdx})">Delete</button>
         </div>`
      : '';
    const drawLabel = m.result === '0-0-3' ? 'Intentional draw 0–0–3' : 'Draw 1–1';
    resultCell = `<span class="result-draw">${drawLabel}</span>${editBtn}`;
  } else if (m.winner_id) {
    const parts = m.result.split('-').map(Number);
    // Show the winner's game count first (e.g. "Hunter 2–1"), regardless of
    // which player the stored 'p1-p2' score is from the perspective of.
    const hi = Math.max(parts[0], parts[1]);
    const lo = Math.min(parts[0], parts[1]);
    const scoreStr = parts[2] != null ? `${hi}–${lo}–${parts[2]}` : `${hi}–${lo}`;
    const editBtn = canManage()
      ? `<div class="result-actions">
           <button class="btn btn-sm" onclick="openResultModal(${roundIdx},${matchIdx},true)">Edit</button>
           <button class="btn btn-sm" onclick="deleteResult(${roundIdx},${matchIdx})">Delete</button>
         </div>`
      : '';
    resultCell = `<span class="result-win">${escapeHtml(seededName(m.winner_id))} ${scoreStr}</span>${editBtn}`;
  } else if (canReport) {
    // Highlight the button on the player's own match so it's the obvious next step.
    resultCell = `<button class="btn btn-sm" onclick="openResultModal(${roundIdx},${matchIdx})">Enter result</button>`;
  } else {
    resultCell = '<span class="result-pending">Pending</span>';
  }

  // Table assignment (when enabled): a badge for the organiser and players alike.
  // Byes are never seated; an unassigned match shows "Table TBD".
  let tableTd = '';
  if (state.tables_enabled) {
    let cell = '';
    if (!m.is_bye) {
      const lbl = m.table ? (state.table_labels || {})[String(m.table)] : '';
      const text = m.table ? `Table ${m.table}${lbl ? ' · ' + escapeHtml(lbl) : ''}` : 'Table TBD';
      cell = canManage()
        ? `<button class="btn-link table-edit-btn${m.table ? '' : ' table-tbd'}" title="Set this match's table" onclick="editMatchTable(${roundIdx},${matchIdx})">${text}</button>`
        : (m.table ? `<span class="table-badge">${text}</span>` : '<span class="table-tbd">Table TBD</span>');
    }
    tableTd = `<td class="table-cell">${cell}</td>`;
  }

  return `<tr class="${mine ? 'my-match' : ''}">
    ${tableTd}
    <td class="p1">${playerNameHtml(m.player1_id, p1)}</td>
    <td class="vs">vs</td>
    <td class="p2">${m.is_bye ? escapeHtml(p2) : playerNameHtml(m.player2_id, p2)}</td>
    <td class="result">${resultCell}</td>
  </tr>`;
}

function playerName(id) {
  const p = state.players.find(p => p.id === id);
  return p ? p.name : id;
}

// In a playoff, prefix a player's name with their bracket seed (e.g. "#3 Alice").
function seededName(id) {
  const name = playerName(id);
  const seed = state.cut_seeds && state.cut_seeds[id];
  return seed ? `#${seed} ${name}` : name;
}

// Escaped name for `id`, linked to /players/<google_id> when that player has one
// (same pattern as the roster/waitlist name links). `displayName` overrides the
// looked-up name so seed-prefixed names (see seededName) still link correctly.
function playerNameHtml(id, displayName) {
  const p = state.players.find(p => p.id === id);
  const name = displayName !== undefined ? displayName : (p ? p.name : id);
  return p && p.google_id
    ? `<a class="player-name" href="/players/${encodeURIComponent(p.google_id)}">${escapeHtml(name)}</a>`
    : escapeHtml(name);
}

// ── Playoff bracket helpers ──────────────────────────────────────────────────
function isBracketRound(round) {
  return !!round && round.length > 0 && round[0].stage === 'bracket';
}

function bracketRoundName(matchCount) {
  if (matchCount === 1) return 'Finals';
  if (matchCount === 2) return 'Semifinals';
  if (matchCount === 4) return 'Quarterfinals';
  return `Top ${matchCount * 2}`;
}

// Every Swiss round paired and its last round fully scored.
function swissComplete() {
  const swiss = state.rounds.filter(r => !isBracketRound(r));
  const numRounds = state.num_rounds || Math.ceil(Math.log2(Math.max(state.players.length, 2)));
  if (swiss.length < numRounds || !swiss.length) return false;
  return swiss[swiss.length - 1].every(m => m.is_bye || m.winner_id || isDrawResult(m.result));
}

async function cutToTop(n) {
  if (!await confirmDialog(`Cut to the Top ${n} and start a single-elimination playoff? This seeds players by the current standings.`,
                           { okLabel: `Cut to Top ${n}` })) return;
  const res = await fetch(`/api/events/${EVENT_ID}/cut`, {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ cut_size: n }),
  });
  if (res.ok) await init();
  else { const e = await res.json().catch(() => ({})); alertDialog(e.error || 'Cut failed.'); }
}

// ── Players ────────────────────────────────────────────────────────────────────

// '@handle' for a stored Discord handle ('' when none).
function atHandle(h) { return h ? (h.startsWith('@') ? h : '@' + h) : ''; }

// Avatar <img> only when the account has one — no placeholder (name sits flush left).
function avatarImg(p) {
  return p.picture ? `<img class="av" alt="" src="${escapeHtml(p.picture)}">` : '';
}

function renderPlayers() {
  const active = state.players.filter(p => !p.dropped);
  const dropped = state.players.length - active.length;
  document.getElementById('player-count').textContent =
    (state.require_check_in && canManage()
      ? `${active.filter(p => p.checked_in).length}/${active.length} checked in`
      : `${active.length} playing`) + (dropped ? ` · ${dropped} dropped` : '');
  // Search box appears only for large rosters (> 20 players); it filters the list
  // by name or Discord handle without affecting the count above.
  const search = document.getElementById('player-search');
  const many = state.players.length > 20;
  search.classList.toggle('hidden', !many);
  const q = many ? (search.value || '').trim().toLowerCase() : '';
  const shown = q
    ? state.players.filter(p => p.name.toLowerCase().includes(q)
                                || (p.discord || '').toLowerCase().includes(q))
    : state.players;
  const mgr = canManage();
  const isDraft = (state.format || '').toLowerCase() === 'draft';
  const list = document.getElementById('player-list');
  list.classList.toggle('org', mgr);
  list.innerHTML = (shown.map(p => {
    // Organisers tap the name for the player modal; everyone else gets the profile link.
    const name = mgr
      ? `<button class="nm" type="button" onclick="openPlayerDetails('${p.id}')">${escapeHtml(p.name)}</button>`
      : p.google_id
        ? `<a class="nm" href="/players/${encodeURIComponent(p.google_id)}">${escapeHtml(p.name)}</a>`
        : `<span class="nm">${escapeHtml(p.name)}</span>`;
    // A missing handle is flagged for organisers: that player won't get bot notifications.
    const hd = p.discord ? `<span class="hd">${escapeHtml(atHandle(p.discord))}</span>`
             : (mgr ? '<span class="hd none">No Discord</span>' : '');
    const seat = isDraft && p.seat ? `<span class="pill">Seat ${p.seat}</span>` : '';
    const drop = p.dropped ? '<span class="pill dropped">Dropped</span>' : '';
    const selfEdit = (!mgr && myPlayer && myPlayer.id === p.id)
      ? `<button class="link" type="button" style="font-size:.8rem" onclick="renamePlayer('${p.id}')">Edit</button>` : '';
    const chk = (mgr && state.require_check_in && !p.dropped)
      ? `<button class="chk${p.checked_in ? ' on' : ''}" type="button" onclick="setCheckIn('${p.id}', ${!p.checked_in})">`
        + `<span class="box">${p.checked_in ? '&#10003;' : ''}</span>${p.checked_in ? 'Checked in' : 'Check in'}</button>`
      : '';
    return `<li class="${p.dropped ? 'dr' : ''}">${avatarImg(p)}${name}${hd}${seat}${drop}${selfEdit}<span class="sp"></span>${chk}</li>`;
  }).join('')) || '<li class="empty">No players match your search.</li>';
}

// Player modal — opened by tapping a name (organisers). Each action closes the
// modal and runs the existing flow.
let pdPlayerId = null;
function openPlayerDetails(playerId) {
  const p = state.players.find(x => x.id === playerId);
  if (!p) return;
  pdPlayerId = playerId;
  const meta = [atHandle(p.discord)];
  if (state.require_check_in && !p.dropped) meta.push(p.checked_in ? 'Checked in' : 'Not checked in');
  if (p.dropped) meta.push('Dropped');
  document.getElementById('pd-head').innerHTML = `${avatarImg(p)}
    <div><h3 id="pd-title">${escapeHtml(p.name)}</h3>
    <div class="pd-meta">${escapeHtml(meta.filter(Boolean).join(' · '))}</div></div>`;
  const prof = document.getElementById('pd-prof');
  prof.classList.toggle('hidden', !p.google_id);
  if (p.google_id) prof.href = `/players/${encodeURIComponent(p.google_id)}`;
  const acts = [`<button class="btn" type="button" onclick="pdRun('rename')">Edit display name</button>`];
  if (state.requires_decklists && !p.dropped) {
    if (!p.has_decklist) {
      acts.push(`<button class="btn" type="button" onclick="pdRun('decklist')">Add decklist</button>`);
    } else {
      const flagged = p.decklist_status === 'errors' || p.decklist_status === 'warnings';
      acts.push(`<button class="btn" type="button" onclick="pdRun('decklist')">${flagged ? 'View decklist — flagged' : 'View decklist'}</button>`);
    }
  }
  if (isDraftPreRound1() && !p.dropped) {
    const seatLabel = p.seat ? `Set seat (currently ${p.seat})` : 'Set seat';
    acts.push(`<button class="btn" type="button" onclick="pdRun('seat')">${seatLabel}</button>`);
  }
  if (state.tables_enabled && !p.dropped) {
    const label = p.fixed_table ? `Fixed seat: Table ${p.fixed_table}` : 'Fixed seat';
    acts.push(`<button class="btn" type="button" onclick="pdRun('fixed')">${label}</button>`);
  }
  document.getElementById('pd-actions').innerHTML = acts.join('');
  const [action, label] = !state.rounds.length ? ['remove', 'Remove from event']
                        : p.dropped ? ['undrop', 'Un-drop'] : ['drop', 'Drop'];
  const dropBtn = document.getElementById('pd-drop');
  dropBtn.textContent = label;
  dropBtn.onclick = () => pdRun(action);
  dropBtn.classList.remove('hidden');
  document.getElementById('player-details-modal').classList.remove('hidden');
}

function closePlayerDetails() {
  document.getElementById('player-details-modal').classList.add('hidden');
}

function pdRun(action) {
  const id = pdPlayerId;
  closePlayerDetails();
  const fns = { rename: renamePlayer, decklist: openPlayerDecklist, fixed: setFixedTable,
                seat: setSeat, remove: removePlayer, undrop: undropPlayer, drop: dropPlayer };
  if (fns[action]) fns[action](id);
}

async function renamePlayer(playerId) {
  const p = state.players.find(x => x.id === playerId);
  const current = p ? p.name : '';
  const name = await promptDialog('Name to show for this player on this event:', current,
                                  { okLabel: 'Save name' });
  if (name === null) return;                         // cancelled
  const trimmed = name.trim();
  if (!trimmed || trimmed === current) return;
  const headers = {'Content-Type':'application/json'};
  if (guestToken) headers['X-Guest-Token'] = guestToken;
  const res = await fetch(`/api/events/${EVENT_ID}/players/${encodeURIComponent(playerId)}/rename`, {
    method: 'POST', headers, body: JSON.stringify({ name: trimmed }),
  });
  if (res.ok) await init();
  else { const e = await res.json().catch(() => ({})); alertDialog(e.error || 'Failed to update name.'); }
}

async function setFixedTable(playerId) {
  const p = state.players.find(x => x.id === playerId);
  const current = p && p.fixed_table ? String(p.fixed_table) : '';
  const ans = await promptDialog('Fixed table number for this player (blank to clear):', current,
                                 { okLabel: 'Save', placeholder: 'Table number' });
  if (ans === null) return;                          // cancelled
  const trimmed = ans.trim();
  if (trimmed === current) return;
  const table = trimmed === '' ? null : parseInt(trimmed, 10);
  if (table !== null && (!Number.isInteger(table) || table < 1)) {
    alertDialog('Enter a table number, or leave blank to clear.'); return;
  }
  const res = await fetch(`/api/events/${EVENT_ID}/players/${encodeURIComponent(playerId)}/fixed-table`, {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ table }),
  });
  if (res.ok) await init();
  else { const e = await res.json().catch(() => ({})); alertDialog(e.error || 'Failed to set fixed table.'); }
}

async function setSeat(playerId) {
  const p = state.players.find(x => x.id === playerId);
  const current = p && p.seat ? String(p.seat) : '';
  const ans = await promptDialog('Seat number for this player (blank to clear):', current,
                                 { okLabel: 'Save', placeholder: 'Seat number' });
  if (ans === null) return;
  const trimmed = ans.trim();
  if (trimmed === current) return;
  const seat = trimmed === '' ? null : parseInt(trimmed, 10);
  if (seat !== null && (!Number.isInteger(seat) || seat < 1)) {
    alertDialog('Enter a seat number, or leave blank to clear.'); return;
  }
  const res = await fetch(`/api/events/${EVENT_ID}/players/${encodeURIComponent(playerId)}/seat`, {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ seat }),
  });
  if (res.ok) await init();
  else { const e = await res.json().catch(() => ({})); alertDialog(e.error || 'Failed to set seat.'); }
}

async function shuffleSeats() {
  const confirmed = await confirmDialog('Shuffle all seat assignments? This cannot be undone.');
  if (!confirmed) return;
  const res = await fetch(`/api/events/${EVENT_ID}/seats/shuffle`, { method: 'POST' });
  if (res.ok) await init();
  else { const e = await res.json().catch(() => ({})); alertDialog(e.error || 'Failed to shuffle seats.'); }
}

// Organiser edits a single match's table. Prompts, then sends; a duplicate table
// (409) prompts a confirm to override.
async function editMatchTable(roundIdx, matchIdx) {
  const m = state.rounds[roundIdx][matchIdx];
  const current = m && m.table ? String(m.table) : '';
  const ans = await promptDialog('Table number for this match (blank to clear):', current,
                                 { okLabel: 'Save', placeholder: 'Table number' });
  if (ans === null) return;                          // cancelled
  const trimmed = ans.trim();
  if (trimmed === current) return;
  const table = trimmed === '' ? null : parseInt(trimmed, 10);
  if (table !== null && (!Number.isInteger(table) || table < 1)) {
    alertDialog('Enter a table number, or leave blank to clear.'); return;
  }
  await sendMatchTable(roundIdx, matchIdx, table, false);
}

async function sendMatchTable(roundIdx, matchIdx, table, override) {
  const res = await fetch(`/api/events/${EVENT_ID}/rounds/${roundIdx + 1}/matches/${matchIdx}/table`, {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ table, override }),
  });
  if (res.ok) { await init(); return; }
  const err = await res.json().catch(() => ({}));
  if (res.status === 409 && err.error === 'duplicate') {
    if (await confirmDialog(`Table ${err.table} is already assigned to ${err.conflict}. Assign it anyway?`,
                            { okLabel: 'Assign anyway' }))
      await sendMatchTable(roundIdx, matchIdx, table, true);
    return;
  }
  alertDialog(err.error || 'Failed to set table.');
}

async function setCheckIn(playerId, value) {
  const res = await fetch(`/api/events/${EVENT_ID}/players/${encodeURIComponent(playerId)}/checkin`, {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ checked_in: value }),
  });
  if (res.ok) {
    const p = state.players.find(x => x.id === playerId);
    if (p) p.checked_in = value;
    render();
  } else { const e = await res.json().catch(() => ({})); alertDialog(e.error || 'Failed to update check-in.'); }
}

// ── Add-player typeahead (link an existing user, or add a new ghost) ──────────
let addPlayerGoogleId = null;   // set when an existing user is picked
let playerSearchTimer = null;
let playerMatches = [];

function onPlayerNameInput() {
  addPlayerGoogleId = null;     // typing means "new name" until a match is picked
  const q = document.getElementById('new-player-name').value.trim();
  clearTimeout(playerSearchTimer);
  if (q.length < 2) { hidePlayerSuggestions(); return; }
  playerSearchTimer = setTimeout(() => searchPlayers(q), 200);
}

async function searchPlayers(q) {
  const res = await fetch(`/api/events/${EVENT_ID}/player-search?q=${encodeURIComponent(q)}`);
  if (!res.ok) { hidePlayerSuggestions(); return; }
  playerMatches = await res.json();
  const ul = document.getElementById('player-suggestions');
  if (!playerMatches.length) { hidePlayerSuggestions(); return; }
  ul.innerHTML = playerMatches.map((m, i) => `
    <li data-i="${i}">
      <span class="ac-name">${escapeHtml(m.name)}</span>
      ${m.discord ? `<span class="ac-discord">${escapeHtml(m.discord)}</span>` : ''}
    </li>`).join('');
  // mousedown (not click) so the pick registers before the input's blur fires.
  ul.querySelectorAll('li').forEach(li => li.addEventListener('mousedown', ev => {
    ev.preventDefault();
    pickPlayer(playerMatches[+li.dataset.i]);
  }));
  ul.classList.remove('hidden');
}

function pickPlayer(m) {
  document.getElementById('new-player-name').value = m.name;
  addPlayerGoogleId = m.google_id;
  hidePlayerSuggestions();
}

function hidePlayerSuggestions() {
  document.getElementById('player-suggestions').classList.add('hidden');
}

async function addPlayer() {
  const input = document.getElementById('new-player-name');
  const name  = input.value.trim();
  if (!name) return;
  const body = { name };
  if (addPlayerGoogleId) body.google_id = addPlayerGoogleId;
  const res = await fetch(`/api/events/${EVENT_ID}/players`, {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify(body),
  });
  if (res.ok) {
    input.value = ''; addPlayerGoogleId = null; hidePlayerSuggestions();
    const d = await res.json().catch(() => ({}));
    if (d.waitlisted) alertDialog(`Event is full — ${d.name} was added to the waitlist.`);
    await init();
  }
  else { const e = await res.json().catch(() => ({})); alertDialog(e.error || 'Failed to add player.'); }
}

async function addSelf() {
  const res = await fetch(`/api/events/${EVENT_ID}/players`, {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ name: me.user.name, self: true }),
  });
  if (res.ok) {
    const d = await res.json().catch(() => ({}));
    if (d.waitlisted) alertDialog("Event is full — you've been added to the waitlist.");
    await init();
    if (!d.waitlisted) burstConfetti(document.querySelector('.banner-player') || document.querySelector('.mast h1'), "You're registered!");
  }
  else { const e = await res.json(); alertDialog(e.error || 'Failed to add yourself.'); }
}

async function removePlayer(playerId) {
  if (!await confirmDialog('Remove this player from the event?', { okLabel: 'Remove', danger: true })) return;
  const res = await fetch(`/api/events/${EVENT_ID}/players/${playerId}`, { method: 'DELETE' });
  if (res.ok) await init();
  else { const e = await res.json().catch(() => ({})); alertDialog(e.error || 'Failed to remove player.'); }
}

async function dropPlayer(playerId) {
  if (!await confirmDialog('Drop this player?', { okLabel: 'Drop player', danger: true })) return;
  const res = await fetch(`/api/events/${EVENT_ID}/players/${playerId}/drop`, { method: 'POST' });
  if (res.ok) await init();
}

async function undropPlayer(playerId) {
  const res = await fetch(`/api/events/${EVENT_ID}/players/${playerId}/undrop`, { method: 'POST' });
  if (res.ok) await init();
}

async function repairRound(roundNum) {
  if (!await confirmDialog(`Re-pair round ${roundNum} from the current active players? Any results entered in this round will be cleared.`,
                           { okLabel: 'Re-pair', danger: true })) return;
  const res = await fetch(`/api/events/${EVENT_ID}/rounds/${roundNum}/repair`, { method: 'POST' });
  if (res.ok) await init();
  else { const e = await res.json().catch(() => ({})); alertDialog(e.error || 'Failed to re-pair round.'); }
}

// ── Standings ──────────────────────────────────────────────────────────────────

function renderStandings() {
  const ladder = document.getElementById('standings-ladder');
  const swissDone = state.rounds.filter(r => !isBracketRound(r) && roundFinished(r)).length;
  document.getElementById('standings-after').textContent = swissDone ? `after R${swissDone}` : '';
  if (state.standings_hidden) {
    ladder.innerHTML = `<li class="rung empty">Standings haven't been posted yet — check back soon.</li>`;
    return;
  }
  const cut = state.structure === 'swiss_top_cut' ? (state.cut_size || state.planned_cut_size || 0) : 0;
  const pct = v => v == null ? '—' : (v * 100).toFixed(1);
  ladder.innerHTML = (state.standings || []).map((s, i) => `
    <li class="rung${i < cut ? ' top' : ''}${s.dropped ? ' out' : ''}">
      <span class="pos">${i + 1}</span>
      <span class="nm"><span>${playerNameHtml(s.id, s.name)}<small>OMW ${pct(s.omw)} · GW ${pct(s.gw)}</small></span>${s.dropped ? '<span class="pill dropped">Dropped</span>' : ''}</span>
      <span class="pts"><b>${s.points}</b><small>${s.wins ?? 0}-${s.losses ?? 0}-${s.draws ?? 0}</small></span>
    </li>${i === cut - 1 && state.standings.length > cut ? `<li class="cutline">Top ${cut} cut</li>` : ''}`).join('');
}

// ── Live board ─────────────────────────────────────────────────────────────────

function roundLabel(i) {
  const round = state.rounds[i];
  return isBracketRound(round) ? bracketRoundName(round.length) : `Round ${i + 1}`;
}

// Game wins for one seat of a reported match: the winner shows the higher count
// (stored 'a-b-d' scores may be from either player's side), the loser the lower.
function seatGames(m, id) {
  if (!m.winner_id) return '';
  const [a, b] = m.result.split('-').map(Number);
  return m.winner_id === id ? Math.max(a, b) : Math.min(a, b);
}

function tableHeading(m) {
  if (m.is_bye) return 'Bye';
  if (!m.table) return state.tables_enabled ? 'Table TBD' : 'Match';
  const lbl = (state.table_labels || {})[String(m.table)];
  return `Table ${m.table}${lbl ? ' · ' + lbl : ''}`;
}

// "Your match" card: a registered player's unreported match in the latest round.
function renderYourMatch() {
  const card = document.getElementById('yours');
  const i = state.rounds.length - 1;
  const mi = i < 0 ? -1 : state.rounds[i].findIndex(m => isMyMatch(m) && !m.winner_id && !isDrawResult(m.result));
  card.classList.toggle('hidden', mi < 0);
  if (mi < 0) return;
  const m = state.rounds[i][mi];
  const pts = id => (state.standings || []).find(s => s.id === id)?.points ?? 0;
  const p1 = pts(m.player1_id), p2 = pts(m.player2_id);
  const ctx = p1 === p2 ? `both on ${p1} pts` : `${p1} vs ${p2} pts`;
  const table = m.table ? `<b>${escapeHtml(tableHeading(m))}</b> · ` : '';
  document.getElementById('yours-body').innerHTML =
    `<div class="kicker">Your match · ${escapeHtml(roundLabel(i))}</div>` +
    `${escapeHtml(seededName(m.player1_id))}<span>vs</span>${escapeHtml(seededName(m.player2_id))}` +
    `<small>${table}${state.standings_hidden ? '' : ctx}<span id="yours-time"></span></small>`;
  const rep = document.getElementById('yours-report');
  rep.onclick = () => openResultModal(i, mi);
  // One yellow hero per view: an organiser who is also playing gets Release
  // pairings as the hero while pairings are held, so Report drops to plain.
  rep.classList.toggle('btn-hero', !(canManage() && pairingsHeld()));
  renderRoundTimer();   // refill the card's "left" text straight away
}

function renderMastCount() {
  const n = state.players.filter(p => !p.dropped).length;
  const verb = state.rounds.length ? 'playing' : 'registered';
  document.getElementById('mast-count').textContent =
    [`${n} ${verb}`, state.entry_cost].filter(Boolean).join(' · ');
}

const reportedCount = round =>
  round.filter(m => m.is_bye || m.winner_id || isDrawResult(m.result)).length;

document.getElementById('tabs').addEventListener('click', e => {
  const a = e.target.closest('a');
  if (!a) return;
  e.currentTarget.querySelectorAll('a').forEach(t => t.classList.toggle('on', t === a));
});

// Round rail: one stop per Swiss round (played or planned) plus the playoff.
function renderRail() {
  const rail = document.getElementById('rail');
  rail.classList.toggle('hidden', !state.rounds.length);
  document.querySelectorAll('#tabs [data-tab="live"], #tabs [data-tab="standings"]')
    .forEach(a => a.classList.toggle('hidden', !state.rounds.length));
  const tabs = document.getElementById('tabs');
  const shown = tabs.querySelectorAll('a:not(.hidden)');
  tabs.classList.toggle('hidden', shown.length < 2);
  if (shown.length && !tabs.querySelector('a.on:not(.hidden)')) {
    tabs.querySelectorAll('a').forEach(a => a.classList.remove('on'));
    shown[0].classList.add('on');
  }
  if (!state.rounds.length) return;
  const swiss = state.rounds.filter(r => !isBracketRound(r)).length;
  const planned = Math.max(state.num_rounds || 0, swiss);
  const stops = [];
  state.rounds.forEach((r, i) => {
    const done = roundFinished(r);
    const reported = reportedCount(r);
    stops.push(done ? { cls: 'done', label: roundLabel(i), b: 'Done' }
                    : { cls: 'now', label: roundLabel(i), b: `Live · ${reported}/${r.length}` });
  });
  for (let n = swiss + 1; n <= planned; n++)
    stops.push({ cls: 'later', label: `Round ${n}`, b: n === swiss + 1 ? 'Next' : `After R${n - 1}` });
  const cut = state.structure === 'swiss_top_cut' && state.planned_cut_size;
  if (cut && !state.rounds.some(isBracketRound))
    stops.push({ cls: 'later', label: `Top ${cut}`, b: `After R${planned}` });
  rail.style.gridTemplateColumns = `repeat(${stops.length}, 1fr)`;
  rail.innerHTML = stops.map(s =>
    `<a class="stop ${s.cls}" href="#rounds"><span class="label">${escapeHtml(s.label)}</span><b>${s.b}</b></a>`).join('');
}

// Live board: the latest round as display-only tiles, beside the standings.
// One player's line on a tile / the match modal: name, games, bold if they won.
function seatRow(m, id) {
  const cls = m.winner_id ? (m.winner_id === id ? ' w' : ' l') : '';
  return `<div class="seat${cls}"><span class="n">${escapeHtml(seededName(id))}</span><span class="g">${seatGames(m, id)}</span></div>`;
}

const pairingsHeld = () =>
  state.rounds.length && state.delay_pairings && state.pairings_released === false;

function renderBoard() {
  const mgr = canManage();
  document.getElementById('live').classList.toggle('hidden', !state.rounds.length);
  // Pair next round / cut sit in the racts row once there's a board, else in the
  // Rounds heading (so "Pair round 1" is reachable before any round exists).
  const pairCtl = document.querySelector('.round-actions-head');
  const racts = document.getElementById('racts');
  racts.classList.toggle('hidden', !mgr);
  if (!state.rounds.length) { document.querySelector('#rounds .section-head').appendChild(pairCtl); return; }
  const i = state.rounds.length - 1, round = state.rounds[i];
  if (mgr) {
    racts.innerHTML =
      (pairingsHeld() ? `<button class="btn btn-hero" onclick="releaseDelivery('pairings')">Release pairings</button>` : '') +
      (isBracketRound(round) ? '' :
        `<button class="link" onclick="openEditModal(${i})">Edit pairings</button>` +
        `<button class="link" onclick="repairRound(${i + 1})">Re-pair</button>`) +
      `<a class="link" href="/events/${EVENT_ID}/rounds/${i + 1}/pairings/print" target="_blank" rel="noopener">Print &rarr;</a>`;
    racts.appendChild(pairCtl);
  }
  const reported = reportedCount(round);
  document.getElementById('board-title').innerHTML =
    `${escapeHtml(roundLabel(i))}<small>${reported} of ${round.length} reported</small>`;
  document.getElementById('tiles').innerHTML = round.map((m, mi) => {
    const mine = isMyMatch(m);
    const done = m.winner_id || isDrawResult(m.result);
    const btn = mgr && !m.is_bye;   // managers tap a tile to enter / edit; byes stay inert
    const status = isDrawResult(m.result) ? 'Draw' : 'Reported';
    const foot = m.is_bye ? '<span>Free win</span>'
      : btn ? (done ? `<span>${status} · Edit →</span>` : '<span class="go">Enter result →</span>')
      : done ? `<span>${status}</span>`
      : '<span>Playing</span>';
    const tag = btn ? 'button' : 'div';
    const act = btn ? ` type="button" onclick="${done ? 'openMatchModal' : 'openResultModal'}(${i}, ${mi})"` : '';
    return `<${tag}${act} class="tile${mine ? ' mine' : ''}${m.is_bye ? ' bye' : ''}">
      <div class="tile-top">${escapeHtml(tableHeading(m))}</div>
      ${seatRow(m, m.player1_id)}
      ${m.is_bye ? '<div class="seat"><span class="n muted">No opponent</span></div>' : seatRow(m, m.player2_id)}
      <div class="tile-foot${done || m.is_bye ? ' ok' : ''}">${foot}${mine ? '<span>You</span>' : ''}</div>
    </${tag}>`;
  }).join('');
}

// ── Confirmation modal ─────────────────────────────────────────────────────────

// Drop-in replacement for window.confirm() that returns a Promise<boolean>.
// Native confirm() can be permanently suppressed by the browser after repeated
// dialogs (the "don't allow more dialogs" checkbox), which would silently cancel
// these actions; this in-page modal always works. Message keeps line breaks.
let pendingConfirm = null;
function confirmDialog(message, { okLabel = 'Confirm', danger = false } = {}) {
  // If a prior confirm is somehow still open, resolve it false first.
  if (pendingConfirm) resolveConfirm(false);
  return new Promise(resolve => {
    pendingConfirm = resolve;
    document.getElementById('confirm-modal-msg').textContent = message;
    const ok = document.getElementById('confirm-modal-ok');
    ok.textContent = okLabel;
    ok.className = 'btn' + (danger ? ' btn-danger' : '');
    document.getElementById('confirm-modal').classList.remove('hidden');
  });
}
function resolveConfirm(value) {
  document.getElementById('confirm-modal').classList.add('hidden');
  const resolve = pendingConfirm;
  pendingConfirm = null;
  if (resolve) resolve(value);
}

// Drop-in replacement for window.alert(): an in-page notice that can't be
// suppressed like native dialogs. Reuses the confirm modal with just an OK button.
function alertDialog(message, { okLabel = 'OK' } = {}) {
  document.getElementById('confirm-modal-cancel').style.display = 'none';
  return confirmDialog(message, { okLabel }).finally(() => {
    document.getElementById('confirm-modal-cancel').style.display = '';
  });
}

// Drop-in replacement for window.prompt(): Promise<string|null> (null = cancel).
// Like confirm(), native prompt() can be suppressed by the browser, so this uses
// an in-page input. The field is pre-selected for quick edit or copy.
let pendingPrompt = null;
function promptDialog(message, defaultValue = '', { okLabel = 'OK', placeholder = '' } = {}) {
  if (pendingPrompt) resolvePrompt(null);
  return new Promise(resolve => {
    pendingPrompt = resolve;
    document.getElementById('prompt-modal-msg').textContent = message;
    const input = document.getElementById('prompt-modal-input');
    input.value = defaultValue == null ? '' : defaultValue;
    input.placeholder = placeholder;
    document.getElementById('prompt-modal-ok').textContent = okLabel;
    document.getElementById('prompt-modal').classList.remove('hidden');
    setTimeout(() => { input.focus(); input.select(); }, 0);
  });
}
function resolvePrompt(value) {
  document.getElementById('prompt-modal').classList.add('hidden');
  const resolve = pendingPrompt;
  pendingPrompt = null;
  if (resolve) resolve(value);
}
function resolvePromptOk() {
  resolvePrompt(document.getElementById('prompt-modal-input').value);
}

// ── Match modal (organiser: a reported match) ──────────────────────────────────

function openMatchModal(ri, mi) {
  const m = state.rounds[ri][mi];
  document.getElementById('mm-kicker').textContent = roundLabel(ri);
  document.getElementById('mm-table').textContent = tableHeading(m);
  document.getElementById('mm-res').innerHTML = seatRow(m, m.player1_id) + seatRow(m, m.player2_id);
  const run = fn => () => { closeMatchModal(); fn(); };
  const tbl = document.getElementById('mm-change-table');
  tbl.classList.toggle('hidden', !state.tables_enabled);
  tbl.onclick = run(() => editMatchTable(ri, mi));
  document.getElementById('mm-edit').onclick = run(() => openResultModal(ri, mi, true));
  document.getElementById('mm-delete').onclick = run(() => deleteResult(ri, mi));
  document.getElementById('match-modal').classList.remove('hidden');
}

function closeMatchModal() {
  document.getElementById('match-modal').classList.add('hidden');
}

// ── Result modal ───────────────────────────────────────────────────────────────

function openResultModal(roundIdx, matchIdx, isEdit = false) {
  const match = state.rounds[roundIdx][matchIdx];
  pendingResult = { roundIdx, matchIdx, match, isEdit };

  const p1 = playerName(match.player1_id);
  const p2 = playerName(match.player2_id);
  const s1 = escapeHtml(p1.split(' ')[0]);
  const s2 = escapeHtml(p2.split(' ')[0]);

  document.getElementById('rm-p1-name').textContent  = p1;
  document.getElementById('rm-p2-name').textContent  = p2;

  // Update modal title for edits
  document.querySelector('#result-modal h2').textContent =
    `${tableHeading(match)} · ${isEdit ? 'Edit result' : 'Enter result'}`;

  const bo = (state.best_of || 3);
  const outcomes = bo === 1
    ? [
        { score: '1-0',   display: '1–0',     cls: 'p1-wins', label: `${s1} wins` },
        { score: '0-1',   display: '1–0',     cls: 'p2-wins', label: `${s2} wins` },
      ]
    : [
        { score: '2-0',   display: '2–0',     cls: 'p1-wins', label: `${s1} wins` },
        { score: '0-2',   display: '2–0',     cls: 'p2-wins', label: `${s2} wins` },
        { score: '2-1',   display: '2–1',     cls: 'p1-wins', label: `${s1} wins` },
        { score: '1-2',   display: '2–1',     cls: 'p2-wins', label: `${s2} wins` },
        { score: '1-0-1', display: '1–0–1', cls: 'p1-wins', label: `${s1} wins` },
        { score: '0-1-1', display: '1–0–1', cls: 'p2-wins', label: `${s2} wins` },
      ];

  // The plain "Draw 1–1" (an unintentional draw) is always available. Advanced
  // events also offer "0-0-3 Intentional draw", hidden when those are frowned.
  let drawBtns = `
      <button class="result-btn draw" onclick="selectResult('1-1')">
        <span class="score">1–1</span>
        <span class="label">Draw</span>
      </button>`;
  if (state.advanced && !state.intentional_draws_frowned && bo !== 1) {
    drawBtns += `
      <button class="result-btn draw" onclick="selectResult('0-0-3')">
        <span class="score">0–0–3</span>
        <span class="label">Intentional draw</span>
      </button>`;
  }
  document.getElementById('result-grid').innerHTML =
    outcomes.map(o => `
      <button class="result-btn ${o.cls}" onclick="selectResult('${o.score}')">
        <span class="score">${o.display}</span>
        <span class="label">${o.label}</span>
      </button>
    `).join('') + drawBtns;

  showResultStep('select');   // start on the score buttons (modal may be reused)
  document.getElementById('result-modal').classList.remove('hidden');
}

// Toggle the result modal between picking a score and confirming it. The confirm
// step lives in the modal (not a native confirm(), which the browser can suppress
// after repeated dialogs — that left players with only a Cancel button).
function showResultStep(step) {
  const selecting = step === 'select';
  document.getElementById('result-grid').classList.toggle('hidden', !selecting);
  document.getElementById('result-confirm-msg').classList.toggle('hidden', selecting);
  document.getElementById('result-submit-btn').classList.toggle('hidden', selecting);
  document.getElementById('result-back-btn').classList.toggle('hidden', selecting);
}

function backToResultGrid() { showResultStep('select'); }

function closeResultModal() {
  document.getElementById('result-modal').classList.add('hidden');
  pendingResult = null;
}

function selectResult(score) {
  if (!pendingResult) return;
  const { roundIdx, matchIdx, match, isEdit } = pendingResult;
  let winner_id, result;
  if (score === '1-1') {
    winner_id = null; result = 'draw';
  } else if (score === '0-0-3') {
    winner_id = null; result = '0-0-3';
  } else {
    const [w, l] = score.split('-').map(Number);
    winner_id = w > l ? match.player1_id : match.player2_id;
    result = score;
  }

  // Stash the resolved result and move to the in-modal confirm step — results
  // feed standings and pairings, so we confirm before saving.
  pendingResult.winner_id = winner_id;
  pendingResult.result = result;
  const scoreParts = score.split('-').map(Number);
  const d = scoreParts[2];
  const displayScore = d != null
    ? `${Math.max(scoreParts[0], scoreParts[1])}–${Math.min(scoreParts[0], scoreParts[1])}–${d}`
    : `${Math.max(...scoreParts)}–${Math.min(...scoreParts)}`;
  const summary = result === 'draw' ? 'a draw (1–1)'
    : result === '0-0-3' ? 'an intentional draw (0–0–3)'
    : `${playerName(winner_id)} wins ${displayScore}`;
  document.getElementById('result-confirm-msg').textContent =
    `${isEdit ? 'Update this result to' : 'Submit this result:'} ${summary}?`;
  showResultStep('confirm');
}

function submitResult() {
  if (!pendingResult || !pendingResult.result) return;
  const { roundIdx, matchIdx, isEdit, winner_id, result } = pendingResult;
  const url    = isEdit
    ? `/api/events/${EVENT_ID}/rounds/${roundIdx + 1}/results/${matchIdx}`
    : `/api/events/${EVENT_ID}/rounds/${roundIdx + 1}/results`;
  const method = isEdit ? 'PUT' : 'POST';
  const body   = isEdit
    ? { winner_id, result }
    : { match_index: matchIdx, winner_id, result };
  // Guests authorize their own report with their self-report token.
  if (guestToken) body.guest_token = guestToken;

  fetch(url, {
    method, headers: {'Content-Type':'application/json'},
    body: JSON.stringify(body),
  }).then(r => {
    if (r.ok) { closeResultModal(); init(); }
    else alertDialog('Failed to save result.');
  });
}

function deleteResult(roundIdx, matchIdx) {
  confirmDialog('Delete this result? The match will need to be re-reported.',
      { okLabel: 'Delete result', danger: true }).then(ok => {
    if (!ok) return;
    fetch(`/api/events/${EVENT_ID}/rounds/${roundIdx + 1}/results/${matchIdx}`,
      { method: 'DELETE' })
      .then(r => { if (r.ok) init(); else alertDialog('Failed to delete result.'); });
  });
}

// ── Edit pairings modal ────────────────────────────────────────────────────────

// Working state for the edit-pairings modal: one {p1, p2} per row, where each
// value is '' (unset), '__bye__', or a player id.
let editRows = [];

function openEditModal(roundIdx) {
  editingRound = roundIdx;
  document.getElementById('edit-modal-title').textContent = `Edit round ${roundIdx + 1} pairings`;
  editRows = state.rounds[roundIdx].map(m => ({
    p1: m.player1_id,
    p2: m.is_bye ? '__bye__' : m.player2_id,
    // Already has a result — shown but frozen; the server preserves it regardless.
    locked: !m.is_bye && (!!m.winner_id || isDrawResult(m.result)),
  }));
  renderEditRows();
  document.getElementById('edit-modal').classList.remove('hidden');
}

// The real players who were in the round being edited (the set we must re-home).
function editOriginalPlayers() {
  const s = new Set();
  for (const m of state.rounds[editingRound])
    for (const pid of [m.player1_id, m.player2_id])
      if (pid && pid !== '__bye__') s.add(pid);
  return s;
}

function editAssignedPlayers() {
  const s = new Set();
  for (const r of editRows)
    for (const v of [r.p1, r.p2])
      if (v && v !== '__bye__') s.add(v);
  return s;
}

function renderEditRows() {
  const active = state.players.filter(p => !p.dropped);
  const opts = (sel) =>
    `<option value=""${sel === '' ? ' selected' : ''}>— Select —</option>` +
    `<option value="__bye__"${sel === '__bye__' ? ' selected' : ''}>— Bye —</option>` +
    active.map(p => `<option value="${escapeHtml(p.id)}"${p.id === sel ? ' selected' : ''}>${escapeHtml(p.name)}</option>`).join('');
  document.getElementById('edit-pairings-form').innerHTML = editRows.map((r, i) => r.locked ? `
      <div class="pairing-row pairing-row-locked">
        <select disabled>${opts(r.p1)}</select>
        <span class="vs-label">vs</span>
        <select disabled>${opts(r.p2)}</select>
        <span class="row-remove" title="Already has a result — can't be re-paired">Locked</span>
      </div>` : `
      <div class="pairing-row">
        <select onchange="onEditRowChange(${i}, 'p1', this.value)">${opts(r.p1)}</select>
        <span class="vs-label">vs</span>
        <select onchange="onEditRowChange(${i}, 'p2', this.value)">${opts(r.p2)}</select>
        <button type="button" class="btn btn-sm row-remove" title="Remove this pairing"
                onclick="removeEditRow(${i})">Remove</button>
      </div>`).join('');
  editNote(buildEditedPairings().note);   // live: self-pairing, dupes, still-to-assign, …
}

// Drop fully-blank rows and — if anyone's been freed up (e.g. by a bye) — add a
// fresh empty Player-vs-Player row to re-home them.
function reconcileEditRows() {
  editRows = editRows.filter(r => !(r.p1 === '' && r.p2 === ''));
  const missing = [...editOriginalPlayers()].filter(id => !editAssignedPlayers().has(id));
  if (missing.length) editRows.push({ p1: '', p2: '' });
  renderEditRows();
}

function onEditRowChange(i, side, val) {
  editRows[i][side] = val;
  reconcileEditRows();
}

// Remove a pairing row; its players return to "still to assign" to be re-homed.
function removeEditRow(i) {
  editRows.splice(i, 1);
  reconcileEditRows();
}

// Add a blank row for pairing in a late-arriving player not yet in this round.
function addEditRow() {
  editRows.push({ p1: '', p2: '', locked: false });
  renderEditRows();
}

function closeEditModal() {
  document.getElementById('edit-modal').classList.add('hidden');
  editingRound = null;
  editRows = [];
}

// Show an edit-pairings validation message inline, matching the live
// "Still to assign: …" note (instead of a browser alert).
function editNote(msg) {
  document.getElementById('edit-pairings-note').textContent = msg;
}

// Validate the current rows and build the pairings payload. Returns { payload,
// note }: note is '' when the rows are valid and complete, else the message to
// show — the same checks run live (renderEditRows) and on save.
function buildEditedPairings() {
  const payload = [];
  const seen = new Set();
  for (const r of editRows) {
    if (r.locked) {
      payload.push({ player1_id: r.p1, player2_id: r.p2, winner_id: null, result: null, is_bye: false });
      seen.add(r.p1); seen.add(r.p2);
      continue;
    }
    let { p1, p2 } = r;
    if (p1 === '' && p2 === '') continue;        // ignore leftover blank rows
    const isBye = p1 === '__bye__' || p2 === '__bye__';
    if (isBye && p1 === '__bye__' && p2 === '__bye__')
      return { note: 'A bye must include a player.' };
    if (!isBye && (p1 === '' || p2 === ''))
      return { note: `${playerName(p1 || p2)} needs an opponent or a bye.` };
    // Normalise so the bye recipient is always player1 (swiss.py convention:
    // the recipient is the winner of a 2-0-0).
    if (p1 === '__bye__') { [p1, p2] = [p2, p1]; }
    if (!isBye && p1 === p2)
      return { note: `${playerName(p1)} cannot be paired against themself.` };
    for (const pid of [p1, p2]) {
      if (pid === '__bye__') continue;
      if (seen.has(pid))
        return { note: `${playerName(pid)} is assigned to more than one match.` };
      seen.add(pid);
    }
    payload.push({
      player1_id: p1,
      player2_id: p2,
      winner_id: isBye ? p1 : null,
      result:    isBye ? '2-0-0' : null,
      is_bye:    isBye,
    });
  }
  // Everyone in this round must still be assigned (to a match or a bye).
  const missing = [...editOriginalPlayers()].filter(pid => !seen.has(pid));
  if (missing.length)
    return { note: `Still to assign: ${missing.map(playerName).join(', ')}` };
  return { note: '', payload };
}

async function saveEditedPairings() {
  const { note, payload } = buildEditedPairings();
  if (note) { editNote(note); return; }

  const res = await fetch(`/api/events/${EVENT_ID}/rounds/${editingRound + 1}/pairings`, {
    method: 'PUT', headers: {'Content-Type':'application/json'},
    body: JSON.stringify(payload),
  });
  if (res.ok) {
    const { rematches = [] } = await res.json();
    closeEditModal(); await init();
    if (rematches.length)
      await alertDialog(`Saved. Heads up — these players have already met: ${rematches.join('; ')}.`);
  } else { const e = await res.json(); editNote(e.error || 'Save failed.'); }
}

init();
