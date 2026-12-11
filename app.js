/* ===== helpers ===== */
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const api = (url, method = 'GET', body) =>
  fetch(url, {method, headers: {'Content-Type': 'application/json'}, body: body && JSON.stringify(body)}).then(r => r.json());
const pad = n => String(n).padStart(2, '0');
const todayISO = () => { const d = new Date(); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; };
const fmtDate = iso => new Date(iso + 'T00:00').toLocaleDateString('en-GB', {weekday: 'short', day: 'numeric', month: 'short'});
const dueText = d => d < 0 ? `${-d}d overdue` : d === 0 ? 'Due today' : d === 1 ? 'Due tomorrow' : `Due in ${d} days`;
const toast = msg => { const t = $('toast'); t.textContent = msg; t.classList.add('show'); setTimeout(() => t.classList.remove('show'), 2600); };

let D = null, filter = 'All', calDate = new Date();
const notified = new Set();

/* ===== data + render ===== */
async function refresh() {
  D = await api('/api/dashboard');
  $('hpd').value = D.hours_per_day;
  $('navcount').textContent = D.ranked.length || '';
  renderToday(); renderTasks(); renderBoard(); renderCalendar(); renderInsights(); renderFocusSelect();
  fireNotifications();
}

function taskTags(t) {
  return `<span class="pill ${t.priority}">${t.priority}</span><span class="pill type">${esc(t.type)}</span>` +
         (t.subject ? `<span class="pill subj">${esc(t.subject)}</span>` : '');
}

function renderToday() {
  const h = new Date().getHours(), greet = h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening';
  const top = D.ranked[0], plan = D.schedule.days.find(d => d.date === todayISO());
  const i = D.insights, w = i.workload;
  const col = {Light: 'var(--lo)', Balanced: 'var(--lo)', Heavy: 'var(--md)', Overloaded: 'var(--hi)'}[w.level];
  $('view-today').innerHTML = `
    <h1>${greet} 👋</h1>
    <p class="sub">${new Date().toLocaleDateString('en-GB', {weekday: 'long', day: 'numeric', month: 'long', year: 'numeric'})}</p>
    ${D.reminders.map(r => `<div class="alert ${r.level}">🔔 ${esc(r.text)}</div>`).join('')}
    <div class="stats">
      <div class="card stat"><b>${D.stats.pending}</b><span>Pending tasks</span></div>
      <div class="card stat"><b>${D.stats.high}</b><span>High priority</span></div>
      <div class="card stat"><b>${plan ? plan.total : 0}h</b><span>Planned today</span></div>
      <div class="card stat"><b>${i.focus_today}m</b><span>Focused today</span></div>
      <div class="card stat"><b>🔥 ${i.streak}</b><span>Day streak</span></div>
    </div>
    <div class="cols">
      <div style="display:flex;flex-direction:column;gap:16px">
        ${top ? `<div class="card focusnow"><small style="color:var(--mut)">🎯 FOCUS NOW · Priority Agent's #1 pick</small>
            <h3>${esc(top.title)}</h3>
            <div class="meta" style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">${taskTags(top)}
              <span style="color:var(--mut)">${dueText(top.days_left)} · ${top.hours}h · score ${top.score}</span></div>
            <p style="color:var(--mut);margin:8px 0 0">Why: ${esc(top.reason)}</p>
            <div class="row"><button class="primary" onclick="startFocusFor(${top.id})">▶ Start focus</button>
              <button class="ghost" onclick="setStatus(${top.id},'done')">✓ Mark done</button></div></div>`
          : `<div class="card empty">🎉 Nothing pending. Click <b>＋ New task</b> or <b>Load sample data</b>.</div>`}
        <div class="card"><h2>📅 Today's plan <small style="color:var(--mut);font-weight:400">Planner Agent</small></h2>
          ${plan ? plan.blocks.map(b => `<div class="block ${b.priority}"><span>${esc(b.title)}</span>
              <span><b>${b.hours}h</b> <button class="icon" title="Focus" onclick="startFocusFor(${b.task_id})">▶</button></span></div>`).join('')
            : '<div class="empty" style="padding:10px">No study blocks today.</div>'}
          ${D.schedule.warnings.map(x => `<div class="alert warning">⚠️ ${esc(x)}</div>`).join('')}
        </div>
      </div>
      <div style="display:flex;flex-direction:column;gap:16px">
        <div class="card"><h2>🧠 Workload <small style="color:var(--mut);font-weight:400">Insight Agent</small></h2>
          <b style="color:${col};font-size:22px">${w.level}</b>
          <div class="meter"><div style="width:${Math.min(100, w.ratio * 100)}%;background:${col}"></div></div>
          <small style="color:var(--mut)">Need ~${w.required_hpd}h/day · plan ${D.hours_per_day}h/day</small></div>
        <div class="card"><h2>💡 Advice</h2><ul class="advice">${i.advice.map(a => `<li>${esc(a)}</li>`).join('')}</ul></div>
      </div>
    </div>`;
}

function renderTasks() {
  const q = $('search').value.toLowerCase().trim();
  const list = D.ranked.filter(t => (filter === 'All' || t.priority === filter) &&
    (!q || (t.title + ' ' + t.subject + ' ' + t.type).toLowerCase().includes(q)));
  $('tasklist').innerHTML = list.length ? list.map(t => `
    <div class="task">
      <div class="score ${t.priority}">${t.score}</div>
      <div class="body"><b>${t.rank}. ${esc(t.title)}</b>
        <div class="meta">${taskTags(t)}<span>${fmtDate(t.deadline)} · ${dueText(t.days_left)} · ${t.hours}h · ${esc(t.reason)}</span></div></div>
      <button class="icon" title="Start focus" onclick="startFocusFor(${t.id})">▶</button>
      <button class="icon" title="Mark done" onclick="setStatus(${t.id},'done')">✓</button>
      <button class="icon" title="Delete" onclick="del(${t.id})">✕</button>
    </div>`).join('') : '<div class="empty">No tasks match. Add one or load sample data.</div>';
}

function renderBoard() {
  const cols = [['todo', '📝 To do', D.ranked.filter(t => t.status !== 'doing')],
                ['doing', '🚧 In progress', D.ranked.filter(t => t.status === 'doing')],
                ['done', '✅ Done', D.done_tasks]];
  $('boardcols').innerHTML = cols.map(([key, title, items]) => `
    <div class="col" data-col="${key}"><h3>${title}<span>${items.length}</span></h3>
      ${items.map(t => `<div class="kcard ${key === 'done' ? 'isdone' : ''}" draggable="true" data-id="${t.id}">
        <b>${esc(t.title)}</b>
        ${key === 'done' ? `<span class="pill Done">Done</span>` : taskTags(t)}
        <div class="meta">${key === 'done' ? 'Completed ' + (t.done_at ? fmtDate(t.done_at) : '') : dueText(t.days_left) + ' · ' + t.hours + 'h'}</div></div>`).join('')}
    </div>`).join('');
  document.querySelectorAll('.kcard').forEach(c => {
    c.ondragstart = e => { e.dataTransfer.setData('text/plain', c.dataset.id); c.classList.add('dragging'); };
    c.ondragend = () => c.classList.remove('dragging');
  });
  document.querySelectorAll('.col').forEach(col => {
    col.ondragover = e => { e.preventDefault(); col.classList.add('over'); };
    col.ondragleave = () => col.classList.remove('over');
    col.ondrop = e => { e.preventDefault(); col.classList.remove('over');
      setStatus(+e.dataTransfer.getData('text/plain'), col.dataset.col); };
  });
}

function renderCalendar() {
  const y = calDate.getFullYear(), m = calDate.getMonth();
  $('calTitle').textContent = calDate.toLocaleDateString('en-GB', {month: 'long', year: 'numeric'});
  const offset = (new Date(y, m, 1).getDay() + 6) % 7, days = new Date(y, m + 1, 0).getDate();
  const by = {};
  [...D.ranked, ...D.done_tasks.map(t => ({...t, priority: 'Done'}))].forEach(t => (by[t.deadline] = by[t.deadline] || []).push(t));
  let html = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map(d => `<div class="dow">${d}</div>`).join('');
  html += '<div class="cell empty"></div>'.repeat(offset);
  for (let d = 1; d <= days; d++) {
    const iso = `${y}-${pad(m + 1)}-${pad(d)}`, items = by[iso] || [];
    html += `<div class="cell ${iso === todayISO() ? 'today' : ''}"><span class="dn">${d}</span>` +
      items.slice(0, 3).map(t => `<div class="cchip ${t.priority}" title="${esc(t.title)}">${esc(t.title)}</div>`).join('') +
      (items.length > 3 ? `<div class="more">+${items.length - 3} more</div>` : '') + '</div>';
  }
  $('calgrid').innerHTML = html;
}

function renderInsights() {
  const i = D.insights, w = i.workload;
  const maxS = Math.max(1, ...i.by_subject.map(s => s.hours));
  const scale = Math.max(D.hours_per_day, ...i.load.map(l => l.hours), 1);
  const col = {Light: 'var(--lo)', Balanced: 'var(--lo)', Heavy: 'var(--md)', Overloaded: 'var(--hi)'}[w.level];
  $('insightsbody').innerHTML = `<div class="igrid">
    <div class="card"><h2>✅ Progress</h2><div class="donutwrap">
      <div class="donut" style="--p:${i.completion_rate}"><span>${i.completion_rate}%</span></div>
      <div>${i.done_count} done · ${i.pending_count} pending<br>🔥 ${i.streak}-day streak<br>
      ⏱️ ${i.focus_today} min today · ${i.focus_total} min total</div></div></div>
    <div class="card"><h2>🧠 Workload meter</h2><b style="color:${col};font-size:24px">${w.level}</b>
      <div class="meter"><div style="width:${Math.min(100, w.ratio * 100)}%;background:${col}"></div></div>
      <small style="color:var(--mut)">To meet every deadline you need ~${w.required_hpd}h/day. You planned ${D.hours_per_day}h/day.</small></div>
    <div class="card"><h2>📚 Pending hours by subject</h2>
      ${i.by_subject.length ? i.by_subject.map(s => `<div class="barrow"><span>${esc(s.subject)}</span>
        <div class="hbar"><div style="width:${s.hours / maxS * 100}%"></div></div><b>${s.hours}h</b></div>`).join('') : '<div class="empty">No data yet.</div>'}</div>
    <div class="card"><h2>📆 Next 7 days (planned hours)</h2><div class="vbars">
      ${i.load.map(l => `<div class="vcol">${l.hours}h<div class="vbar" style="height:${l.hours / scale * 100}%"></div>${l.label}</div>`).join('')}</div></div>
    <div class="card" style="grid-column:1/-1"><h2>💡 Advice from the Insight Agent</h2>
      <ul class="advice">${i.advice.map(a => `<li>${esc(a)}</li>`).join('')}</ul></div></div>`;
}

/* ===== actions ===== */
async function setStatus(id, status) {
  await api(`/api/tasks/${id}/status`, 'POST', {status});
  if (status === 'done') toast('🎉 Done! Schedule re-planned.');
  refresh();
}
async function del(id) { await api(`/api/tasks/${id}`, 'DELETE'); refresh(); }

/* ===== navigation ===== */
function show(view) {
  document.querySelectorAll('.view').forEach(v => v.classList.toggle('active', v.id === 'view-' + view));
  document.querySelectorAll('#nav button').forEach(b => b.classList.toggle('active', b.dataset.view === view));
  localStorage.setItem('view', view);
}
document.querySelectorAll('#nav button').forEach(b => b.onclick = () => show(b.dataset.view));

$('search').oninput = () => D && renderTasks();
document.querySelectorAll('#filters button').forEach(b => b.onclick = () => {
  filter = b.dataset.f;
  document.querySelectorAll('#filters button').forEach(x => x.classList.toggle('active', x === b));
  renderTasks();
});
$('calprev').onclick = () => { calDate = new Date(calDate.getFullYear(), calDate.getMonth() - 1, 1); renderCalendar(); };
$('calnext').onclick = () => { calDate = new Date(calDate.getFullYear(), calDate.getMonth() + 1, 1); renderCalendar(); };
$('caltoday').onclick = () => { calDate = new Date(); renderCalendar(); };

/* ===== add-task modal ===== */
function openModal() {
  const t = new Date(); t.setDate(t.getDate() + 3);
  $('f-deadline').value = `${t.getFullYear()}-${pad(t.getMonth() + 1)}-${pad(t.getDate())}`;
  $('modal').classList.add('open'); $('f-title').focus();
}
const closeModal = () => $('modal').classList.remove('open');
$('newtask').onclick = openModal; $('modalcancel').onclick = closeModal;
$('modal').onclick = e => { if (e.target === $('modal')) closeModal(); };
$('addtask').onclick = async () => {
  const title = $('f-title').value.trim(), deadline = $('f-deadline').value;
  if (!title || !deadline) { toast('Please enter a task name and a deadline.'); return; }
  await api('/api/tasks', 'POST', {title, subject: $('f-subject').value, type: $('f-type').value, deadline,
    hours: $('f-hours').value, importance: $('f-importance').value, difficulty: $('f-difficulty').value});
  ['f-title', 'f-subject'].forEach(i => $(i).value = '');
  closeModal(); toast('✅ Task added and ranked.'); refresh();
};

/* ===== sidebar settings ===== */
$('hpd').onchange = async () => { await api('/api/settings', 'POST', {hours_per_day: $('hpd').value}); refresh(); };
$('seed').onclick = async () => { await api('/api/seed', 'POST'); toast('✨ Sample data loaded'); refresh(); };
$('clear').onclick = async () => { if (confirm('Delete ALL tasks?')) { await api('/api/clear', 'POST'); refresh(); } };
function applyTheme(t) { document.documentElement.dataset.theme = t; localStorage.setItem('theme', t);
  $('theme').textContent = t === 'dark' ? '☀️ Light mode' : '🌙 Dark mode'; }
$('theme').onclick = () => applyTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark');
applyTheme(document.documentElement.dataset.theme);

/* ===== browser notifications (Reminder Agent output) ===== */
$('notif').onclick = async () => {
  if (!('Notification' in window)) return toast('Notifications are not supported in this browser.');
  const p = await Notification.requestPermission();
  toast(p === 'granted' ? '🔔 Alerts enabled' : 'Alerts blocked in browser settings');
  if (p === 'granted') fireNotifications();
};
function fireNotifications() {
  if (!('Notification' in window) || Notification.permission !== 'granted') return;
  D.reminders.forEach(r => { if (!notified.has(r.text)) { notified.add(r.text); new Notification('Academic Copilot', {body: r.text}); } });
}

/* ===== focus timer (Pomodoro) ===== */
let fMode = 'work', fLeft = 25 * 60, fTotal = 25 * 60, fEnd = 0, fTimer = null;
const mmss = s => `${pad(Math.floor(s / 60))}:${pad(s % 60)}`;
function drawTimer() {
  $('timerdisplay').textContent = mmss(fLeft);
  $('timermode').textContent = fMode === 'work' ? '🎯 Focus' : '☕ Break';
  $('timerbar').style.width = (100 - fLeft / fTotal * 100) + '%';
  document.title = fTimer ? `${mmss(fLeft)} · Academic Copilot` : 'AI Academic Copilot';
}
function resetTimer(minutes) {
  clearInterval(fTimer); fTimer = null; fMode = 'work';
  fTotal = fLeft = Math.round((minutes || +$('workmin').value || 25) * 60);
  $('tstart').textContent = '▶ Start'; drawTimer();
}
function beep() {
  try { const c = new (window.AudioContext || window.webkitAudioContext)(), o = c.createOscillator(), g = c.createGain();
    o.connect(g); g.connect(c.destination); o.frequency.value = 880; g.gain.value = .15; o.start(); o.stop(c.currentTime + .5); } catch (e) {}
}
async function finishPhase() {
  clearInterval(fTimer); fTimer = null; beep();
  if (fMode === 'work') {
    await api('/api/focus', 'POST', {task_id: +$('focustask').value || null, minutes: +$('workmin').value || 25});
    toast('🎯 Focus session logged! Take a break.');
    fMode = 'break'; fTotal = fLeft = (+$('breakmin').value || 5) * 60; refresh();
  } else { toast('☕ Break over. Ready for another round?'); fMode = 'work'; fTotal = fLeft = (+$('workmin').value || 25) * 60; }
  $('tstart').textContent = '▶ Start'; drawTimer();
}
function tick() { fLeft = Math.max(0, Math.round((fEnd - Date.now()) / 1000)); drawTimer(); if (fLeft === 0) finishPhase(); }
$('tstart').onclick = () => {
  if (fTimer) { clearInterval(fTimer); fTimer = null; $('tstart').textContent = '▶ Resume'; drawTimer(); return; }
  fEnd = Date.now() + fLeft * 1000; fTimer = setInterval(tick, 500); $('tstart').textContent = '⏸ Pause'; tick();
};
$('treset').onclick = () => resetTimer();
$('tdemo').onclick = () => { $('workmin').value = 1; resetTimer(1); $('tstart').click(); };
$('workmin').onchange = () => { if (!fTimer && fMode === 'work') resetTimer(); };
function renderFocusSelect() {
  const sel = $('focustask'), cur = sel.value;
  sel.innerHTML = '<option value="">— any task —</option>' + D.ranked.map(t => `<option value="${t.id}">${esc(t.title)}</option>`).join('');
  if (cur) sel.value = cur;
  $('focusstats').textContent = `Today: ${D.insights.focus_today} min focused · All time: ${D.insights.focus_total} min`;
}
function startFocusFor(id) { show('focus'); $('focustask').value = id; if (!fTimer) { resetTimer(); $('tstart').click(); } }

/* ===== chat drawer (+ voice) ===== */
let speak = false;
const say = (text, who) => { const m = document.createElement('div'); m.className = 'msg ' + who; m.textContent = text;
  $('chatlog').appendChild(m); $('chatlog').scrollTop = 1e9; };
async function send(text) {
  text = (text || $('chatinput').value).trim(); if (!text) return;
  say(text, 'user'); $('chatinput').value = '';
  const r = await api('/api/chat', 'POST', {message: text});
  say(r.reply, 'bot');
  if (speak && 'speechSynthesis' in window) speechSynthesis.speak(new SpeechSynthesisUtterance(r.reply));
  refresh();
}
const toggleChat = open => { $('chatdrawer').classList.toggle('open', open); $('chatfab').style.display = open ? 'none' : 'block';
  if (open) $('chatinput').focus(); };
$('chatfab').onclick = () => toggleChat(true); $('chatclose').onclick = () => toggleChat(false);
$('chatsend').onclick = () => send(); $('chatinput').onkeydown = e => { if (e.key === 'Enter') send(); };
document.querySelectorAll('#chatchips span').forEach(c => c.onclick = () => send(c.textContent));
$('speaktoggle').onclick = () => { speak = !speak; $('speaktoggle').textContent = speak ? '🔊' : '🔇'; };
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
if (SR) {
  const rec = new SR(); rec.lang = 'en-IN';
  rec.onresult = e => send(e.results[0][0].transcript);
  rec.onend = () => $('mic').classList.remove('rec');
  rec.onerror = () => { $('mic').classList.remove('rec'); toast('Could not hear you. Try again.'); };
  $('mic').onclick = () => { $('mic').classList.add('rec'); try { rec.start(); } catch (e) {} };
} else $('mic').style.display = 'none';

document.addEventListener('keydown', e => { if (e.key === 'Escape') { closeModal(); toggleChat(false); } });

/* ===== boot ===== */
say("Hi! I'm your Academic Copilot. Add tasks in plain English, ask what to do first, or check your workload.", 'bot');
show(localStorage.getItem('view') || 'today');
resetTimer(25);
refresh();
