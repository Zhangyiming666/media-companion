#!/usr/bin/env python3
"""Local, on-demand Chrome video companion. Python 3.9+, macOS for browser commands."""
import argparse, base64, hashlib, html, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

CACHE = Path(os.environ.get('MEDIA_COMPANION_CACHE', str(Path.home()/'.cache/media-companion')))
SELECT = '''const v = [...document.querySelectorAll('video')].filter(x=>x.getBoundingClientRect().width>0 && x.getBoundingClientRect().height>0).sort((a,b)=>Number(a.paused)-Number(b.paused)||b.clientWidth*b.clientHeight-a.clientWidth*a.clientHeight)[0]; if(!v) throw new Error('No visible video in active tab');'''
STATE = '''({url:location.href,title:document.title,time:v.currentTime,duration:Number.isFinite(v.duration)?v.duration:null,paused:v.paused,rate:v.playbackRate,width:v.videoWidth,height:v.videoHeight,live:!Number.isFinite(v.duration),tracks:[...v.textTracks].map(t=>({language:t.language,label:t.label,kind:t.kind,mode:t.mode,cues:t.cues?.length??0}))})'''
APPLE = '''on run argv
 tell application "Google Chrome"
  if (count of windows) is 0 then error "No Chrome window"
  if (item 2 of argv) is not "" then
   set hits to {}
   repeat with w in windows
    repeat with t in (tabs of w whose URL is (item 2 of argv))
     set end of hits to contents of t
    end repeat
   end repeat
   if (count hits) is not 1 then error "Expected one matching video tab"
   return execute (item 1 of hits) javascript (item 1 of argv)
  end if
  return execute active tab of front window javascript (item 1 of argv)
 end tell
end run'''

def chrome(body, crop=False):
    target=os.environ.get('MEDIA_COMPANION_URL')
    guard='if(location.href!==' + json.dumps(target) + ')throw Error("Video URL changed");' if target else ''
    js='(()=>{try{'+guard+SELECT+body+'}catch(e){return JSON.stringify({error:String(e)})}})()'
    if os.environ.get('MEDIA_COMPANION_CDP'):
        env = os.environ.copy()
        import importlib.util
        pw = importlib.util.find_spec('playwright')
        if pw and pw.origin:
            driver = Path(pw.origin).parent/'driver'
            env.setdefault('MEDIA_COMPANION_PLAYWRIGHT',str(driver/'package'))
        else:
            driver = None
        node = str(driver/'node') if driver and (driver/'node').is_file() else 'node'
        p=subprocess.run([node,str(Path(__file__).with_name('browser.cjs'))],env=env,
                         input=json.dumps(dict(js=js,url=target,crop=crop)),capture_output=True,text=True,timeout=20)
    else:
        if crop: raise RuntimeError('Cropped screenshot requires CDP')
        if sys.platform!='darwin': raise RuntimeError('Use local CDP or macOS Chrome')
        p=subprocess.run(['osascript','-e',APPLE,js,target or ''],capture_output=True,text=True,timeout=20)
    if p.returncode: raise RuntimeError(p.stderr.strip() or 'AppleScript failed')
    d=json.loads(p.stdout)
    if isinstance(d,dict) and d.get('error'): raise RuntimeError(d['error'])
    return d

def state(): return chrome('return JSON.stringify('+STATE+');')

def canon_url(url):
    """Strip tracking params so the same video always maps to one cache entry.

    Keeps only params that select content (B站 p=分P, YouTube v=视频ID), since a
    clean link pasted ahead of time must hit the cache the player later fills.
    """
    try:
        parts = urlsplit(url)
    except ValueError:
        return url
    host = (parts.hostname or '').lower()
    keep = []
    if host.endswith('bilibili.com'):
        h = host[4:] if host.startswith('www.') else host
        m = re.fullmatch(r'/video/(BV[0-9A-Za-z]+)/?', parts.path)
        if m:
            q = parse_qs(parts.query)
            p = q.get('p', [''])[0]
            base = 'https://www.bilibili.com/video/' + m.group(1) + '/'
            return base + ('?p=' + p if p and p != '1' else '')
    if host.endswith('youtube.com') or host == 'youtu.be':
        q = parse_qs(parts.query)
        if parts.path == '/watch' and 'v' in q:
            return 'https://www.youtube.com/watch?v=' + q['v'][0]
        if host == 'youtu.be' and len(parts.path) > 1:
            return 'https://www.youtube.com/watch?v=' + parts.path.strip('/')
    return f'{parts.scheme}://{parts.netloc}{parts.path}' + (('?' + parts.query) if parts.query else '')

def key(url): return hashlib.sha256(canon_url(url).encode()).hexdigest()[:24]

def save_json(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile('w',encoding='utf8',dir=path.parent,delete=False) as f:
        json.dump(data,f,ensure_ascii=False,indent=2); tmp=f.name
    os.replace(tmp,path)

def stamp(s):
    a=[float(x.replace(',','.')) for x in s.split(':')]; return sum(v*60**i for i,v in enumerate(reversed(a)))

def clean(s): return html.unescape(re.sub(r'<[^>]+>','',s)).strip()

def normalize(rows):
    out=[]; seen=set()
    for r in sorted(rows,key=lambda x:(x['start'],x['end'])):
        text=clean(str(r['text'])); start=float(r['start']); end=float(r['end'])
        if not text or end<=start: continue
        k=(round(start,3),round(end,3),text)
        if k in seen: continue
        seen.add(k); out.append(dict(start=start,end=end,text=text))
    return out

def parse_caption(path):
    if path.suffix.lower()=='.json':
        data=json.loads(path.read_text(encoding='utf-8-sig'))
        return normalize([dict(start=r['from'],end=r['to'],text=r['content']) for r in data['body']])
    if path.suffix=='.json3':
        d=json.loads(path.read_text(encoding='utf8')); rows=[]
        for e in d.get('events',[]):
            if 'tStartMs' not in e or not e.get('segs'): continue
            start=e['tStartMs']/1000; end=start+e.get('dDurationMs',0)/1000
            rows.append(dict(start=start,end=end,text=''.join(s.get('utf8','') for s in e['segs'])))
        return normalize(rows)
    rows=[]; lines=path.read_text(encoding='utf-8-sig').splitlines(); i=0
    while i<len(lines):
        m=re.search(r'([\d:,\.]+)\s+-->\s+([\d:,\.]+)',lines[i]); i+=1
        if not m: continue
        payload=[]
        while i<len(lines) and lines[i].strip() and '-->' not in lines[i]: payload.append(lines[i]); i+=1
        rows.append(dict(start=stamp(m[1]),end=stamp(m[2]),text='\n'.join(payload)))
    return normalize(rows)

def import_rows(url,rows,source):
    rows=normalize(rows)
    if not rows: raise RuntimeError('No usable subtitle cues')
    data=dict(url=url,source=source,segments=rows)
    dest=CACHE/key(url)/'transcript.json'; save_json(dest,data)
    return dict(path=str(dest),source=source,segments=len(rows),last_end=rows[-1]['end'])

def fetch(args):
    url=args.url or state()['url']; dest=CACHE/key(url)/'transcript.json'
    if dest.exists() and not args.refresh: return {'path':str(dest),'cached':True}
    if not args.external and (not args.url or os.environ.get('MEDIA_COMPANION_URL')==url):
        try:
            d=chrome('const tracks=[...v.textTracks].filter(t=>t.cues?.length);const t=tracks.find(t=>t.mode==="showing")||tracks[0];return JSON.stringify({url:location.href,rows:t?[...t.cues].map(c=>({start:c.startTime,end:c.endTime,text:c.text||""})):[]});')
            if d['url']==url and d['rows'] and not args.external:
                return import_rows(url,d['rows'],'browser-texttrack (coverage may be partial)')
        except RuntimeError: pass
    if args.native_only: raise RuntimeError('No loaded native caption cues')
    if urlsplit(url).scheme not in ('http','https'): raise RuntimeError('Only HTTP(S) URLs supported for external subtitle retrieval')
    # Platform adapters are the fast path: a few HTTP round-trips, no cookie-store scan.
    errors=[]
    try:
        from platform_captions import retrieve
        rows,source=retrieve(url,args.langs if args.langs and ',' not in args.langs else None)
        return import_rows(url,rows,source)
    except Exception as e:
        errors.append('platform: '+str(e))
    tool=shutil.which('yt-dlp')
    if not tool: raise RuntimeError('yt-dlp not installed; use a native subtitle or install yt-dlp with approval')
    with tempfile.TemporaryDirectory() as t:
        for flag,source in [('--write-subs','yt-dlp/manual'),('--write-auto-subs','yt-dlp/automatic')]:
            cmd=[tool,'--ignore-config','--no-playlist','--skip-download','--socket-timeout','8','--extractor-retries','0','--retries','0',flag,'--sub-langs',args.langs,'--sub-format','vtt/json3/srt/best','-o',str(Path(t)/'caption.%(ext)s'),'--',url]
            p=subprocess.run(cmd,capture_output=True,text=True,timeout=120)
            for f in sorted(Path(t).iterdir(),key=lambda f:(not bool(re.search(r'\.(zh|en)([-.]|$)',f.name)),f.name)):
                if p.returncode == 0 and f.suffix in ('.vtt','.srt','.json3'):
                    rows=parse_caption(f)
                    if rows: return import_rows(url,rows,source+'/'+f.name)
            errors.append(p.stderr[-500:])
            if p.returncode: break
        raise RuntimeError('No supported subtitle found; try platform adapter or local ASR. '+ ' '.join(errors))

def slice_rows(rows,t,window):
    # Exclude cues whose end exceeds current position, even if this loses a partial spoken line.
    return [r for r in rows if r['end']<=t and r['end']>max(0,t-window)]

def context(args):
    s=state() if args.at is None or not args.url else {'url':args.url,'time':args.at}
    url=args.url or s['url']; t=s['time'] if args.at is None else args.at
    if args.url and args.at is None and s['url']!=url: raise RuntimeError('URL differs from active video; provide --at explicitly')
    f=CACHE/key(url)/'transcript.json'
    if not f.exists(): raise RuntimeError('No cached transcript; run fetch first')
    d=json.loads(f.read_text(encoding='utf8')); rows=slice_rows(d['segments'],t,args.window)
    return dict(url=url,at=t,source=d['source'],segments=rows,coverage_note='Only time-bounded cues; actual watched intervals are not tracked in V0.1.')

def frame(args):
    # Capture from the video itself; never silently fall back to capturing the full desktop.
    body=('v.pause();' if args.pause else '')+'''const s='''+STATE+''';const c=document.createElement('canvas');c.width=Math.min(v.videoWidth,1600);c.height=Math.round(c.width*v.videoHeight/v.videoWidth);if(!c.width||!c.height)throw new Error('Video not ready');c.getContext('2d').drawImage(v,0,0,c.width,c.height);return JSON.stringify({state:s,image:c.toDataURL('image/jpeg',0.85)});'''
    if args.crop:
        body=('v.pause();' if args.pause else '')+'if(v.mediaKeys)throw Error("Protected media");return JSON.stringify({index:[...document.querySelectorAll("video")].indexOf(v),src:v.currentSrc,rect:v.getBoundingClientRect().toJSON(),state:'+STATE+'});'
    else:
        body='if(v.mediaKeys)throw Error("Protected media");'+body
    d=chrome(body,args.crop); path=CACHE/key(d['state']['url'])/'frames'/f"{d['state']['time']:.3f}-{'crop' if args.crop else 'canvas'}.jpg";path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(base64.b64decode(d['image'].split(',',1)[1])); return dict(path=str(path),state=d['state'],end_time=d.get('end_time',d['state']['time']))

def main():
    p=argparse.ArgumentParser(); sub=p.add_subparsers(dest='action',required=True)
    sub.add_parser('state'); sub.add_parser('pause'); sub.add_parser('play')
    f=sub.add_parser('fetch');f.add_argument('--native-only',action='store_true');f.add_argument('--url');f.add_argument('--langs',default='zh.*,en.*,ja');f.add_argument('--refresh',action='store_true');f.add_argument('--external',action='store_true',help='Skip browser text tracks')
    c=sub.add_parser('context');c.add_argument('--url');c.add_argument('--at',type=float);c.add_argument('--window',type=float,default=90)
    f=sub.add_parser('frame');f.add_argument('--crop',action='store_true');f.add_argument('--pause',action='store_true')
    pf=sub.add_parser('platform');pf.add_argument('url');pf.add_argument('--language')
    i=sub.add_parser('import-caption');i.add_argument('url');i.add_argument('file',type=Path)
    a=p.parse_args()
    try:
        if a.action=='state':
            r=state()
            r['canonical_url']=canon_url(r['url'])
            r['transcript_cached']=(CACHE/key(r['url'])/'transcript.json').exists()
        elif a.action=='pause': r=chrome('v.pause();return JSON.stringify('+STATE+');')
        elif a.action=='play':
            before=state()
            os.environ['MEDIA_COMPANION_URL']=before['url']
            chrome('v.play().catch(()=>{});return JSON.stringify('+STATE+');')
            r=state()
            if r['paused']: raise RuntimeError('Player stayed paused; browser may require a user gesture')
        elif a.action=='fetch': r=fetch(a)
        elif a.action=='platform':
            from platform_captions import retrieve
            rows,source=retrieve(a.url,a.language)
            r=import_rows(a.url,rows,source)
        elif a.action=='context': r=context(a)
        elif a.action=='frame': r=frame(a)
        else: r=import_rows(a.url,parse_caption(a.file),'local/'+a.file.name)
        print(json.dumps(r,ensure_ascii=False,indent=2))
    except Exception as e:
        print(json.dumps({'error':str(e)},ensure_ascii=False),file=sys.stderr);return 1
    return 0
if __name__=='__main__': sys.exit(main())
