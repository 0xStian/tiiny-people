/* Getting a Tiiny ready for a town: where it is, logging in, unlocking it after a restart, and whether it has the
   three models a town needs. The password typed here goes to the program on this computer, which passes it on to
   the Tiiny and keeps it nowhere. */
import { $, el, get, post, cap } from './util.js';
import { icon } from './icons.js';

const short = m => String(m || '').split('/').pop();
const JOB = {decision: ['Decides', 'a decision model'], chat: ['Writes', 'a chat model'], embedding: ['Remembers', 'an embedding model'], voice: ['Speaks', 'a voice model']};
const gb = bytes => bytes ? `${(bytes / 1e9).toFixed(bytes < 1e9 ? 2 : 1)} GB` : '';
const CAN = {'Voice Design': 'a voice from a description', 'Voice Clone': 'copies a voice', 'Custom Voice': 'voices of its own'};
const HEAD = {unset: 'No Tiiny chosen yet', off: 'The Tiiny isn’t answering', new: 'This Tiiny hasn’t been set up', login: 'Log in to the Tiiny', locked: 'The Tiiny is locked', ok: 'The Tiiny is ready'};
export const TIINY = {unset: 'not set up', off: 'not answering', new: 'not set up', login: 'log in', locked: 'locked', ok: 'ready'};

let root = null;
export function openSetup(done) {
  if (root) root.remove();
  const mine = root = el('div', 'lobby over front');
  const head = el('div', 'state'), where = el('div'), login = el('div'), models = el('div'), note = el('p', 'tone-critical');
  const pw = el('input'); pw.type = 'password'; pw.autocomplete = 'off'; pw.placeholder = 'The Tiiny’s password'; pw.setAttribute('aria-label', 'The Tiiny’s password');
  const addr = el('input'); addr.type = 'text'; addr.placeholder = 'Its address, like 192.168.1.50'; addr.setAttribute('aria-label', 'The Tiiny’s address');
  const found = el('div');
  let timer = null, last = null;
  const opened = new Set();          // the jobs whose list of models is open
  const close = () => { clearInterval(timer); mine.remove(); if (root === mine) root = null; if (done) done(last); };
  const act = async (path, body, busy) => {      // do something, say what went wrong, show where things stand now
    note.textContent = ''; if (busy) busy.disabled = true;
    const r = await post(path, body).catch(() => ({error: 'Tiiny People itself isn’t answering.'}));
    if (busy) busy.disabled = false;
    if (r.error) note.textContent = r.error;
    await refresh();
    return r;
  };
  const button = (label, ic, fn, cls = '') => { const b = el('button', `btn ${cls}`, ic ? icon(ic, 16) : null, label); b.type = 'button'; b.onclick = () => fn(b); return b; };

  async function refresh() {
    const d = await get('/api/setup').catch(() => null);
    if (!d || root !== mine) return;
    const st = last = d.status, lacks = st.state === 'ok' && d.models && !d.models.ok, full = st.state === 'ok' && d.models && d.models.ok && !d.models.fits;
    const title = lacks ? 'The Tiiny is there, but a model is missing' : full ? 'The Tiiny is there, but full right now' : HEAD[st.state];
    const why = lacks ? 'A town needs a model to decide, one to write and one to remember. See below.' : full ? 'A town’s models don’t fit beside what is loaded. See below.' : st.state === 'ok' ? 'It answers, and this computer is logged in.' : st.why;
    head.className = `state ${st.state === 'ok' && !lacks && !full ? 'good' : ''}`;
    head.replaceChildren(el('span', 'token', icon(st.state === 'ok' && !lacks && !full ? 'check' : st.state === 'locked' ? 'lock' : st.state === 'login' ? 'unlock' : st.state === 'ok' ? 'info' : 'wait', 20)), el('div', '', el('h3', '', title), el('p', 'muted', why)));
    // where it is
    const kids = [el('h3', '', 'Where it is')];
    if (st.address) kids.push(el('p', '', 'At ', el('code', '', st.address), '.'));
    kids.push(el('div', 'with', button('Search the network', 'search', async b => {
      b.disabled = true; found.replaceChildren(el('p', 'muted', 'Looking for Tiinys on this network…'));
      const r = await post('/api/setup/scan'); b.disabled = false;
      const list = r.found || [];
      found.replaceChildren(...(list.length ? list.map(f => el('div', 'house', el('div', 'what', f.name, el('small', '', f.address)),
        f.address === st.address ? el('span', 'chip', icon('check', 14), 'in use') : button('Use this one', null, bb => act('/api/setup/use', {address: f.address}, bb), 'small go')))
        : [el('p', 'muted', 'None answered. Check that it is switched on and on this network, or type its address.')]));
    }), addr, button('Use', null, b => act('/api/setup/use', {address: addr.value}, b))), found);
    if (st.address) kids.push(el('p', 'tiny', 'Choosing another one also changes which Tiiny the tiiny tool on this computer talks to: both read the same file. The key this computer has stays with the Tiiny that gave it, so the other one is logged in to with its password.'));
    where.replaceChildren(...kids);
    // logging in, unlocking
    if (st.state === 'login') {
      if (!login.contains(pw)) {
        const go = button('Log in', 'unlock', async b => { const r = await act('/api/setup/login', {password: pw.value}, b); pw.value = ''; if (!r.error) note.textContent = ''; }, 'go');
        pw.onkeydown = e => { if (e.key === 'Enter') go.click(); };
        login.replaceChildren(el('h3', '', 'Log in'), el('div', 'with', pw, go), el('p', 'tiny hint'),
          el('p', 'tiny', 'The password goes straight to your Tiiny and is kept nowhere. The Tiiny answers with a key; that key is saved where the tiiny tool keeps it (~/.local/tiiny/config.json), readable only by you.'));
      }
      pw.disabled = st.tries_left <= 0;
      login.querySelector('.hint').textContent = st.tries_left <= 0 ? 'Two passwords were refused. Tiiny People asks no more: a Tiiny locks itself after three wrong tries.'
        : st.tries_left < 2 ? 'One more try here. A Tiiny locks itself after three wrong passwords.' : '';
    } else if (st.state === 'locked') {
      login.replaceChildren(el('h3', '', 'Unlock it'), el('p', '', button('Unlock', 'unlock', b => act('/api/setup/unlock', {}, b), 'go')), el('p', 'tiny', 'It was restarted. Unlocking uses the key this computer already has; no password is needed.'));
    } else login.replaceChildren();
    // what it has for a town: for each job the model in use, every other one that could do it, and a way to get one from the Tiiny's store
    if (st.state === 'ok' && d.models) {
      const m = d.models, rows = [el('h3', '', 'What it has for a town')];
      if (m.why) rows.push(el('p', 'muted', m.why));
      for (const r of m.roles) {
        const [verb, a] = JOB[r.role], missing = !r.pick && r.needed;
        if (missing) opened.add(r.role);
        const change = button(opened.has(r.role) ? 'Close' : r.pick ? 'Change' : r.needed ? 'Choose' : 'Add', null, () => { opened.has(r.role) ? opened.delete(r.role) : opened.add(r.role); refresh(); }, 'small');
        const what = r.pick ? el('div', '', el('b', '', short(r.pick)), el('div', 'tiny', `${r.share}% of the NPU` + (r.chosen ? ', your choice' : '') + (!r.needed && !r.chosen ? ', used once a town has voices switched on' : '')))
          : el('div', '', el('b', missing ? 'tone-critical' : 'muted', missing ? `No ${a.replace(/^an? /, '')} on this Tiiny` : 'None: a town can do without'), missing ? el('div', 'tiny', 'A town needs one. Get it below.') : null);
        rows.push(el('div', 'house', el('div', 'what', el('span', `swatch r-${r.role}`), ' ', verb, r.needed ? null : el('small', '', 'if you want voices')), what, change));
        if (r.voices) {      // how each inhabitant comes by its voice with this model, and what would make it keep one
          const b = r.beside, f = b && m.fetching[b.id];
          const how = {named: 'Each inhabitant gets one of this model’s own voices (a woman’s for a she, a man’s for a he), at a pitch of their own, and keeps it.',
            copied: `A voice is made for each inhabitant once and kept: every line is then spoken in it by ${short(b ? b.id : '')}.`,
            described: 'Each line is made anew from a description of its speaker’s voice, so a voice can change from line to line.' + (b ? ` With ${short(b.id)} beside it, each inhabitant keeps one voice.` : ''),
            one: 'One voice for everyone, played a little higher or lower for each.'}[r.voices];
          let get = null;
          if (r.voices === 'described' && b) get = f && f.state === 'fetching' ? el('small', '', f.progress ? `${Math.round(f.progress)}%` : 'starting…')
            : button(f && f.state === 'failed' ? 'Try again' : 'Get it', null, x => act_(x, '/api/setup/fetch', {model: b.id}), 'small');
          rows.push(el('div', 'house beside', el('p', 'tiny', how, get && b.size ? ` (${gb(b.size)}, ${b.share}% of the NPU)` : ''), get));
        }
        if (!opened.has(r.role)) continue;
        const list = el('div', 'models');
        for (const one of r.all) {
          const here = one.status === 'downloaded' || one.status === 'running', f = m.fetching[one.id];
          const facts = [one.params && `${one.params} parameters`, `${one.share}% of the NPU`, !here && gb(one.size), ...(one.can || []).map(c => CAN[c]).filter(Boolean)].filter(Boolean).join(' · ');
          let act;
          if (here && one.id === r.pick) act = el('span', 'chip', icon('check', 14), 'in use');
          else if (here) act = button('Use', null, b => act_(b, '/api/setup/models', {role: r.role, model: one.id}), 'small go');
          else if (f && f.state === 'fetching') { const bar = el('b'); bar.style.width = `${Math.max(3, f.progress)}%`; act = el('div', 'fetching', el('div', 'meter', bar), el('small', '', f.progress ? `${Math.round(f.progress)}%` : 'starting…')); }
          else act = button(f && f.state === 'failed' ? 'Try again' : 'Get it', null, b => act_(b, '/api/setup/fetch', {model: one.id}), 'small');
          list.append(el('div', 'model' + (one.ours ? ' ours' : ''), el('div', '', el('b', '', short(one.id)), one.ours ? el('span', 'about', 'Tiiny People was built with it') : null, el('div', 'tiny', facts), one.about ? el('div', 'tiny', cap(one.about) + '.') : null,
            f && f.state === 'failed' ? el('div', 'tiny tone-critical', `It didn’t arrive: ${f.why}`) : null), act));
        }
        if (!r.all.length) list.append(el('p', 'muted', 'Neither the Tiiny nor its store has a model for this.'));
        if (r.chosen) { const free = el('button', 'link', 'Let Tiiny People choose'); free.type = 'button'; free.onclick = () => act_(free, '/api/setup/models', {role: r.role, model: ''}); list.append(el('p', 'tiny', free)); }
        if (!m.store) list.append(el('p', 'tiny', 'The Tiiny’s store can’t be reached just now, so only what is on the device is listed. A model can also be fetched with ', el('code', '', `tiiny download ${r.get || 'MODEL'}`), '.'));
        rows.push(list);
      }
      if (m.ok) rows.push(el('p', m.fits ? 'tone-good' : 'tone-warning', icon(m.fits ? 'check' : 'info', 16), m.fits ? ` Together they take ${m.share}% of the NPU. This Tiiny can run a town.`
        : ` Together they take ${m.share}%, and ${m.others}% is taken by models someone else loaded. The town waits until there is room: it never unloads a model it didn’t load.`));
      rows.push(el('p', 'tiny', 'What you choose here is kept for this computer: new worlds use it, and so does every world that hasn’t chosen its own (on its Tiiny tab). A download runs on the Tiiny itself.'));
      models.replaceChildren(...rows);
    } else models.replaceChildren();
  }
  const act_ = (b, path, body) => act(path, body, b);
  const x = button('', 'close', close, 'round small x'); x.title = 'Close'; x.setAttribute('aria-label', 'Close');
  mine.append(el('div', 'panel setup', el('header', 'card-head', el('h2', '', icon('tiiny', 22), 'Your Tiiny'), x), el('div', 'card-body', head, note, where, login, models,
    el('p', '', button('Done', 'check', close)))));
  $('front').append(mine);
  refresh();
  timer = setInterval(() => { if (document.activeElement !== pw && document.activeElement !== addr) refresh(); }, 3000);
}
