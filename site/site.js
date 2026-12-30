// What moves on khorne's website. Without it everything can still be read.
const $ = (s, at = document) => at.querySelector(s), $$ = (s, at = document) => [...at.querySelectorAll(s)];
const still = matchMedia('(prefers-reduced-motion: reduce)'), narrow = matchMedia('(max-width: 700px)');
const make = (tag, has = {}) => Object.assign(document.createElement(tag), has);

/* ------------------------------------------------ grain, as on the program's own posters */
{
  const n = 320, c = make('canvas', { width: n, height: n }), g = c.getContext('2d'), d = g.createImageData(n, n);
  let q = 1;
  const roll = () => (q = q * 16807 % 2147483647) / 2147483647;
  for (let i = 0; i < d.data.length; i += 4) {
    const v = roll();
    d.data.set(v < .012 ? [239, 205, 190, 30 + roll() * 30] : [14, 0, 3, v < .55 ? 0 : roll() * 32], i);
  }
  g.putImageData(d, 0, 0);
  document.documentElement.style.setProperty('--grain', `url(${c.toDataURL()}) 0 0/240px`);
}

/* ------------------------------------------------ the agents
   One of them always comes up with something: who, what it wants to do, what it does then, what came of it, and what
   it does when it is told no. As in the program, whoever asks gets the most room, and nothing moves until it is answered. */
const ASKS = [
  ['forge', 'run', 'rm -r build/cache', 'clearing the old cache', '31 GB are free again', 'leaves the cache alone'],
  ['scribe', 'send', 'letter-to-the-city.md', 'sending the letter', 'the letter is on its way', 'keeps the letter here'],
  ['forge', 'run', 'git push --force', 'pushing, by force', 'pushed, and nobody got hurt', 'is a little relieved'],
  ['scribe', 'delete', 'chapter-three.md', 'deleting chapter three', 'chapter three is gone', 'keeps chapter three'],
];
const WEIGHT = { ask: 1.42, work: 1.06, rest: .82 }, WORKS = 9000, RESTS = 7000;
const now = () => performance.now();
const agents = ['hermes', 'forge', 'scribe'].map(id => ({ id, el: $('#' + id), name: id[0].toUpperCase() + id.slice(1), s: $('#' + id).dataset.s, since: now() - (id === 'hermes' ? 163000 : 0) }));
const agent = id => agents.find(a => a.id === id), asking = () => agents.find(a => a.s === 'ask');
let turn = 0, over;

const clock = (a, short) => { const s = Math.floor((now() - a.since) / 1000), m = Math.floor(s / 60); return `${short ? m : String(m).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}` };
/* The large letters have no digits of one width, so each gets a place of its own. */
const digits = t => t.replace(/\d/g, '<span class="d">$&</span>');

function arrange() {
  const [h, f, s] = agents.map(a => WEIGHT[a.s] * (asking() || !over ? 1 : over === a.id ? 1.3 : .87));
  const at = narrow.matches ? [0, Math.min(Math.max(f / (f + s), .38), .62)] : [h / (h + f + s), (h + f) / (h + f + s)];
  at.forEach((x, i) => $('#wall').style.setProperty(`--e${i + 1}`, `${(x * 100).toFixed(2)}%`));
}
function set(a, s, doing) {
  Object.assign(a, { s, since: now() });
  a.el.dataset.s = s;
  $('.w', a.el).textContent = { ask: 'Needs you', work: 'At work', rest: 'At rest' }[s];
  $('.doing', a.el).replaceChildren(...doing);
  arrange();
  tell();
}
function ask() {
  const [who, verb, what] = ASKS[turn % ASKS.length];
  set(agent(who), 'ask', [`wants to ${verb} `, make('code', { textContent: what })]);
}
function answer(a, yes) {
  if (a.s !== 'ask' || a.el.classList.contains('pour')) return;
  const [, , , does, did, not] = ASKS[turn++ % ASKS.length];
  const done = () => {
    set(a, yes ? 'work' : 'rest', [yes ? does : `was told no, and ${not}`]);
    a.el.classList.remove('pour');
    $('#said').textContent = yes ? `${a.name} is at work: ${does}.` : `${a.name} was told no, and ${not}.`;
    $('.state', a.el).focus({ preventScroll: true });
    if (yes) setTimeout(() => { set(a, 'rest', [`just now: ${did}`]); setTimeout(ask, RESTS) }, WORKS);
    else setTimeout(ask, RESTS);
  };
  if (!yes || still.matches) return done();
  // Blood rises in its poster, and once that is full, it is at work.
  a.el.classList.add('pour');
  setTimeout(done, 860);
}
/* What the bar at the top says, and the end of the page. */
function tell() {
  const a = asking(), bar = $('.wait');
  for (const x of agents) $('.t', x.el).innerHTML = x.s === 'work' ? digits(clock(x)) : '';
  bar.dataset.s = a ? 'ask' : 'rest';
  $('.who', bar).textContent = a ? `${a.name} needs you` : 'Nobody needs you';
  $('.since', bar).textContent = a ? clock(a, true) : '';
  $('#late').innerHTML = a ? `<span>${a.name} has been</span> <span>waiting for ${digits(clock(a, true))}</span>` : '<span>Nobody</span> <span>is waiting</span>';
  $('.late span').textContent = a ? 'The top of this page has been saying so all along. khorne does that for your own agents.' : 'You answered in time. Now do the same for your own agents.';
  $('.late a').hidden = !a;
}
$('.late').replaceChildren(make('span'), make('a', { href: '#wall', textContent: 'Answer it' }));
for (const a of agents) {
  $('.t', a.el).setAttribute('aria-hidden', 'true');
  $('.yes', a.el)?.addEventListener('click', () => answer(a, true));
  $('.no', a.el)?.addEventListener('click', () => answer(a, false));
  a.el.addEventListener('pointerenter', e => { if (e.pointerType === 'mouse') { over = a.id; arrange() } });
  a.el.addEventListener('pointerleave', () => { over = undefined; arrange() });
}
narrow.addEventListener('change', arrange);
setInterval(tell, 1000);
arrange();
tell();

/* ------------------------------------------------ recordings
   They are fetched when they are about to be seen, and move only while they are. */
const film = name => make('video', { muted: true, playsInline: true, preload: 'auto', src: `clips/${name}.mp4` });
for (const f of $$('.clip[data-clip]')) {
  const frame = $('.frame', f), says = make('figcaption', { innerHTML: '<span>The app, recorded at its real speed</span>' }), button = make('button', { type: 'button' });
  let v, wanted = !still.matches, seen = false;
  const name = () => f.dataset.clip + (narrow.matches ? '-small' : '');
  const go = () => {
    button.textContent = wanted ? 'Pause' : 'Play';
    if (!wanted || !seen) return v?.pause();
    if (!v) { v = film(name()); v.loop = true; v.setAttribute('aria-hidden', 'true'); frame.append(v) }
    v.play().catch(() => { wanted = false; button.textContent = 'Play' });
  };
  button.addEventListener('click', () => { wanted = !wanted; go() });
  says.append(button);
  f.append(says);
  new IntersectionObserver(([e]) => { seen = e.isIntersecting; go() }, { threshold: .3 }).observe(frame);
  narrow.addEventListener('change', () => { v?.remove(); v = undefined; go() });
}

/* ------------------------------------------------ the race: both open at the same moment, as they really did */
{
  const race = $('.race'), again = $('.again', race), lanes = $$('figure', race).map(f => ({ stop: +f.dataset.stop, says: $('output', f), screen: $('.screen', f), name: f.dataset.clip }));
  /* Not every browser says "canplay" again after it has gone back to the start. */
  const ready = v => new Promise((ok, no) => {
    const done = new AbortController(), look = () => { if (v.readyState > 2 && !v.seeking) { done.abort(); ok() } };
    for (const e of ['canplay', 'seeked']) v.addEventListener(e, look, { signal: done.signal });
    v.addEventListener('error', no, { signal: done.signal });
    look();
  });
  const run = async () => {
    again.disabled = true;
    try {
      for (const l of lanes) { if (!l.v) { l.v = film(l.name); l.v.setAttribute('aria-hidden', 'true'); l.screen.append(l.v) } l.v.pause(); l.v.currentTime = 0 }
      await Promise.all(lanes.map(l => ready(l.v)));
      await Promise.all(lanes.map(l => l.v.play()));
      const tick = () => {
        for (const l of lanes) l.says.textContent = Math.min(l.v.currentTime, l.stop).toFixed(2);
        if (lanes.some(l => l.v.currentTime < l.stop && !l.v.ended)) requestAnimationFrame(tick); else again.disabled = false;
      };
      tick();
    } catch {
      // Then the pictures and the numbers stay as they are.
      for (const l of lanes) { l.v?.remove(); l.v = undefined; l.says.textContent = l.stop.toFixed(2) }
      again.disabled = false;
    }
  };
  again.hidden = false;
  again.addEventListener('click', run);
  if (still.matches) again.textContent = 'Open both'; else new IntersectionObserver((e, eye) => { if (e[0].isIntersecting) { eye.disconnect(); run() } }, { threshold: .7 }).observe($('.screen', race));
}

/* ------------------------------------------------ turning it down: it is loud until somebody comes to look, unless they were faster */
if (!still.matches && 'IntersectionObserver' in window) {
  const loud = $('#look-loud'), moderate = $('#look-moderate');
  let touched = false;
  if (moderate.checked) {
    loud.checked = true;
    new IntersectionObserver((e, eye) => { if (e[0].isIntersecting) { eye.disconnect(); setTimeout(() => { if (loud.checked && !touched) moderate.checked = true }, 700) } }, { threshold: .55 }).observe($('.sheets'));
  }
  $('.volume').addEventListener('input', () => { touched = true });
}

/* ------------------------------------------------ copying commands */
for (const box of $$('.code')) {
  const button = make('button', { type: 'button', className: 'copy', textContent: 'Copy' });
  button.addEventListener('click', async () => {
    try { await navigator.clipboard.writeText($('pre', box).textContent.trim() + '\n'); button.textContent = 'Copied' }
    catch { getSelection().selectAllChildren($('pre', box)); button.textContent = 'Selected' }
    setTimeout(() => { button.textContent = 'Copy' }, 1800);
  });
  box.append(button);
}

// How often it is fetched from here. The link does not wait for that.
document.addEventListener('click', e => {
  if (e.target.closest?.('a[href$=".AppImage"]')) window.umami?.track('download')?.catch?.(() => {})
})
