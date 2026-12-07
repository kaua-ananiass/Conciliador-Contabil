# Segurança

Não inclua em commits ou issues arquivos de conexão, senhas, chaves de API, tokens, anexos, comprovantes, bases SQLite, planilhas operacionais ou capturas com informações reais.

Antes de publicar:

```powershell
python tools/check_publication.py
```

O verificador complementa a revisão humana. Ele não garante a identificação de todo dado pessoal ou segredo possível. A cópia pública foi preparada separadamente da instalação de trabalho e usa exemplos fictícios.

Para relatar uma falha, utilize o canal privado de contato do mantenedor ou a opção de relato privado do GitHub, quando habilitada. Não publique uma credencial ou base real para demonstrar o problema.
