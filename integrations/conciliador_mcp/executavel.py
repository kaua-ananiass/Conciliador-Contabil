"""Entrada portátil. --servidor é exclusivo do subprocesso MCP stdio."""
import sys


def restaurar_stdio():
    """Executável sem console ainda precisa dos pipes herdados no modo MCP."""
    import ctypes
    import os
    import msvcrt
    kernel = ctypes.windll.kernel32
    kernel.GetStdHandle.restype = ctypes.c_void_p
    for name, identifier, mode, flags in [('stdin', -10, 'r', os.O_RDONLY),
                                         ('stdout', -11, 'w', os.O_WRONLY),
                                         ('stderr', -12, 'w', os.O_WRONLY)]:
        if getattr(sys, name) is not None:
            if hasattr(getattr(sys, name), 'reconfigure'):
                getattr(sys, name).reconfigure(encoding='utf-8', errors='replace')
            continue
        handle = kernel.GetStdHandle(identifier)
        if handle and handle != ctypes.c_void_p(-1).value:
            fd = msvcrt.open_osfhandle(handle, flags | os.O_BINARY)
            stream = open(fd, mode, encoding='utf-8', buffering=1)
        else:
            stream = open(os.devnull, mode, encoding='utf-8')
        setattr(sys, name, stream)
        setattr(sys, '__' + name + '__', stream)


async def verificar_servidor():
    import os
    from mcp import ClientSession,StdioServerParameters
    from mcp.client.stdio import stdio_client
    params=StdioServerParameters(command=sys.executable,args=['--servidor'],env={**os.environ,'PYTHONUTF8':'1'})
    async with stdio_client(params) as (read,write):
        async with ClientSession(read,write) as session:
            await session.initialize()
            tools=await session.list_tools()
            required={'consultar_notas_saida','consultar_lancamentos','listar_tabelas','descrever_tabela','consultar_tabela','executar_select','exportar_dados','ler_exportacao','consultar_xml'}
            if not required<={t.name for t in tools.tools} or not all(t.annotations and t.annotations.readOnlyHint for t in tools.tools):
                raise RuntimeError('Servidor MCP incluído retornou ferramentas inesperadas.')
            print(f'Comunicação MCP: {len(tools.tools)} ferramentas somente leitura; consultas universais e notas de saída incluídas.')


def main():
    if '--gerar-permissoes' in sys.argv:
        restaurar_stdio()
        sys.argv.remove('--gerar-permissoes')
        from gerar_permissoes import main as gerar
        gerar()
        return 0
    if '--servidor' in sys.argv:
        restaurar_stdio()
        from servidor import mcp
        from universal.exports import start_cleaner
        start_cleaner()
        mcp.run(transport='stdio')
        return 0
    if '--verificar-pacote' in sys.argv:
        restaurar_stdio()
        from iniciar import localizar_cliente,comando_servidor
        import win32crypt
        import psycopg2
        import sqlglot
        # Dialects are loaded dynamically: importing sqlglot alone misses packaging failures.
        from universal.guard import compile_query
        class SyntheticCatalog:
            def describe(self, schema, table):
                return {'columns': [{'name': 'codigo', 'sql_type': 'TEXT'}]}
            def shield_sql(self, schema, table, info):
                return 'SELECT codigo FROM wfiscal.m00042'
        compiled, sources = compile_query('SELECT codigo FROM wfiscal.m00042', SyntheticCatalog())
        assert sources == ['wfiscal.m00042'] and 'ORDER BY' in compiled
        import pyarrow as pa
        import pyarrow.parquet as pq
        sink=pa.BufferOutputStream();pq.write_table(pa.table({'identificador':pa.array(['000901',None],type=pa.string())}),sink)
        assert pq.read_table(pa.BufferReader(sink.getvalue())).to_pylist()==[{'identificador':'000901'},{'identificador':None}]
        from servidor import mcp
        import subprocess
        result=subprocess.run([str(localizar_cliente()),'--version'],capture_output=True,text=True,timeout=10)
        if result.returncode:
            raise RuntimeError('Cliente de túnel incluído não respondeu.')
        print('Pacote: PostgreSQL, DPAPI, parser SQL, Parquet e cliente de túnel verificados com dados sintéticos.')
        print('Servidor incluído:',comando_servidor())
        print(result.stdout.strip() or result.stderr.strip())
        import asyncio
        asyncio.run(verificar_servidor())
        return 0
    from interface import main as iniciar
    try:
        iniciar()
        return 0
    except Exception as error:
        from tkinter import messagebox
        messagebox.showerror('Conciliador MCP', f'Não foi possível abrir o conector: {error}')
        return 1


if __name__=='__main__':
    import multiprocessing
    multiprocessing.freeze_support()
    sys.exit(main())
