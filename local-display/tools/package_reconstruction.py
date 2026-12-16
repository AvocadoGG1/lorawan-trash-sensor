"""Hash photo evidence, check Markdown links and package without touching originals."""
from pathlib import Path
import hashlib
import json
import re
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    photos = sorted((ROOT / '.codex-remote-attachments').rglob('*.jpg'))
    if len(photos) != 6:
        raise SystemExit(f'Expected six original photos; found {len(photos)}. Review evidence index.')
    manifest = {
        'scope': 'Supplied original photographs; no electrical or physical measurements',
        'files': [
            {'path': p.relative_to(ROOT).as_posix(), 'bytes': p.stat().st_size,
             'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
            for p in photos
        ],
    }
    (ROOT / 'recovery/EVIDENCE_MANIFEST.json').write_text(
        json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    docs = list(ROOT.glob('*.md')) + list((ROOT / 'model').glob('*.md')) + list((ROOT / 'recovery').glob('*.md'))
    broken = []
    for doc in docs:
        for link in re.findall(r'\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
            if '://' in link or link.startswith('#'):
                continue
            if not (doc.parent / link.split('#')[0]).exists():
                broken.append(f'{doc.name}: {link}')
    if broken:
        raise SystemExit('Broken local links:\n' + '\n'.join(broken))
    paths = list(ROOT.glob('*.md'))
    for folder in ('model', 'recovery', 'firmware', 'tools', 'tests', '.codex-remote-attachments'):
        paths.extend(p for p in (ROOT / folder).rglob('*')
                     if p.is_file() and '__pycache__' not in p.parts)
    archive = ROOT / 'recreation_package.zip'
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as out:
        for path in sorted(paths):
            out.write(path, path.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(archive) as check:
        assert check.testzip() is None, 'ZIP CRC verification failed'
        count = len(check.namelist())
    print(f'PASS: {len(photos)} photo hashes, {len(docs)} Markdown documents, {count} ZIP entries')
    print(f'Archive: {archive} ({archive.stat().st_size:,} bytes)')


if __name__ == '__main__':
    main()
