import os,sqlite3,uuid
from contextlib import closing
from pathlib import Path
from datetime import datetime
from sqlalchemy import create_engine,event
from sqlalchemy.orm import sessionmaker
from .models import Base

SCHEMA_VERSION=8

class Database:
    def __init__(self,directory):
        self.directory=Path(directory).resolve();self.directory.mkdir(parents=True,exist_ok=True)
        self.path=self.directory/'aden.sqlite3'
        self.backups=self.directory/'backups';self.backups.mkdir(exist_ok=True)
        self.sources=self.directory/'originais';self.sources.mkdir(exist_ok=True)
        self._connect()
        with self.engine.begin() as con:
            con.exec_driver_sql('BEGIN IMMEDIATE')
            current=con.exec_driver_sql('PRAGMA user_version').scalar()
            if current>SCHEMA_VERSION:raise ValueError('Banco de uma versão mais recente. Atualize o aplicativo.')
            if current in (1,2,3,4,5,6,7):self.backup('antes_migracao_v8')
            if current<1:
                Base.metadata.create_all(con)
                con.exec_driver_sql('PRAGMA user_version=2')
            elif current==1:
                Base.metadata.tables['workbooks'].create(con)
                for statement in (
                    "ALTER TABLE plans ADD COLUMN external_id VARCHAR DEFAULT ''",
                    "ALTER TABLE accounts ADD COLUMN external_id VARCHAR DEFAULT ''",
                    "ALTER TABLE accounts ADD COLUMN cost_center VARCHAR DEFAULT ''",
                    "ALTER TABLE accounts ADD COLUMN source_json TEXT DEFAULT '{}'",
                    'ALTER TABLE entries ADD COLUMN workbook_id INTEGER REFERENCES workbooks(id)',
                    'CREATE INDEX ix_entries_workbook_id ON entries(workbook_id)'):
                    con.exec_driver_sql(statement)
                groups=con.exec_driver_sql('SELECT DISTINCT company_id,plan_id,period,import_id FROM entries').fetchall()
                for company,plan,period,batch in groups:
                    name='Histórico '+period if batch else 'Lançamentos '+period
                    con.exec_driver_sql('INSERT INTO workbooks(company_id,plan_id,period,name,mode,created_at) VALUES (?,?,?,?,?,CURRENT_TIMESTAMP)',(company,plan,period,name,'historico' if batch else 'manual'))
                    identifier=con.exec_driver_sql('SELECT last_insert_rowid()').scalar()
                    con.exec_driver_sql('UPDATE entries SET workbook_id=? WHERE company_id=? AND plan_id=? AND period=? AND import_id IS ?',(identifier,company,plan,period,batch))
                con.exec_driver_sql('PRAGMA user_version=2')
            if current in (1,2):
                Base.metadata.tables['bank_rules'].create(con,checkfirst=True)
                # Arquiva regras antigas; os lan?amentos e a auditoria permanecem intactos.
                if con.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table' AND name='rules'").first():
                    con.exec_driver_sql('UPDATE rules SET active=0')
                for company,plan in con.exec_driver_sql('SELECT company_id,id FROM plans').fetchall():
                    for term,code in (('Empresa Alfa','786'),('Empresa Beta','131')):
                        con.exec_driver_sql("INSERT INTO bank_rules(company_id,plan_id,contains,debit,credit,active) VALUES (?,?,?,?,'',1)",(company,plan,term,code))
            if current==3:
                con.exec_driver_sql('ALTER TABLE bank_rules RENAME TO bank_rules_v3')
                Base.metadata.tables['bank_rules'].create(con)
                con.exec_driver_sql("INSERT INTO bank_rules(id,company_id,plan_id,contains,debit,credit,active) SELECT id,company_id,plan_id,contains,debit,'',active FROM bank_rules_v3")
                con.exec_driver_sql('DROP TABLE bank_rules_v3')
            if current in (1,2,3,4):
                Base.metadata.tables['installments'].create(con,checkfirst=True)
                if 'installment_id' not in {r[1] for r in con.exec_driver_sql('PRAGMA table_info(entries)')}:
                    con.exec_driver_sql('ALTER TABLE entries ADD COLUMN installment_id INTEGER REFERENCES installments(id)')
                con.exec_driver_sql('CREATE INDEX IF NOT EXISTS ix_entries_installment_id ON entries(installment_id)')
            if current in (1,2,3,4,5):
                for name in ('alterdata_history','alterdata_history_sync'):Base.metadata.tables[name].create(con,checkfirst=True)
            con.exec_driver_sql("CREATE VIRTUAL TABLE IF NOT EXISTS alterdata_history_fts USING fts5(history_normalized,content='alterdata_history',content_rowid='id',tokenize='unicode61')")
            if 'internal_comment' not in {r[1] for r in con.exec_driver_sql('PRAGMA table_info(entries)')}:
                con.exec_driver_sql("ALTER TABLE entries ADD COLUMN internal_comment TEXT NOT NULL DEFAULT ''")
            for name in ('lumen_clients','lumen_company_links','lumen_sync_runs'):Base.metadata.tables[name].create(con,checkfirst=True)
            Base.metadata.tables['guia_proposals'].create(con,checkfirst=True)
            con.exec_driver_sql('PRAGMA user_version=8')
        if self.path.exists() and not list(self.backups.glob(f'auto_{datetime.now():%Y%m%d}*')):
            self.backup('auto')

    def _connect(self):
        self.engine=create_engine('sqlite:///'+str(self.path),connect_args={'timeout':15})
        @event.listens_for(self.engine,'connect')
        def configure(connection,record):
            connection.execute('PRAGMA foreign_keys=ON');connection.execute('PRAGMA journal_mode=WAL')
        self.Session=sessionmaker(self.engine,expire_on_commit=False)

    def backup(self,prefix='manual'):
        target=self.backups/f'{prefix}_{datetime.now():%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:6]}.sqlite3'
        with closing(sqlite3.connect(self.path)) as source,closing(sqlite3.connect(target)) as destination:source.backup(destination)
        return target

    def restore(self,path):
        source_path=Path(path).resolve()
        if source_path==self.path:raise ValueError('Selecione uma cópia de segurança diferente do banco atual.')
        with closing(sqlite3.connect(source_path.as_uri()+'?mode=ro',uri=True)) as source:
            if source.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Backup inválido.')
            tables={r[0] for r in source.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not set(Base.metadata.tables)<=tables:raise ValueError('O arquivo não é um backup deste programa.')
            if source.execute('PRAGMA user_version').fetchone()[0]!=SCHEMA_VERSION:raise ValueError('Versão de backup incompatível.')
            before=self.backup('antes_restauracao')
            self.engine.dispose()
            with closing(sqlite3.connect(self.path)) as destination:source.backup(destination)
        self._connect()
        return before
