"""Keeps songs/songs.json (the list the game Përbindëshi Yt shows in Këngët) in step with our YouTube channel.

Runs by itself on GitHub every 3 hours (.github/workflows/songs.yml).
 - a new video on the channel goes to the top, with its picture; Shorts are left out
 - a video that was deleted, made private or closed for embedding moves to "off", and comes back if it opens again
To change a name in the game, change its "n" in songs/songs.json.
"""
import datetime, io, json, pathlib, re, sys, urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

CHANNEL = 'UCthRMzvjR4ivFcXatq8Sw1w'
HOME = pathlib.Path(__file__).parent / 'songs'
ID = re.compile(r'[\w-]{11}')


def get(url):
    with urllib.request.urlopen(url, timeout=30) as r:
        return r.read()


def clean(title):
    """'Macja Ndjek Miun 🐾 Këngë me Vrap për Fëmijë' -> 'Macja Ndjek Miun'"""
    t = re.split(r'[|#\U0001F000-\U0001FFFF\u2600-\u27BF]|\.\s|[.\s]+(?:K[eë]ng[eë] p[eë]r f[eë]mij)', title.strip(), maxsplit=1, flags=re.I)[0]
    t = re.sub(r'\s+([?!])', r'\1', ' '.join(t.split())).strip(' .-–:')
    t = t or ' '.join(title.split())
    return t if len(t) <= 44 else t[:44].rsplit(' ', 1)[0]


def channel_videos():
    ns = {'a': 'http://www.w3.org/2005/Atom', 'yt': 'http://www.youtube.com/xml/schemas/2015'}
    for e in ET.fromstring(get('https://www.youtube.com/feeds/videos.xml?channel_id=' + CHANNEL)).findall('a:entry', ns):
        v, link = e.findtext('yt:videoId', '', ns), e.find('a:link', ns)
        if ID.fullmatch(v) and '/shorts/' not in (link.get('href') if link is not None else ''):
            yield v, e.findtext('a:title', '', ns)


def opens(v):
    """True or False; None when YouTube gave no clear answer."""
    try:
        get('https://www.youtube.com/oembed?format=json&url=' + urllib.parse.quote('https://www.youtube.com/watch?v=' + v))
        return True
    except urllib.error.HTTPError as e:
        return False if e.code in (401, 403, 404) else None
    except OSError:
        return None


def picture(v):
    from PIL import Image
    try:
        jpg = get(f'https://i.ytimg.com/vi/{v}/hq720.jpg')
    except urllib.error.HTTPError:  # the small one is always there
        jpg = get(f'https://i.ytimg.com/vi/{v}/mqdefault.jpg')
    im = Image.open(io.BytesIO(jpg)).convert('RGB')
    im.resize((400, 225), Image.LANCZOS).save(HOME / f'{v}.webp', 'WEBP', quality=72, method=6)


def main():
    file = HOME / 'songs.json'
    old = file.read_text(encoding='utf-8')
    d = json.loads(old)
    songs, off = d['songs'], d['off']

    known = {x['v'] for x in songs + off}
    fresh = [(v, t) for v, t in channel_videos() if v not in known]
    for v, t in reversed(fresh):  # the newest ends on top
        if opens(v):
            picture(v)
            songs.insert(0, {'v': v, 'n': clean(t)})
            print('new:', v, clean(t))

    state = {x['v']: opens(x['v']) for x in songs + off}
    gone = [x for x in songs if state[x['v']] is False]
    if len(gone) > 5:
        sys.exit(f'{len(gone)} songs closed at once; that looks like a YouTube problem, nothing was changed')
    back = [x for x in off if state[x['v']]]
    for x in gone: print('off:', x['v'], x['n'])
    for x in back: print('back:', x['v'], x['n'])
    d['songs'] = [x for x in songs if x not in gone] + back
    d['off'] = [x for x in off if x not in back] + gone
    # one change a month, because GitHub stops timed jobs in a repository that is quiet for 60 days
    d['checked'] = datetime.date.today().strftime('%Y-%m')

    new = json.dumps(d, ensure_ascii=False, indent=1) + '\n'
    if new != old:
        file.write_text(new, encoding='utf-8', newline='\n')
    print(len(d['songs']), 'songs,', 'changed' if new != old else 'no change')


if __name__ == '__main__':
    main()
