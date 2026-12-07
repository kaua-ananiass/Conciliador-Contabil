"""Check distributable sources; never print a matched secret or customer value."""
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERNS = {
    'API credential': r'sk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{25,}',
    'GitHub credential': r'(?:gh[pousr]_|github_pat_)[A-Za-z0-9_]{25,}',
    'private key': r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',
    'private server address': r'(?<![\d.])(?:192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3})(?![\d.])',
    'personal Windows path': r'[A-Z]:[\\/]Users[\\/](?!USUARIO|Public|Default|<)[^\\/\s"\']+',
    'runtime tunnel': r'tunnel_[0-9a-f]{20,}',
}
FORBIDDEN = {'.xlsx', '.xls', '.csv', '.sqlite', '.sqlite3', '.db', '.pdf', '.pem', '.key', '.pfx', '.p12', '.dpapi', '.parquet', '.arrow', '.exe', '.dll', '.zip'}

def main():
    try:
        names = subprocess.check_output(['git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z'], cwd=ROOT, stderr=subprocess.DEVNULL).decode().split('\0')
        paths = [ROOT / name for name in names if name]
    except (subprocess.CalledProcessError, FileNotFoundError):
        skip = {'node_modules', 'target', '.git', '.venv', 'audit', '__pycache__', 'dist'}
        paths = []
        for folder, directories, names in os.walk(ROOT, followlinks=False):
            directories[:] = [d for d in directories if d not in skip and not d.startswith('tmp')]
            paths.extend(Path(folder) / name for name in names)
    issues = []
    for path in paths:
        relative = path.relative_to(ROOT).as_posix()
        if path.suffix.lower() in FORBIDDEN or path.name == '.env':
            issues.append((relative, 'runtime or financial file'))
        try:
            source = path.read_text(encoding='utf-8')
        except (UnicodeError, OSError):
            continue
        for kind, pattern in PATTERNS.items():
            if re.search(pattern, source, re.I):
                issues.append((relative, kind))
    for name, kind in issues:
        print(f'FAIL {name}: {kind}')
    print(f'Publication check: {len(paths)} files, {len(issues)} findings.')
    return bool(issues)

if __name__ == '__main__':
    sys.exit(main())
