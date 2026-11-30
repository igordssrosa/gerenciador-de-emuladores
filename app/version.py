"""Versão do app e repositório no GitHub (usado para avisar de atualização).
Ao lançar uma versão nova, mude VERSION aqui e em installer/gerenciador.iss, rode build.ps1 e suba na release
do GitHub os DOIS arquivos de dist/: o Instalar-...exe e o Instalar-...exe.sha256 (sem o .sha256 o app recusa
atualizar sozinho)."""
VERSION = "1.2.1"
GITHUB_REPO = "igordssrosa/gerenciador-de-emuladores"
