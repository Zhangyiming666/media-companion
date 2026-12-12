// Supply an MDN flower.mp4 fixture and the location of playwright-core.
const {chromium} = require(process.env.MEDIA_COMPANION_PLAYWRIGHT || 'playwright-core');
const {spawnSync} = require('node:child_process');
const {createServer} = require('node:http');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const path = require('node:path');
const dir = path.resolve('.validation');
async function main(){
  const server=createServer((req,res)=>{
    if(req.url==='/flower.mp4'){
      res.setHeader('Content-Type','video/mp4');
      const bytes=fs.readFileSync(path.join(dir,'flower.mp4'));
      const range=/^bytes=(\d+)-(\d*)$/.exec(req.headers.range||'');
      res.setHeader('Accept-Ranges','bytes');
      if(range){
        const start=Number(range[1]),end=range[2]?Number(range[2]):bytes.length-1;
        res.writeHead(206,{'Content-Range':'bytes '+start+'-'+end+'/'+bytes.length,'Content-Length':end-start+1});
        return res.end(bytes.subarray(start,end+1));
      }
      return res.end(bytes);
    }
    if(req.url==='/track.vtt'){
      res.setHeader('Content-Type','text/vtt');
      return res.end('WEBVTT\n\n00:00:00.000 --> 00:00:01.000\nFlower opens\n\n00:00:03.000 --> 00:00:04.000\nLater\n');
    }
    res.setHeader('Content-Type','text/html');
    res.end('<title>Flower</title><video width="320" muted src="/flower.mp4"><track default kind="captions" src="/track.vtt"></video>');
  });
  await new Promise(r=>server.listen(0,'127.0.0.1',r));
  let browser;
  try{
    const url='http://127.0.0.1:'+server.address().port+'/';
    browser=await chromium.launch({channel:'chrome',headless:!process.env.TEST_AGENT_APP,args:['--enable-automation','--remote-debugging-port=0']});
    const session=await browser.newBrowserCDPSession();
    const {arguments:args}=await session.send('Browser.getBrowserCommandLine');
    const profile=args.find(x=>x.startsWith('--user-data-dir=')).slice(16);
    const port=fs.readFileSync(path.join(profile,'DevToolsActivePort'),'utf8').split('\n')[0];
    const env={...process.env,MEDIA_COMPANION_CACHE:path.join(dir,'cache'),MEDIA_COMPANION_URL:url,MEDIA_COMPANION_CDP:'http://127.0.0.1:'+port};
    const context=await browser.newContext(); const tab=await context.newPage();
    await tab.goto(url);
    await tab.evaluate(async()=>{const v=document.querySelector('video');await v.play();v.pause();v.currentTime=2;v.playbackRate=1.5;});
    await tab.waitForFunction(()=>!document.querySelector('video').seeking);
    const other=await tab.context().newPage();await other.bringToFront();
    if(process.env.TEST_AGENT_APP){
      const result=spawnSync('open',['-a',process.env.TEST_AGENT_APP],{encoding:'utf8'});
      assert.equal(result.status,0,result.stderr);
      await new Promise(resolve=>setTimeout(resolve,500));
      console.log('frontmost',spawnSync('osascript',['-l','JavaScript','-e',"ObjC.import('AppKit'); $.NSWorkspace.sharedWorkspace.frontmostApplication.localizedName.js"],{encoding:'utf8'}).stdout.trim());
    }
    function cli(...args){
      const start=Date.now();
      const p=spawnSync('python3',['scripts/media.py',...args],{env,encoding:'utf8'});
      if(p.status)throw Error(p.stderr);
      const data=JSON.parse(p.stdout);
      console.log(args[0],Date.now()-start,'ms',data.state?.time??data.time??data.segments);
      return data;
    }
    const state=cli('state');assert.equal(state.time,2);assert.equal(state.rate,1.5);assert.equal(state.url,url);assert.ok(state.duration>2);
    cli('fetch','--refresh');assert.deepEqual(cli('context','--url',url,'--at','2').segments.map(x=>x.text),['Flower opens']);
    for(const flags of [[],['--crop']]){
      const f=cli('frame',...flags);assert.equal(f.state.time,2);assert.equal(f.end_time,2);
      fs.copyFileSync(f.path,path.join(dir,flags.length?'crop.jpg':'canvas.jpg'));
    }
    assert.equal(cli('play').paused,false);
    const playing=cli('state');assert.equal(playing.paused,false);assert.ok(playing.time>2);assert.equal(playing.url,url);
    assert.equal(cli('pause').paused,true);
    await tab.evaluate(()=>document.querySelector('track').remove());
    const missing=spawnSync('python3',['scripts/media.py','fetch','--refresh','--native-only'],{env,encoding:'utf8'});assert.ok(missing.status);console.log('no track',missing.stderr.trim());
  }finally{if(browser)await browser.close();server.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1});
