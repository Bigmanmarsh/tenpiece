// The records page in a real browser with an empty profile and ten weeks of made-up payments.
import { createRequire } from 'module'; const { chromium } = createRequire(process.env.PLAYWRIGHT || import.meta.url)('playwright');
import { spawnSync, spawn } from 'child_process'; import { mkdtempSync, rmSync, readFileSync } from 'fs'; import os from 'os'; import path from 'path';
const D = mkdtempSync(path.join(os.tmpdir(), 'rc')), env = { ...process.env, DATA: path.join(D, 'data'), PORT: '8191', SITE: 'http://localhost:8191', WALLET_TEST: 'http://127.0.0.1:9', TELEGRAM_BOT_TOKEN: '', WORKOS_API_KEY: '', WORKOS_CLIENT_ID: '', PYTHONIOENCODING: 'utf-8' }, cwd = new URL('..', import.meta.url), shot = process.argv[2];
const app = spawn('python', ['server.py'], { cwd, env, stdio: 'ignore' }), say = (...x) => console.log(...x); let b;
const seed = `import sys,time,json,random;sys.path.insert(0,'engine')
import accounts,datetime as d
r=random.Random(4);now=time.time()
with accounts.db() as c,c:
 who=c.execute('select id from people').fetchone()[0];W=[x[0] for x in c.execute('select address from wallets')]
 for a,h in zip(W,({'base:0x833589fcd6edb6e08f4c7c32d4f71b54bda02913':412500000,'eth:ETH':3*10**17},{'bnb:0x55d398326f99059ff775485246999027b3197955':185*10**18})):c.execute('update wallets set marks=? where address=?',(json.dumps(dict(since=now-68*86400,have=h)),a))
 left=[300,100]
 for i in range(34):
  k=r.randrange(2);t=now-(34-i)*2*86400+r.randrange(40000)-90000;up=r.random()<.6 or left[k]<60;v=r.choice([50,120,200,80,350.5]) if up else -r.choice([30,60,45]);left[k]+=v;n,co=(('base','USDC'),('bnb','USDT'))[k]
  c.execute('insert into moves(id,person,wallet,coin,amount,net,at,seen,kind,usd,told) values(?,?,?,?,?,?,?,?,?,?,1)',(n+':0x%064x:0:in'%i,who,W[k],co,v,n,t,t,'in' if up else 'out',abs(v)))
  c.execute('insert or replace into days(person,wallet,day,usd) values(?,?,?,?)',(who,W[k],d.date.fromtimestamp(t).isoformat(),left[k]))`;
try {
  await new Promise(r => setTimeout(r, 2000)); b = await chromium.launch({ channel: 'msedge' }); const p = await b.newPage({ viewport: { width: 1280, height: 900 } }); p.on('console', m => m.type() !== 'log' && say('console:', m.text())); p.on('pageerror', e => say('error:', e.message)); p.on('dialog', d => d.accept());
  await p.goto('http://localhost:8191/'); await p.waitForSelector('#saygo:enabled'); await p.click('#boxes'); for (const [i, v] of [['want', '4500000'], ['slow', '400000'], ['good', '1600000'], ['mustp', '350000'], ['have', '600000']]) await p.fill('#' + i, v); await p.selectOption('#cur0', 'NGN'); await p.click('#go'); await p.waitForSelector('#phone[open]'); await p.waitForTimeout(150); await p.keyboard.press('Escape'); await p.waitForSelector('#wallets:visible'); say('hidden without wallets:', await p.isHidden('#records'));
  for (const [a, n] of [['0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045', 'Main'], ['0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed', '=Work']]) { await p.fill('#wala', a); await p.fill('#waln2', n); await p.click('#walb'); await p.waitForFunction(() => /^Added/.test(document.getElementById('waln').textContent) && !document.getElementById('wala').value); }
  await p.waitForSelector('#records:visible'); say('new wallet says:', await p.textContent('#recs'), '|', await p.innerText('#reclist'));
  const t = spawnSync('python', ['-c', seed], { cwd, env, encoding: 'utf-8' }); if (t.status) say(t.stderr.slice(-500)); await p.reload(); await p.waitForSelector('#recbars .wk'); await p.waitForTimeout(1300);
  say('tiles:', (await p.innerText('#rect')).replace(/\n+/g, ' | ')); say('newest:', (await p.innerText('#reclist li >> nth=0')).replace(/\n+/g, ' | ')); await p.hover('#recbars .wk >> nth=3'); say('hover:', (await p.innerText('#rectip')).replace(/\n+/g, ' | ')); await p.locator('#records').screenshot({ path: shot + '1.png' });
  const [f] = await Promise.all([p.waitForEvent('download'), p.click('#reccsv')]); const csv = readFileSync(await f.path(), 'utf8').split('\r\n'); say('download:', f.suggestedFilename(), csv.length - 1, 'rows |', csv[0].slice(1), '|', csv.find(x => x.includes('Work'))); await p.selectOption('#recw', 'Main'); say('only Main:', await p.evaluate(() => [...document.querySelectorAll('#reclist small')].every(x => x.textContent.includes('Main'))));
  await p.setViewportSize({ width: 375, height: 812 }); await p.waitForTimeout(400); say('phone width:', await p.evaluate(() => [document.documentElement.scrollWidth, innerWidth])); await p.locator('#records').screenshot({ path: shot + '2.png' });
} catch (e) { say('stopped:', e.message.slice(0, 500)); } finally { await b?.close(); app.kill(); await new Promise(r => setTimeout(r, 500)); try { rmSync(D, { recursive: true, force: true }); } catch { } }
