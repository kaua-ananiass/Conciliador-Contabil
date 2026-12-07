"""Janela e bandeja do conector. A interface nunca escreve no banco Alterdata."""
import os
import queue
import re
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox
from urllib.request import build_opener, ProxyHandler

from credenciais import carregar, salvar
from iniciar import DEFAULT_TUNNEL, ROOT, comando_servidor, conferir_porta, localizar_cliente

BG = '#050B14'
CARD = '#101D28'
TEXT = '#E2E8F0'
MUTED = '#93A8B9'
GREEN = '#34D399'

TOOL_LABELS = {
    'testar_conexao': ('Verificar conexão', 'Confere o acesso ao banco e a versão do conector.'),
    'consultar_empresas': ('Empresas', 'Pesquisa empresas por código, nome ou CNPJ.'),
    'consultar_contas': ('Plano de contas', 'Consulta códigos, classificações e descrições das contas.'),
    'consultar_notas': ('Notas fiscais de entrada e saída', 'Consulta por empresa e período; número e participante opcionais.'),
    'consultar_notas_saida': ('Notas de saída · NF-e e NFC-e', 'Consulta saídas por empresa e período, sem exigir número ou cliente.'),
    'consultar_fornecedores': ('Fornecedores', 'Encontra fornecedores com notas de entrada e serviços tomados.'),
    'consultar_lancamentos': ('Lançamentos contábeis', 'Consulta por empresa, período, documento, histórico ou conta.'),
    'listar_schemas': ('Schemas autorizados', 'Descobre os esquemas disponíveis no escopo da empresa.'),
    'listar_tabelas': ('Tabelas e views', 'Lista as fontes autorizadas sem filtro comercial obrigatório.'),
    'descrever_tabela': ('Estrutura das tabelas', 'Colunas, tipos, precisão, nulabilidade e chaves.'),
    'consultar_tabela': ('Consulta integral', 'Todos os campos autorizados, filtros opcionais e paginação.'),
    'consultar_registro': ('Registro completo', 'Localiza pela chave primária, inclusive composta.'),
    'contar_registros': ('Contagem de registros', 'Mede o volume antes de extrair.'),
    'executar_select': ('SQL de leitura', 'SELECT com parser, escopo obrigatório, JOINs e agregações.'),
    'exportar_dados': ('Exportar dados', 'CSV, JSON e Parquet em snapshot único, criptografados e temporários.'),
    'ler_exportacao': ('Recuperar exportação', 'Entrega o arquivo pelo canal autenticado do MCP, com expiração.'),
    'consultar_indices': ('Índices', 'Consulta índices existentes sem modificá-los.'),
    'consultar_relacionamentos': ('Relacionamentos', 'Distingue FKs declaradas de vínculos configurados.'),
    'consultar_dicionario': ('Dicionário de campos', 'Comentários reais e convenções do conector.'),
    'listar_exercicios': ('Exercícios disponíveis', 'Períodos realmente armazenados, sem data padrão.'),
    'consultar_xml': ('XML fiscal', 'Recupera o conteúdo autorizado sem interpretar entidades externas.'),
}


def catalogo_ferramentas():
    """Lê o registro do mesmo servidor que o executável disponibiliza ao túnel."""
    import asyncio
    from servidor import mcp
    tools = asyncio.run(mcp.list_tools())
    return [dict(name=tool.name,
                 title=TOOL_LABELS.get(tool.name, (tool.name, tool.description or ''))[0],
                 description=TOOL_LABELS.get(tool.name, (tool.name, tool.description or ''))[1],
                 readonly=bool(tool.annotations and tool.annotations.readOnlyHint)) for tool in tools]


def validar(data):
    for key in ('host', 'port', 'dbname', 'user', 'password', 'tunnel', 'api_key'):
        if not data.get(key):
            raise ValueError('Preencha todos os campos da conexão.')
    if not data['port'].isdigit() or not 1 <= int(data['port']) <= 65535:
        raise ValueError('Informe uma porta válida.')
    if not re.fullmatch(r'tunnel_(?:[a-z0-9]{4}_)?[a-z0-9]{32}', data['tunnel']):
        raise ValueError('Identificador do túnel inválido.')


def ambiente(data):
    env = os.environ.copy()
    for key in ('MCP_SERVER_URL', 'TUNNEL_CLIENT_PROFILE', 'TUNNEL_CLIENT_CONFIG', 'TUNNEL_CLIENT_PROFILE_FILE'):
        env.pop(key, None)
    for key, name in [('host', 'ADEN_DB_HOST'), ('port', 'ADEN_DB_PORT'), ('dbname', 'ADEN_DB_NAME'),
                      ('user', 'ADEN_DB_USER'), ('password', 'ADEN_DB_PASSWORD'), ('api_key', 'CONTROL_PLANE_API_KEY')]:
        env[name] = data[key]
    env.update(PYTHONUTF8='1', PYTHONUNBUFFERED='1')
    return env


def conferir_banco(data):
    import psycopg2
    con = psycopg2.connect(**{k: data[k] for k in ('host', 'port', 'dbname', 'user', 'password')},
        connect_timeout=5, application_name='ConciliadorMCP-interface-leitura',
        options='-c default_transaction_read_only=on -c statement_timeout=10000 -c lock_timeout=3000')
    try:
        con.set_session(readonly=True, autocommit=False)
        with con.cursor() as cur:
            cur.execute("SELECT current_setting('transaction_read_only'),to_regclass('wphd.empresa')::text,to_regclass('wcont.contas')::text,to_regclass('wfiscal.fornec')::text")
            readonly, *sources = cur.fetchone()
            if readonly != 'on' or not all(sources):
                raise ValueError('Acesso ao Fiscal/Contábil somente leitura não confirmado.')
        try:
            from universal.database import verify_role
            from universal.policy import Policy
            policy=Policy();verify_role(con,require_readonly=policy.require_readonly_role)
            label='principal dedicado de leitura' if policy.require_readonly_role else 'conta atual em sessão somente leitura'
            return dict(universal=True,modo=policy.access_mode,aviso='Consultas universais habilitadas: '+label+'.')
        except ValueError as error:
            return dict(universal=False,modo='bloqueado',aviso=str(error))
    finally:
        con.rollback()
        con.close()


def protegido(error, data):
    text = str(error)
    for key in ('password', 'api_key'):
        if data.get(key):
            text = text.replace(data[key], '[omitido]')
    return text[:600]


def icone(connected=False):
    from PIL import Image, ImageDraw
    image = Image.new('RGBA', (64, 64))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((3, 3, 61, 61), radius=17, fill=BG)
    draw.line((22, 40, 42, 22), fill='#7DD3FC', width=9)
    draw.rounded_rectangle((12, 30, 33, 51), radius=7, fill=GREEN if connected else '#7DD3FC')
    draw.rounded_rectangle((31, 12, 52, 33), radius=7, fill=GREEN if connected else '#7DD3FC')
    return image


def area_util(root):
    """Respeita a área do monitor sem sobrepor a barra de tarefas do Windows."""
    try:
        import ctypes
        from ctypes import wintypes
        rect = wintypes.RECT()
        if ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(rect), 0):
            return rect.left, rect.top, rect.right, rect.bottom
    except (AttributeError, OSError):
        pass
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


class Conector:
    def __init__(self, root):
        self.root = root
        self.events = queue.Queue()
        self.cancel = threading.Event()
        self.worker = None
        self.connected = False
        self.closing = False
        self.tray = None
        self.data = {}
        self.settings = None
        self.tools = []
        self.tools_count = tk.StringVar(value='Ferramentas no ChatGPT')
        self.tools_hint = tk.StringVar(value='Conecte para conferir as ferramentas deste conector.')
        self.state = tk.StringVar(value='Desconectado')
        self.detail = tk.StringVar(value='Conecte para consultar o Fiscal e o Contábil pelo ChatGPT.')
        self.notice = tk.StringVar(value='')
        root.title('Conciliador MCP')
        root.configure(bg=BG)
        from PIL import ImageTk
        self.window_icon = ImageTk.PhotoImage(icone())
        root.iconphoto(True, self.window_icon)
        root.resizable(False, False)
        root.geometry('520x500')
        root.update_idletasks()
        left, top, right, bottom = area_util(root)
        root.geometry(f'+{left+(right-left-520)//2}+{top+max(0,(bottom-top-540)//2)}')
        root.protocol('WM_DELETE_WINDOW', self.hide)
        root.bind('<Unmap>', self.minimized)
        body = tk.Frame(root, bg=BG, padx=30, pady=26)
        body.pack(fill='both', expand=True)
        tk.Label(body, text='CONCILIADOR  /  CONECTOR MCP', fg='#7DD3FC', bg=BG,
                 font=('Segoe UI', 9, 'bold')).pack(anchor='w')
        tk.Label(body, text='Seu banco, conectado.', fg=TEXT, bg=BG,
                 font=('Segoe UI', 22, 'bold')).pack(anchor='w', pady=(8, 20))
        card = tk.Frame(body, bg=CARD, padx=18, pady=16)
        card.pack(fill='x')
        row = tk.Frame(card, bg=CARD)
        row.pack(fill='x')
        self.dot = tk.Label(row, text='●', fg=MUTED, bg=CARD, font=('Segoe UI', 13))
        self.dot.pack(side='left', padx=(0, 8))
        tk.Label(row, textvariable=self.state, fg=TEXT, bg=CARD,
                 font=('Segoe UI', 12, 'bold')).pack(side='left')
        tk.Label(card, textvariable=self.detail, wraplength=365, justify='left',
                 fg=MUTED, bg=CARD, font=('Segoe UI', 10)).pack(anchor='w', pady=(9, 0))
        self.button = self.make_button(body, 'Conectar', self.toggle, primary=True)
        self.button.pack(fill='x', pady=(18, 10))
        tools_panel = tk.Frame(body, bg=BG)
        tools_panel.pack(fill='x', pady=(2, 14))
        tk.Label(tools_panel, textvariable=self.tools_count, fg=TEXT, bg=BG,
                 font=('Segoe UI', 11, 'bold')).pack(anchor='w')
        tk.Label(tools_panel, textvariable=self.tools_hint, fg=MUTED, bg=BG,
                 font=('Segoe UI', 9), wraplength=550, justify='left').pack(anchor='w', pady=(4, 7))
        self.tools_view = tk.Frame(tools_panel, bg=BG)
        self.tools_canvas = tk.Canvas(self.tools_view, height=310, bg=BG, highlightthickness=0)
        self.tools_scroll = tk.Scrollbar(self.tools_view, orient='vertical', command=self.tools_canvas.yview,
                                        width=10, bg=CARD, troughcolor=BG, relief='flat', borderwidth=0)
        self.tools_canvas.configure(yscrollcommand=self.tools_scroll.set)
        self.tools_scroll.pack(side='right', fill='y')
        self.tools_canvas.pack(side='left', fill='both', expand=True)
        self.tools_inner = tk.Frame(self.tools_canvas, bg=BG)
        self.tools_window = self.tools_canvas.create_window((0, 0), window=self.tools_inner, anchor='nw')
        self.tools_inner.bind('<Configure>', lambda _: self.tools_canvas.configure(scrollregion=self.tools_canvas.bbox('all')))
        self.tools_canvas.bind('<Configure>', lambda e: self.tools_canvas.itemconfigure(self.tools_window, width=e.width))
        self.tools_canvas.bind('<MouseWheel>', self.scroll_tools)
        actions = tk.Frame(body, bg=BG)
        actions.pack(fill='x')
        self.config_button = self.make_button(actions, 'Configurações', self.configure)
        self.config_button.pack(side='left')
        self.make_button(actions, 'Ocultar na bandeja  ↘', self.hide).pack(side='right')
        self.make_button(body, 'Sair', self.quit).pack(anchor='e', pady=(9, 0))
        tk.Label(body, textvariable=self.notice, fg=MUTED, bg=BG, wraplength=420,
                 font=('Segoe UI', 9), justify='left').pack(anchor='w', pady=(16, 0))
        try:
            self.data = carregar() or {}
        except RuntimeError as error:
            self.notice.set(str(error))
        self.start_tray()
        root.after(100, self.poll)
        if '--configurar' in sys.argv or '--salvar' in sys.argv:
            root.after(200, self.configure)
        if '--testar' in sys.argv:
            root.after(200, self.test_database)

    def make_button(self, parent, text, command, primary=False):
        return tk.Button(parent, text=text, command=command, font=('Segoe UI', 11 if primary else 9, 'bold' if primary else 'normal'),
            bg=GREEN if primary else CARD, fg=BG if primary else TEXT, activebackground='#6EE7B7' if primary else '#1B3040',
            activeforeground=BG if primary else TEXT, disabledforeground=MUTED,
            relief='flat', borderwidth=0, padx=14, pady=11 if primary else 9, cursor='hand2')

    def scroll_tools(self, event):
        bounds = self.tools_canvas.bbox('all')
        if bounds and bounds[3] > self.tools_canvas.winfo_height():
            self.tools_canvas.yview_scroll(-1 if event.delta > 0 else 1, 'units')
        return 'break'

    def show_tools(self, tools):
        self.tools = tools
        for child in self.tools_inner.winfo_children():
            child.destroy()
        for tool in tools:
            row = tk.Frame(self.tools_inner, bg=CARD, padx=12, pady=5)
            row.pack(fill='x', pady=(0, 4))
            title = tk.Label(row, text=tool['title'], fg=TEXT, bg=CARD, anchor='w',
                             font=('Segoe UI', 10, 'bold'))
            title.pack(fill='x')
            description = tk.Label(row, text=tool['description'], fg=MUTED, bg=CARD, anchor='w',
                                   wraplength=490, justify='left', font=('Segoe UI', 9))
            description.pack(fill='x')
            for widget in (row, title, description):
                widget.bind('<MouseWheel>', self.scroll_tools)
        self.tools_count.set(f'{len(tools)} ferramentas disponíveis neste conector')
        self.tools_hint.set('Use pelo ChatGPT. Se alguma não aparecer lá, atualize a conexão do aplicativo.')
        self.tools_view.pack(fill='x')
        left, top, right, bottom = area_util(self.root)
        height = min(800, bottom - top - 50)
        self.tools_canvas.configure(height=max(100, height - 490))
        x = max(left, min(self.root.winfo_x(), right - 640))
        y = max(top, min(self.root.winfo_y(), bottom - height - 40))
        self.root.geometry(f'620x{height}+{x}+{y}')
        self.tools_canvas.yview_moveto(0)

    def start_tray(self):
        import pystray
        self.tray = pystray.Icon('ConciliadorMCP', icone(), 'Conciliador MCP · Desconectado',
            menu=pystray.Menu(
                pystray.MenuItem('Abrir', lambda *_: self.events.put(('show', None)), default=True),
                pystray.MenuItem('Conectar / desconectar', lambda *_: self.events.put(('toggle', None))),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem('Sair', lambda *_: self.events.put(('quit', None)))))
        def run():
            try:
                self.tray.run()
            except Exception:
                self.events.put(('tray_error', None))
        threading.Thread(target=run, daemon=True).start()

    def show(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def hide(self):
        if self.tray and self.tray.visible:
            self.root.withdraw()
        else:
            self.notice.set('Não foi possível ocultar na bandeja. Use Sair para encerrar.')

    def minimized(self, event):
        if event.widget == self.root and self.root.state() == 'iconic':
            self.hide()

    def configure(self):
        if self.worker and self.worker.is_alive():
            self.notice.set('Desconecte antes de alterar as configurações.')
            return
        if self.settings and self.settings.winfo_exists():
            self.settings.lift()
            return
        win = self.settings = tk.Toplevel(self.root)
        win.title('Configurar conexão')
        win.configure(bg=BG)
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()
        form = tk.Frame(win, bg=BG, padx=24, pady=20)
        form.pack(fill='both', expand=True)
        tk.Label(form, text='Configuração da conexão', fg=TEXT, bg=BG, font=('Segoe UI', 16, 'bold')).pack(anchor='w', pady=(0, 14))
        fields = {}
        definitions = [('host', 'Servidor PostgreSQL', '127.0.0.1'), ('port', 'Porta', '5432'),
            ('dbname', 'Banco de dados', 'ALTERDATA_PACK'), ('user', 'Usuário PostgreSQL', 'postgres'),
            ('password', 'Senha do PostgreSQL', ''), ('tunnel', 'Identificador do túnel', DEFAULT_TUNNEL),
            ('api_key', 'Chave de execução OpenAI', '')]
        for key, label, default in definitions:
            tk.Label(form, text=label, fg=MUTED, bg=BG, font=('Segoe UI', 9)).pack(anchor='w', pady=(5, 3))
            field = tk.Entry(form, width=54, bg=CARD, fg=TEXT, insertbackground=GREEN,
                relief='flat', font=('Segoe UI', 10), show='●' if key in ('password', 'api_key') else '')
            field.insert(0, self.data.get(key, default))
            field.pack(fill='x', ipady=7)
            fields[key] = field
        tk.Label(form, text='As credenciais ficam protegidas pelo Windows neste usuário.', fg=MUTED,
                 bg=BG, font=('Segoe UI', 9)).pack(anchor='w', pady=(12, 12))
        def save():
            data = {key: field.get() if key in ('password', 'api_key') else field.get().strip() for key, field in fields.items()}
            try:
                validar(data)
                salvar(data)
            except Exception as error:
                messagebox.showerror('Não foi possível salvar', protegido(error, data), parent=win)
                return
            self.data = data
            self.notice.set('Configuração salva. Clique em Conectar.')
            win.destroy()
        self.make_button(form, 'Salvar configuração', save, primary=True).pack(fill='x')

    def test_database(self):
        if not self.data:
            self.configure()
            return
        if self.worker and self.worker.is_alive():
            return
        data = dict(self.data)
        def run():
            try:
                status=conferir_banco(data)
                self.events.put(('tested', status))
            except Exception as error:
                self.events.put(('error', protegido(error, data)))
        self.worker = threading.Thread(target=run, daemon=True)
        self.state.set('Verificando banco…')
        self.button.configure(state='disabled')
        self.worker.start()

    def toggle(self):
        if self.worker and self.worker.is_alive():
            self.cancel.set()
            self.state.set('Desconectando…')
            self.button.configure(state='disabled')
            return
        if not self.data:
            self.configure()
            return
        self.cancel.clear()
        self.connected = False
        if self.tools:
            self.tools_count.set(f'{len(self.tools)} ferramentas · aguardando conexão')
        self.state.set('Conectando…')
        self.detail.set('Verificando o banco e iniciando o túnel seguro.')
        self.notice.set('')
        self.button.configure(text='Cancelar', state='normal')
        self.config_button.configure(state='disabled')
        self.worker = threading.Thread(target=self.connect, args=(dict(self.data),), daemon=True)
        self.worker.start()

    def connect(self, data):
        process = None
        job = None
        try:
            validar(data)
            conferir_porta()
            database_status=conferir_banco(data)
            if self.cancel.is_set():
                return
            tools = catalogo_ferramentas()
            for item in tools:
                item['universal_ready']=database_status['universal']
                item['access_mode']=database_status['modo']
                item['access_notice']=database_status['aviso']
            if not tools:
                raise RuntimeError('O servidor não disponibilizou ferramentas. Confira a versão do conector.')
            if self.cancel.is_set():
                return
            client = localizar_cliente(salvo=data.get('cliente', ''))
            # The job closes the runtime AND its stdio server, including when this UI crashes.
            import win32api, win32job
            job = win32job.CreateJobObject(None, '')
            limits = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
            limits['BasicLimitInformation']['LimitFlags'] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, limits)
            process = subprocess.Popen([str(client), 'run', '--control-plane.tunnel-id', data['tunnel'],
                '--control-plane.api-key', 'env:CONTROL_PLANE_API_KEY', '--mcp.command', comando_servidor(),
                '--health.listen-addr', '127.0.0.1:8080'], env=ambiente(data), cwd=ROOT,
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding='utf-8', errors='replace', creationflags=subprocess.CREATE_NO_WINDOW)
            win32job.AssignProcessToJobObject(job, int(process._handle))
            lines = queue.Queue()
            def read():
                try:
                    for line in process.stdout:
                        lines.put(line)
                except (OSError, ValueError):
                    pass
            reader = threading.Thread(target=read, daemon=True)
            reader.start()
            opener = build_opener(ProxyHandler({}))
            ready = False
            remote = False
            start = time.monotonic()
            last_problem = ''
            while not self.cancel.wait(.25):
                while not lines.empty():
                    line = lines.get_nowait()
                    # Never put runtime logs or credentials in the interface or on disk.
                    if 'tunnel metadata fetched' in line:
                        remote = True
                    if 'ERROR' in line or 'level=error' in line:
                        last_problem = 'O túnel informou um erro. Confira a chave e a conexão com a OpenAI.'
                        if ready:
                            ready = False
                            self.events.put(('warning', last_problem))
                if process.poll() is not None:
                    if not self.cancel.is_set():
                        raise RuntimeError(last_problem or f'O túnel encerrou (código {process.returncode}). Confira a configuração e tente conectar novamente.')
                    break
                if not ready:
                    try:
                        with opener.open('http://127.0.0.1:8080/readyz', timeout=.5) as response:
                            healthy = response.status == 200
                        if healthy and remote and not last_problem:
                            ready = True
                            self.events.put(('connected', tools))
                    except Exception:
                        pass
                if not ready and time.monotonic() - start > 45:
                    raise RuntimeError(last_problem or 'O túnel não confirmou a conexão com a OpenAI. Confira a internet, o identificador e a chave de execução.')
        except Exception as error:
            if not self.cancel.is_set():
                self.events.put(('error', protegido(error, data)))
        finally:
            if job is not None:
                job.Close()
            if process is not None:
                if process.poll() is None:
                    process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                if process.stdout:
                    process.stdout.close()
            self.events.put(('stopped', None))

    def poll(self):
        while not self.events.empty():
            event, value = self.events.get_nowait()
            if event == 'show': self.show()
            elif event == 'toggle': self.toggle()
            elif event == 'quit': self.quit()
            elif event == 'tray_error':
                self.show()
                self.notice.set('Ícone da bandeja indisponível. Mantenha esta janela aberta.')
            elif event == 'tested':
                self.state.set('Banco verificado')
                self.detail.set('Fiscal e Contábil disponíveis. Acesso somente leitura confirmado.')
                self.button.configure(state='normal')
                if value:self.notice.set(value['aviso'])
            elif event == 'connected':
                self.connected = True
                self.show_tools(value)
                if value and not value[0].get('universal_ready',False):
                    self.tools_count.set('7 disponíveis · 14 aguardando configuração de acesso')
                    self.tools_hint.set(value[0].get('access_notice','Confira a política de acesso e a conta configurada.'))
                elif value:
                    self.tools_hint.set(value[0].get('access_notice','Consultas universais habilitadas.')+' Atualize a conexão no ChatGPT para reconhecer as 21 ferramentas.')
                self.state.set('Conectado')
                self.detail.set('Fiscal e Contábil disponíveis pelo túnel. Você pode ocultar esta janela.')
                self.button.configure(text='Desconectar', state='normal')
                self.dot.configure(fg=GREEN)
                self.tray.icon = icone(True)
                self.tray.title = 'Conciliador MCP · Conectado'
            elif event in ('error', 'warning'):
                self.connected = False
                if self.tools:
                    self.tools_count.set(f'{len(self.tools)} ferramentas · conexão indisponível')
                self.state.set('Não foi possível conectar' if event == 'error' else 'Verifique a conexão')
                self.detail.set(value)
                self.dot.configure(fg='#FBBF24')
                self.button.configure(text='Conectar', state='normal')
                self.notice.set('Abra Configurações para revisar o acesso, se necessário.')
            elif event == 'stopped':
                self.connected = False
                if self.tools:
                    self.tools_count.set(f'{len(self.tools)} ferramentas · desconectado')
                    self.tools_hint.set('Lista do conector. Conecte novamente para usar pelo ChatGPT.')
                if self.cancel.is_set():
                    self.state.set('Desconectado')
                    self.detail.set('A conexão foi encerrada. Clique em Conectar para iniciar novamente.')
                    self.notice.set('')
                self.button.configure(text='Conectar', state='normal')
                self.config_button.configure(state='normal')
                self.dot.configure(fg=MUTED)
                self.tray.icon = icone()
                self.tray.title = 'Conciliador MCP · Desconectado'
        if self.closing:
            if not self.worker or not self.worker.is_alive():
                self.tray.stop()
                self.root.destroy()
                return
        self.root.after(100, self.poll)

    def quit(self):
        self.closing = True
        self.cancel.set()
        self.root.withdraw()


def main():
    import win32api, win32event, winerror
    mutex = win32event.CreateMutex(None, False, 'Local\\ConciliadorMCP-Interface')
    if win32api.GetLastError() == winerror.ERROR_ALREADY_EXISTS:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, 'O conector já está aberto. Acesse o ícone nos itens ocultos, perto do relógio.', 'Conciliador MCP', 0x40)
        win32api.CloseHandle(mutex)
        return 0
    root = tk.Tk()
    app = Conector(root)
    root.mainloop()
    win32api.CloseHandle(mutex)
    return 0


if __name__ == '__main__':
    main()
