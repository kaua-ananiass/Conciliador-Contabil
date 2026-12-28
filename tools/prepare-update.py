"""Prepare the signed Windows installer and static Tauri update feed."""
import argparse
import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def prepare(notes: str):
    config = json.loads((ROOT/'studio/src-tauri/tauri.conf.json').read_text(encoding='utf-8'))
    version = config['version']
    package = json.loads((ROOT/'studio/package.json').read_text(encoding='utf-8'))
    if version != package['version']:
        raise ValueError('As versões da interface e do instalador devem ser iguais.')
    bundle = ROOT/'studio/src-tauri/target/release/bundle/nsis'
    installers = list(bundle.glob(f'*_{version}_x64-setup.exe'))
    if len(installers) != 1:
        raise ValueError('Instalador da versão atual não encontrado.')
    installer = installers[0]
    signature = Path(str(installer)+'.sig')
    if not signature.is_file() or not signature.read_text().strip():
        raise ValueError('Assinatura obrigatória não encontrada. Compile com a chave de assinatura.')
    target = ROOT/'dist'/f'release-{version}'
    target.mkdir(parents=True, exist_ok=True)
    name = f'Conciliador-Contabil-{version}-Windows-x64-Setup.exe'
    shutil.copy2(installer, target/name)
    shutil.copy2(signature, target/(name+'.sig'))
    manifest = dict(version=version, notes=notes, pub_date=datetime.now(timezone.utc).isoformat(), platforms={
        'windows-x86_64': dict(signature=signature.read_text().strip(),
            url=f'https://github.com/kaua-ananiass/Conciliador-Contabil/releases/download/v{version}/{name}')})
    (target/'latest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    (target/'SHA256SUMS.txt').write_text(hashlib.sha256((target/name).read_bytes()).hexdigest()+'  '+name+'\n',encoding='utf-8')
    return target


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--notes-file',type=Path,required=True)
    args=parser.parse_args()
    print(prepare(args.notes_file.read_text(encoding='utf-8')))
