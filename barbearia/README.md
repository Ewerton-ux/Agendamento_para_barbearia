# ✂️ Vintage Royal Barber Club - Sistema Web em Python

Sistema completo de agendamento online e gestão para barbearia, desenvolvido em **Python (Flask + SQLite)** com design moderno luxury dark mode, detalhes dourados, efeito glassmorphism e controle de acesso em 3 níveis.

---

## 🕒 Horários de Agendamento
- **Janela de Atendimento**: das **08:00 às 19:00 horas**.
- **Intervalos**: a cada **30 minutos** (08:00, 08:30, 09:00, 09:30, ..., 18:30, 19:00 - totalizando 23 horários por dia).

---

## 👥 3 Níveis de Login & Permissões

### 1. 👤 Cliente
- **Acesso**: `cliente@barbearia.com` | Senha: `cliente123` *(ou cadastro próprio via formulário)*
- **O que pode fazer**:
  - Escolhe o serviço desejado (Corte Degradê, Barba Terapia, Combo Imperial, etc.).
  - Escolhe a data e visualiza horários livres de 30 em 30 min (08:00 às 19:00).
  - Confirma agendamento com notas opcionais.
  - Consulta histórico e status dos seus agendamentos em "Meus Agendamentos".
  - Pode cancelar agendamentos futuros.

### 2. 💈 Dono da Barbearia (Mestre Barbeiro)
- **Acesso**: `dono@barbearia.com` | Senha: `dono123`
- **O que pode fazer**:
  - **Escolhe os horários em que vai trabalhar**:
    - Pode clicar individualmente em qualquer horário (08:00 às 19:00) para alternar entre "Disponível para Clientes" e "Pausa / Folga".
    - Ações rápidas em lote: *Liberar todos os horários*, *Bloquear horário de almoço (12:00 às 13:30)* ou *Marcar folga no dia todo*.
  - Visualiza todos os clientes agendados para o dia com link direto para o WhatsApp.
  - Altera status do atendimento (Concluído, Cancelado, Reabrir).
  - Pode agendar clientes presenciais (balcão/telefone) diretamente pelo painel.
  - Estatísticas de faturamento diário previsto e total de cortes.

### 3. 🛠️ Técnico (SuperAdmin - Você)
- **Acesso**: `tecnico@barbearia.com` | Senha: `admin123`
- **O que pode fazer**:
  - **Edição total de tudo no sistema**:
    - **Usuários**: Criar novos usuários, alterar perfil/cargo (Cliente &harr; Dono &harr; Técnico), editar e-mail, telefone, redefinir senhas e excluir contas.
    - **Serviços**: Adicionar novos cortes/procedimentos, alterar preços, tempos de duração, ícones e ativar/desativar.
    - **Agendamentos**: Mudar data, horário, cliente, serviço ou status de qualquer agendamento existente no banco.
    - **Configurações Gerais**: Nome da barbearia, WhatsApp, Instagram, endereço, banner de aviso no topo do site e restauração de fábrica do banco de dados.

---

## 🚀 Como Executar

No terminal, navegue até a pasta do projeto, instale as dependências (se necessário) e inicie o servidor:

```bash
cd barbearia
pip install -r requirements.txt
python3 app.py
```

O site estará disponível em: **`http://localhost:5000`** (ou `http://127.0.0.1:5000`).

---

## 📁 Estrutura do Projeto

```text
barbearia/
├── app.py                  # Rotas Flask, autenticação, CSRF, filtros e validações
├── database.py             # Schema SQLite, seed, índices e horários dinâmicos
├── requirements.txt        # Dependências Python
├── README.md               # Documentação
├── static/
│   ├── css/style.css       # Design system dark/gold responsivo
│   ├── images/hero.jpg     # Imagem de fundo
│   └── js/main.js          # Seleção dinâmica de horários, busca, menu mobile e modais
└── templates/              # Templates Jinja2 (Cliente, Dono, Técnico e Erro)
```

## 🔐 Página Inicial: Portal de Identificação e Login

Ao acessar o sistema (`http://localhost:5000`), a página inicial é diretamente a **tela de identificação**, onde o usuário escolhe como deseja entrar:

1. **[ 👤 Cliente ]**: Acesso com e-mail e senha para agendamento de cortes e histórico.
2. **[ 💈 Dono da Barbearia ]**: Acesso com e-mail e senha para gerenciar horários de trabalho e agenda.
3. **[ 🛠️ Técnico ]**: Acesso com e-mail e senha para controle total de configurações e dados.

O sistema valida se o usuário possui a permissão correspondente ao perfil selecionado antes de autorizar a entrada.

---

## 🔑 Credenciais Padrão Cadastradas

- **Cliente**: `cliente@barbearia.com` | Senha: `cliente123`
- **Dono**: `dono@barbearia.com` | Senha: `dono123`
- **Técnico**: `tecnico@barbearia.com` | Senha: `admin123`

