"""Encrypt or decrypt a class schedule for docs/schedule/.
  encrypt: python schedule_crypt.py encrypt schedule.json LINK_FILE   (makes LINK_FILE with a new key if it is missing)
  decrypt: python schedule_crypt.py decrypt LINK_FILE > schedule.json
The key lives only in the link. Never commit a link file or an unencrypted schedule."""
import base64, hashlib, json, os, pathlib, sys
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
BASE = 'https://swipewise-app.github.io/schedule/#k='
DIR = pathlib.Path(__file__).resolve().parent.parent / 'docs/schedule/d'
AAD = b'classes-v1'
b64 = lambda b: base64.urlsafe_b64encode(b).decode().rstrip('=')
def key_of(p):
    k = base64.urlsafe_b64decode(pathlib.Path(p).read_text().strip().split('#k=')[1] + '==')
    assert len(k) == 16
    return k
path = lambda k: DIR / (hashlib.sha256(b'classes-id' + k).hexdigest()[:24] + '.bin')
def main():
    if sys.argv[1] == 'encrypt':
        src, link = sys.argv[2:4]
        if not os.path.exists(link):
            fd = os.open(link, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, 'w') as f: f.write(BASE + b64(os.urandom(16)))
        k = key_of(link)
        d = json.dumps(json.load(open(src)), separators=(',', ':')).encode()
        d += b' ' * (-len(d) % 4096)                      # hide the real length
        iv = os.urandom(12)                               # fresh for every version
        DIR.mkdir(exist_ok=True); path(k).write_bytes(iv + AESGCM(k).encrypt(iv, d, AAD))
        print('wrote', path(k).name, path(k).stat().st_size, 'bytes')
    else:
        k = key_of(sys.argv[2]); b = path(k).read_bytes()
        print(json.dumps(json.loads(AESGCM(k).decrypt(b[:12], b[12:], AAD)), ensure_ascii=False, indent=1))
if __name__ == '__main__': main()
