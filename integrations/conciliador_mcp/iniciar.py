"""Iniciador com configuração opcional protegida por DPAPI no Windows local."""
import argparse
import getpass
import os
import re
import socket
from pathlib import Path
import subprocess
import sys
from credenciais import carregar, salvar

ROOT=Path(__file__).resolve().parent
DEFAULT_TUNNEL=''


def localizar_cliente(explicito='',salvo=''):
    bundled=Path(getattr(sys,'_MEIPASS',ROOT))/'tunnel-client-runtime-cloudflared.exe'
    candidates=[Path(explicito)] if explicito else []
    if getattr(sys,'frozen',False) and bundled.is_file():candidates.append(bundled)
    if salvo:candidates.append(Path(salvo))
    if not explicito:candidates+=list((Path.home()/'Downloads').glob('tunnel-client*/tunnel-client*.exe'))
    client=next((p for p in candidates if p.is_file()),None)
    if not client:raise RuntimeError('Cliente não encontrado. Use --cliente "C:\\caminho\\tunnel-client-runtime-cloudflared.exe".')
    return client.resolve()


def conferir_porta():
    with socket.socket() as check:
        check.settimeout(1)
        if check.connect_ex(('127.0.0.1',8080))==0:
            raise RuntimeError('A porta 8080 já está em uso. Se o túnel anterior estiver aberto, encerre-o com Ctrl+C antes de iniciar outra instância.')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--testar',action='store_true')
    parser.add_argument('--cliente',default='')
    parser.add_argument('--salvar','--configurar',dest='configurar',action='store_true',help='Informar e salvar as credenciais com proteção do Windows.')
    args=parser.parse_args()
    if args.testar and args.configurar:parser.error('Use --salvar sem --testar para salvar também a chave do túnel.')
    if not args.testar:conferir_porta()
    print('Conciliador MCP — acesso somente leitura')
    try:previous=carregar()
    except RuntimeError:
        if not args.configurar:raise
        previous=None
    automatic=bool(previous and not args.configurar)
    # A portable executable must save the first setup without requiring CLI flags.
    if getattr(sys,'frozen',False) and previous is None:args.configurar=True
    data=dict(previous or {})
    if automatic:
        print('Usando a configuração protegida salva neste usuário do Windows.')
    else:
        print('As senhas serão protegidas pelo Windows e salvas somente neste PC.' if args.configurar else 'Para salvar e iniciar sem perguntas nas próximas vezes, use --salvar.')
        for key,label,default in [('host','Servidor PostgreSQL','127.0.0.1'),('port','Porta','5432'),('dbname','Banco','ALTERDATA_PACK'),('user','Usuário do banco','conciliador_leitura')]:
            value=data.get(key) or default
            data[key]=input(f'{label} [{value}]: ').strip() or value
        data['password']=getpass.getpass('Senha do PostgreSQL (não aparece): ')
    if not data.get('password'):raise RuntimeError('Informe a senha do PostgreSQL.')
    for key,env in [('host','ADEN_DB_HOST'),('port','ADEN_DB_PORT'),('dbname','ADEN_DB_NAME'),('user','ADEN_DB_USER'),('password','ADEN_DB_PASSWORD')]:
        os.environ[env]=data[key]
    try:
        from servidor import testar_conexao,consultar_notas
        status=testar_conexao()
        if not status['transacao_somente_leitura'] or not all(status['fontes'].values()):
            raise RuntimeError('Fiscal/Contábil indisponível ou acesso somente leitura não confirmado.')
        print('Conexão confirmada: Contábil e Fiscal, transação somente leitura.')
        if args.testar:
            company=input('Código da empresa para conferir [292]: ').strip() or '202'
            number=input('Número da nota de entrada [137762]: ').strip() or '137762'
            result=consultar_notas(int(company),number)
            data=result['resultado']
            print(f"Empresa: {data['company_name']} — {data['total_count']} registro(s).")
            for note in data['notes']:
                amount=note.get('amount_cents')
                value=('R$ '+f'{amount/100:,.2f}'.replace(',','X').replace('.',',').replace('X','.')) if amount is not None else 'sem valor'
                print(f"Nota {note['number']} | {note['supplier']} | {value} | {note['source_table']}")
            return
        client=localizar_cliente(args.cliente,data.get('cliente',''))
        if not automatic:
            default_tunnel=data.get('tunnel') or DEFAULT_TUNNEL
            data['tunnel']=input(f'Identificador do túnel [{default_tunnel}]: ').strip() or default_tunnel
            data['api_key']=getpass.getpass('Chave de execução OpenAI (não aparece): ')
        tunnel=data['tunnel']
        if not re.fullmatch(r'tunnel_(?:[a-z0-9]{4}_)?[a-z0-9]{32}',tunnel):raise RuntimeError('Identificador de túnel inválido.')
        if not data.get('api_key'):raise RuntimeError('Informe a chave de execução da OpenAI.')
        data['cliente']=str(client)
        os.environ['CONTROL_PLANE_API_KEY']=data['api_key']
        if args.configurar:
            path=salvar(data)
            print(f'Configuração protegida salva em: {path}')
        environment=os.environ.copy()
        environment.pop('MCP_SERVER_URL',None)
        environment.pop('TUNNEL_CLIENT_PROFILE',None)
        environment.pop('TUNNEL_CLIENT_CONFIG',None)
        environment.pop('TUNNEL_CLIENT_PROFILE_FILE',None)
        environment['PYTHONUTF8']='1'
        environment['PYTHONUNBUFFERED']='1'
        # Forward slashes and explicit quotes also work with the runtime's command parser on Windows.
        command=comando_servidor()
        print('Iniciando o túnel. Deixe esta janela aberta. Ctrl+C encerra.')
        print('Verificação local: http://127.0.0.1:8080/readyz')
        completed=subprocess.run([str(client.resolve()),'run','--control-plane.tunnel-id',tunnel,
            '--control-plane.api-key','env:CONTROL_PLANE_API_KEY',
            '--mcp.command',command,'--health.listen-addr','127.0.0.1:8080'],env=environment,cwd=ROOT)
        if completed.returncode:raise RuntimeError(f'O cliente encerrou com código {completed.returncode}. Confira a mensagem acima.')
    finally:
        os.environ.pop('ADEN_DB_PASSWORD',None)
        os.environ.pop('CONTROL_PLANE_API_KEY',None)


def comando_servidor():
    executable=Path(sys.executable).as_posix()
    if getattr(sys,'frozen',False):return f'"{executable}" --servidor'
    return f'"{executable}" "{(ROOT/"servidor.py").as_posix()}"'


if __name__=='__main__':
    try:main()
    except KeyboardInterrupt:print('\nEncerrado.')
    except Exception as error:
        print(f'Não foi possível iniciar: {error}',file=sys.stderr)
        sys.exit(1)
