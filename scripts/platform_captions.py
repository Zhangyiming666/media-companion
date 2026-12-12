"""Public caption adapters. Keep cookies, profiles and video bytes out of extraction."""
import json
import os
import re
import sqlite3
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, urlopen

UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'


def read_json(url, cookie=None, referer=None):
    headers = {'User-Agent': UA, 'Accept': 'application/json'}
    if cookie:
        headers['Cookie'] = cookie
    if referer:
        headers['Referer'] = referer
    request = Request(url, headers=headers)
    with urlopen(request, timeout=12) as response:
        raw = response.read(8_000_001)
    if len(raw) > 8_000_000:
        raise ValueError('Caption resource exceeds 8 MB')
    return json.loads(raw)


def _chrome_cookie_db():
    """Path to the default Chrome cookie DB, or None off macOS/Chrome."""
    if os.environ.get('MEDIA_COMPANION_NO_BROWSER_COOKIES'):
        return None
    if os.uname().sysname != 'Darwin':
        return None
    base = os.path.expanduser('~/Library/Application Support/Google/Chrome')
    for rel in ('Default/Cookies', 'Profile 1/Cookies'):
        path = os.path.join(base, rel)
        if os.path.isfile(path):
            return path
    return None


def _decrypt_linux_v10(blob, key):
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    if blob[:3] in (b'v10', b'v11'):
        blob = blob[3:]
    iv, data = blob[:16], blob[16:]
    decryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
    out = decryptor.update(data) + decryptor.finalize()
    pad = out[-1]
    return out[:-pad] if 0 < pad <= 16 else out


class _NullLogger:
    def debug(self, msg): pass
    def info(self, msg): pass
    def warning(self, msg): pass
    def error(self, msg): pass


def bili_cookies():
    """Build a bilibili.com Cookie header from Chrome, decrypting only B站 rows.

    Never persists credentials: reads the cookie DB read-only, decrypts the
    handful of bilibili rows in memory, and returns a header string. Falls back
    to an anonymous request when the browser or keychain is unavailable.
    """
    if os.environ.get('MEDIA_COMPANION_COOKIE'):
        return os.environ['MEDIA_COMPANION_COOKIE']
    db = _chrome_cookie_db()
    if not db:
        return None
    try:
        con = sqlite3.connect('file:' + db + '?immutable=1', uri=True)
        try:
            meta = dict(con.execute('select key, value from meta').fetchall()).get('version')
            meta = int(meta) if meta else 0
        except (sqlite3.Error, ValueError):
            meta = 0
        rows = con.execute(
            "select host_key,name,encrypted_value,value from cookies "
            "where host_key like '%bilibili%'"
        ).fetchall()
        con.close()
    except sqlite3.Error:
        return None
    if not rows:
        return None
    pairs = {}
    needs_decrypt = []
    for host, name, enc, plain in rows:
        if plain:
            pairs[name] = plain
        elif enc:
            needs_decrypt.append((name, enc))
    if needs_decrypt:
        try:
            from yt_dlp.cookies import MacChromeCookieDecryptor
            decryptor = MacChromeCookieDecryptor('Chrome', _NullLogger(), meta_version=meta)
            for name, enc in needs_decrypt:
                value = decryptor.decrypt(enc)
                if value:
                    pairs[name] = value
        except Exception:
            pass
    return '; '.join('%s=%s' % (k, v) for k, v in pairs.items()) or None


def bili_api(path, cookie=None, **params):
    url = 'https://api.bilibili.com/' + path + '?' + urlencode(params)
    data = read_json(url, cookie=cookie, referer='https://www.bilibili.com/')
    if data['code']:
        raise RuntimeError('Bilibili returned code ' + str(data['code']))
    return data['data']


def retrieve(url, language=None):
    parsed = urlsplit(url)
    query = parse_qs(parsed.query)
    if parsed.hostname in ('www.bilibili.com', 'bilibili.com', 'm.bilibili.com'):
        match = re.fullmatch(r'/video/(BV[0-9A-Za-z]+)/?', parsed.path)
        if not match:
            raise ValueError('Expected a Bilibili BV video URL')
        bv = match.group(1)
        cookie = bili_cookies()
        pages = bili_api('x/web-interface/view', cookie=cookie, bvid=bv)['pages']
        part = int(query.get('p', ['1'])[0])
        page = next((p for p in pages if p['page'] == part), None)
        if not page:
            raise ValueError('Video part unavailable')
        meta = bili_api('x/player/wbi/v2', cookie=cookie, bvid=bv, cid=page['cid'])
        tracks = meta.get('subtitle', {}).get('subtitles', [])
        for t in sorted(tracks, key=lambda t: str(t.get('lan','')).startswith('ai-')):
            if language and t.get('lan') != language:
                continue
            resource = t.get('subtitle_url', '')
            if resource.startswith('//'):
                resource = 'https:' + resource
            host = urlsplit(resource)
            if host.scheme != 'https' or not (host.hostname or '').endswith(('.hdslb.com','.bilibili.com','.bilivideo.com')):
                continue
            rows = read_json(resource)['body']
            if rows:
                return ([dict(start=r['from'],end=r['to'],text=r['content']) for r in rows], 'bilibili/'+t['lan'])
        raise RuntimeError('Public player returned no usable subtitle for this part/language')
    if parsed.hostname in ('www.youtube.com','youtube.com','m.youtube.com','youtu.be'):
        from youtube_transcript_api import YouTubeTranscriptApi
        vid = query.get('v', [''])[0] if parsed.path == '/watch' else parsed.path.split('/')[-1]
        if not re.fullmatch(r'[A-Za-z0-9_-]{11}',vid):
            raise ValueError('Expected a YouTube video URL')
        tracks = list(YouTubeTranscriptApi().list(vid))

        def rank(t):
            # Manual before auto; requested language first; English next; +en variants.
            auto = 1 if getattr(t, 'is_generated', False) else 0
            lang = (getattr(t, 'language_code', '') or '')
            exact = 0 if (language and lang == language) else 1
            prefer_en = 0 if lang.startswith('en') else 1
            return (auto, exact, prefer_en, lang)

        tracks.sort(key=rank)
        for t in tracks:
            if language and not (t.language_code == language or t.language_code.startswith('en')):
                continue
            return ([dict(start=r.start,end=r.start+r.duration,text=r.text) for r in t.fetch()],
                    'youtube/'+('automatic/' if t.is_generated else 'manual/')+t.language_code)
        raise RuntimeError('No matching YouTube captions')
    raise ValueError('Platform adapter supports YouTube and Bilibili')
