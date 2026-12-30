// One real notification: Edge with an empty practice profile, Microsoft's or Google's real push service, a separate practice server.
import { createRequire } from 'module'; const { chromium } = createRequire(process.env.PLAYWRIGHT || import.meta.url)('playwright');
import { spawnSync, spawn } from 'child_process'; import { mkdtempSync } from 'fs'; import os from 'os'; import path from 'path';
const D = mkdtempSync(path.join(os.tmpdir(), 'rp')), env = { ...process.env, DATA: path.join(D, 'data'), PORT: '8170', SITE: 'http://localhost:8170', RATES: 'off', TELEGRAM_BOT_TOKEN: '', WORKOS_API_KEY: '', WORKOS_CLIENT_ID: '', PYTHONIOENCODING: 'utf-8' }, cwd = new URL('..', import.meta.url);
const app = spawn('python', ['server.py'], { cwd, env, stdio: 'ignore' }); let b;
try {
  await new Promise(r => setTimeout(r, 2500));
  b = await chromium.launchPersistentContext(path.join(D, 'edge'), { channel: 'msedge', headless: process.argv[2] !== 'show', viewport: { width: 1280, height: 900 } }); await b.grantPermissions(['notifications'], { origin: 'http://localhost:8170' });
  const p = b.pages()[0] || await b.newPage(); p.on('console', m => m.type() !== 'log' && console.log('console:', m.text())); await p.goto('http://localhost:8170/');
  for (const [i, v] of [['want', '4500000'], ['slow', '400000'], ['good', '1600000'], ['mustp', '350000'], ['have', '600000']]) await p.fill('#' + i, v); await p.click('#go'); await p.waitForSelector('#remind:visible');
  await p.fill('#chatt', 'I got 200k'); await p.press('#chatt', 'Enter'); await p.waitForSelector('#talk .row'); await p.click('#remind'); await p.waitForFunction(() => /are on|could not|blocked/.test(document.getElementById('remindt').textContent), null, { timeout: 25000 });
  console.log('page says:', await p.textContent('#remindt'), '|', await p.evaluate(async () => { const s = await (await navigator.serviceWorker.getRegistration()).pushManager.getSubscription(); return s && new URL(s.endpoint).host; }));
  const t = spawnSync('python', ['-c', "import sys,time;sys.path.insert(0,'engine')\nimport agent,datetime as d,accounts\nz=agent.zone(accounts.db().__enter__().execute('select zone from talks').fetchone()[0]);n=d.datetime.combine(d.datetime.now(z).date()+d.timedelta(days=1),d.time(12),z).timestamp()\nprint('sent',agent.tick(n))"], { cwd, env, encoding: 'utf-8' }); console.log(t.stdout.trim(), t.stderr.slice(-400));
  let shown = []; for (let i = 0; i < 30 && !shown.length; i++) { await p.waitForTimeout(500); shown = await p.evaluate(async () => (await (await navigator.serviceWorker.getRegistration()).getNotifications()).map(n => n.title + ': ' + n.body)); } console.log('notification shown:', shown);
  await p.reload(); await p.waitForTimeout(1500); console.log('waiting in the chat:', (await p.innerText('#talk li:last-child')).replace(/\n+/g, ' / '));
  await p.click('#remindoff'); await p.waitForSelector('#remind:visible'); console.log('after turning off:', await p.textContent('#remindt'));
} catch (e) { console.log('stopped:', e.message.slice(0, 500)); } finally { await b?.close(); app.kill(); }
