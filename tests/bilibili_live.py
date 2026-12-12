from playwright.sync_api import sync_playwright
from pathlib import Path
import time,os,sys,subprocess,json
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='chrome',headless=True,args=['--enable-automation','--remote-debugging-port=0'])
 args=b.new_browser_cdp_session().send('Browser.getBrowserCommandLine')['arguments']
 profile=next(x[16:] for x in args if x.startswith('--user-data-dir='))
 port=(Path(profile)/'DevToolsActivePort').read_text().splitlines()[0]
 p=b.new_page()
 p.goto('https://www.bilibili.com/video/BV15E411p7Da/',wait_until='domcontentloaded',timeout=20000)
 p.wait_for_function("document.querySelector('video')?.readyState>=2",timeout=15000)
 env=dict(os.environ,MEDIA_COMPANION_CDP='http://127.0.0.1:'+port,MEDIA_COMPANION_URL=p.url,MEDIA_COMPANION_CACHE='.validation/cache')
 for args in [['state'],['pause'],['frame'],['frame','--crop'],['fetch','--refresh','--native-only'],['play']]:
  t=time.perf_counter()
  r=subprocess.run([sys.executable,'scripts/media.py',*args],capture_output=True,text=True,env=env)
  d=json.loads(r.stdout or r.stderr)
  print(args,round(time.perf_counter()-t,3),d.get('time'),d.get('duration'),d.get('paused'),d.get('path'),d.get('error'))
 b.close()
