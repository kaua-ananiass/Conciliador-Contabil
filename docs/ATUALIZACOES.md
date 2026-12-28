# Publicar atualizações

O aplicativo consulta a release mais recente do GitHub ao abrir e a cada seis horas. O usuário pode verificar em Configurações e escolher quando baixar e instalar. A instalação fica bloqueada durante a edição de um lançamento ou operação em andamento.

Para publicar as próximas versões:

1. Aumente a versão em `studio/package.json`, `studio/src-tauri/tauri.conf.json` e `studio/src-tauri/Cargo.toml`. Atualize os arquivos lock.
2. Atualize `docs/RELEASE-NOTES.md`.
3. Faça commit e envie uma tag correspondente, por exemplo `v0.4.2`.
4. O workflow Windows gera o backend, o NSIS assinado, a assinatura, o checksum e `latest.json`, publicados na release.

O secret `TAURI_SIGNING_PRIVATE_KEY` guarda a chave de assinatura para o workflow. A chave local fica fora do repositório, em `%USERPROFILE%\.conciliador-signing\updater.key`. Guarde uma cópia segura dessa chave: as instalações confiam na chave pública incorporada. Nunca envie a chave privada para o código ou para os arquivos da release.

Para uma compilação local, `tools/build-nsis.ps1` usa a chave informada na variável `TAURI_SIGNING_PRIVATE_KEY` ou procura a chave local acima. Depois execute `python tools/prepare-update.py --notes-file docs/RELEASE-NOTES.md` e publique os arquivos de `dist/release-VERSAO/` na release da mesma versão. O preparo recusa instaladores sem assinatura. Use versões crescentes; substituir somente o arquivo de uma versão antiga não gera uma atualização.

Endpoint público: `https://github.com/kaua-ananiass/Conciliador-Contabil/releases/latest/download/latest.json`.

Esta assinatura valida o conteúdo recebido pelo atualizador Tauri. Ela não é um certificado Authenticode do Windows.

As instalações anteriores à versão 0.4.1 precisam instalar a primeira versão com atualizador manualmente. O programa não modifica a localização dos dados durante as atualizações.

Referência: https://v2.tauri.app/plugin/updater/
