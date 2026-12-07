# Desenvolvimento

Crie `.venv` na raiz, instale `requirements.txt` e execute `npm ci` em `studio`. A interface usa a porta local 1432; cenários isolados de interface podem usar 1435.

```powershell
.\.venv\Scripts\python.exe tools/run_tests.py
Set-Location studio
npm test
npm run build
npm run tauri:dev
```

`ADEN_PROJECT_ROOT` pode indicar outra raiz de código e `ADEN_DATA_DIR` outra pasta local de dados. O exemplo `.env.example` documenta as variáveis; ele não é carregado automaticamente pelo aplicativo.

Para compilar a parte nativa:

```powershell
Set-Location studio/src-tauri
cargo check
```

A distribuição exige os serviços Python empacotados e os recursos que o iniciador espera. O build web sozinho não é um instalador completo. Scripts auxiliares estão em `tools/`; confira seus caminhos e requisitos antes de usá-los.
