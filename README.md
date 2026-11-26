# Sistema de Agendamento para Barbearia

Aplicação web para clientes agendarem serviços e para a equipe administrar horários, serviços, usuários e atendimentos. Desenvolvida com Python, Flask, SQLite, Jinja2, HTML, CSS e JavaScript.

## Funcionalidades

- Cadastro e autenticação de clientes.
- Consulta de serviços e horários disponíveis.
- Criação e cancelamento de agendamentos.
- Painéis de gestão para dono da barbearia e técnico.
- Administração de usuários, serviços, horários e agendamentos.
- Banco SQLite inicializado automaticamente na primeira execução.

## Requisitos

- Python 3 instalado.
- `pip` disponível.

## Instalação e execução

No terminal, a partir da raiz deste repositório:

```bash
cd barbearia
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
python app.py
```

No Windows PowerShell, execute a partir da raiz do repositório:

```powershell
cd barbearia
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:SECRET_KEY = [guid]::NewGuid().ToString()
python app.py
```

A aplicação ficará disponível em <http://127.0.0.1:5000>.

> O servidor está configurado para desenvolvimento. Para produção, use um servidor WSGI apropriado, configure uma chave secreta persistente e revise as configurações de segurança.

## Estrutura

```text
.
├── README.md
└── barbearia/
    ├── app.py
    ├── database.py
    ├── requirements.txt
    ├── static/
    └── templates/
```

O banco local `barbearia/barbearia.db`, ambientes virtuais, arquivos `.env` e caches Python são ignorados pelo Git. Consulte [barbearia/README.md](barbearia/README.md) para detalhes adicionais sobre os perfis e telas do sistema.
