# WhatsApp Task Manager 📋🤖

Um gerenciador de tarefas inteligente integrado ao WhatsApp, com sistema de lembretes automatizados e sugestões personalizadas usando IA (Google Gemini).

## Funcionalidades ✨

### 📋 Gerenciamento de Tarefas
- Criar, listar e completar tarefas via WhatsApp
- Categorização automática usando IA
- Prioridades (alta, média, baixa)
- Estatísticas de produtividade

### ⏰ Sistema de Lembretes
- Lembretes únicos e recorrentes
- Agendamento flexível (horário específico, relativo, etc.)
- Notificações automáticas via WhatsApp
- Suporte para lembretes diários, semanais e mensais

### 🤖 Inteligência Artificial
- Sugestões personalizadas baseadas no histórico
- Análise de padrões de produtividade
- Categorização automática de tarefas
- Insights sobre desempenho

## Tecnologias Utilizadas 🛠️

- **FastAPI** - Framework web moderno e rápido
- **Twilio API** - Integração com WhatsApp
- **Google Gemini AI** - Inteligência artificial (tier gratuito)
- **SQLAlchemy** - ORM para banco de dados
- **SQLite** - Banco de dados
- **APScheduler** - Agendamento de lembretes

## Instalação 🚀

### 1. Clone o repositório

```bash
git clone https://github.com/sudanvannin/wpp-task-manager.git
cd wpp-task-manager
```

### 2. Crie um ambiente virtual

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux/Mac
source venv/bin/activate
```

### 3. Instale as dependências

```bash
pip install -r requirements.txt
```

### 4. Configure as variáveis de ambiente

Rode `python setup.py` para gerar o `.env` de forma interativa, ou crie o arquivo `.env` na raiz do projeto:

```env
# Twilio Configuration
TWILIO_ACCOUNT_SID=seu_account_sid_aqui
TWILIO_AUTH_TOKEN=seu_auth_token_aqui
TWILIO_WHATSAPP_NUMBER=whatsapp:+14155238886

# Google Gemini API
GEMINI_API_KEY=sua_chave_api_gemini_aqui
# Opcional: modelo usado nas sugestões (padrão: gemini-2.5-flash)
GEMINI_MODEL=gemini-2.5-flash

# Application Settings
DATABASE_URL=sqlite:///./taskmanager.db
SECRET_KEY=sua_chave_secreta_aqui
DEBUG=True
```

### 5. Execute a aplicação

```bash
python main.py
```

A aplicação estará disponível em `http://localhost:8000`

## Configuração do Twilio WhatsApp 📱

### 1. Criar conta Twilio

1. Acesse [Twilio](https://www.twilio.com/)
2. Crie uma conta gratuita
3. Acesse o console e obtenha:
   - Account SID
   - Auth Token

### 2. Configurar WhatsApp Sandbox

1. No console Twilio, acesse **Messaging** > **Try it out** > **Send a WhatsApp message**
2. Siga as instruções para conectar seu WhatsApp ao sandbox
3. Envie a mensagem de ativação para o número fornecido

### 3. Configurar Webhook

Para receber mensagens, você precisa de uma URL pública. Opções:

**Desenvolvimento (ngrok):**
```bash
# Instale o ngrok
ngrok http 8000

# Use a URL fornecida (https://xxxxx.ngrok.io)
```

**Produção:**
- Deploy em serviços como Heroku, Railway, Render, etc.

Configure o webhook no Twilio:
1. Acesse **Messaging** > **Settings** > **WhatsApp Sandbox Settings**
2. Em "When a message comes in", adicione: `https://sua-url.com/webhook`
3. Método: `POST`

Com `DEBUG=False`, o webhook só aceita requisições assinadas pelo Twilio (cabeçalho `X-Twilio-Signature`). Com `DEBUG=True`, a assinatura não é conferida, para facilitar testes locais.

## Configuração do Google Gemini AI 🧠

1. Acesse [Google AI Studio](https://aistudio.google.com/app/apikey)
2. Crie uma API Key gratuita
3. Adicione a key no arquivo `.env`

## Como Usar 💬

### Comandos Básicos

**Criar Tarefas:**
```
criar tarefa comprar leite
adicionar tarefa alta reunião com cliente
nova tarefa trabalho finalizar relatório
```

**Listar Tarefas:**
```
listar tarefas
minhas tarefas
ver tarefas pendentes
```

**Completar Tarefas:**
```
completar tarefa 1
concluir tarefa 3
```

**Criar Lembretes:**
```
lembrete amanhã 14h reunião
me lembre daqui 2 horas de ligar para João
lembrete diário 9h tomar remédio
lembrete 25/12 15h festa de natal
```

**Sugestões de IA:**
```
sugestões
insights
analisar produtividade
```

**Ajuda:**
```
ajuda
help
comandos
```

## Estrutura do Projeto 📁

```
wpp-task-manager/
├── app/
│   ├── __init__.py
│   ├── ai_suggestions.py   # IA Gemini para sugestões
│   ├── bot.py              # Lógica principal do bot
│   ├── database.py         # Modelos do banco de dados
│   ├── reminders.py        # Sistema de lembretes
│   ├── tasks.py            # Gerenciamento de tarefas
│   └── whatsapp.py         # Integração Twilio
├── config/
│   ├── __init__.py
│   └── settings.py         # Configurações da aplicação
├── .env                    # Variáveis de ambiente (criar)
├── .gitignore
├── LICENSE
├── main.py                 # Aplicação FastAPI
├── requirements.txt        # Dependências
├── setup.py                # Gera o .env de forma interativa
└── README.md
```

## API Endpoints 🔌

### Produção

- `POST /webhook` - Webhook para mensagens do Twilio
- `GET /health` - Health check
- `GET /` - Informações da API

### Debug (apenas com DEBUG=True)

- `POST /test/send-message` - Testar envio de mensagens
- `POST /test/process-message` - Testar processamento local
- `GET /stats/{phone_number}` - Estatísticas do usuário

## Exemplos de Uso 📝

### 1. Criar uma tarefa simples
```
Usuário: criar tarefa estudar Python
Bot: ✅ Tarefa criada com sucesso!
     📋 estudar Python
     🎯 Prioridade: média
     🏷️ Categoria: estudo
```

### 2. Criar lembrete recorrente
```
Usuário: lembrete diário 9h tomar vitamina
Bot: ✅ Lembrete criado com sucesso!
     📅 Data/Hora: 18/10/2025 às 09:00
     💬 Mensagem: tomar vitamina
     🔄 Recorrência: diária
```

### 3. Obter sugestões de IA
```
Usuário: sugestões
Bot: 🤖 Sugestões baseadas no seu histórico:
     
     Com base no seu padrão de uso, aqui estão algumas sugestões:
     
     1. Você tem 3 tarefas de "trabalho" pendentes...
     2. Considere revisar suas tarefas de "compras"...
     3. ...
```

## Deploy em Produção 🚀

### Railway

```bash
# Instale Railway CLI
npm i -g @railway/cli

# Faça login
railway login

# Inicialize projeto
railway init

# Deploy
railway up
```

### Heroku

```bash
# Crie um Procfile
echo "web: uvicorn main:app --host 0.0.0.0 --port \$PORT" > Procfile

# Deploy
heroku create seu-app-name
git push heroku master
```

## Desenvolvimento 🔧

### Executar em modo desenvolvimento

```bash
# Com reload automático
uvicorn main:app --reload --port 8000
```

### Testar endpoints localmente

```bash
# Health check
curl http://localhost:8000/health

# Processar mensagem (debug)
curl -X POST "http://localhost:8000/test/process-message?phone_number=%2B5511999999999&message=criar%20tarefa%20teste"
```

## Melhorias Futuras 🎯

- [ ] Suporte para anexos (imagens, documentos)
- [ ] Integração com Google Calendar
- [ ] Dashboard web para visualização
- [ ] Suporte multi-idioma
- [ ] Exportação de relatórios
- [ ] Subtarefas e dependências
- [ ] Compartilhamento de tarefas entre usuários
- [ ] Notificações push nativas

## Solução de Problemas 🔍

### Erro: "Twilio authentication failed"
- Verifique se `TWILIO_ACCOUNT_SID` e `TWILIO_AUTH_TOKEN` estão corretos
- Confirme que as credenciais são da conta ativa

### Erro: "Gemini API error"
- Verifique sua `GEMINI_API_KEY`
- Confirme que você está dentro do limite gratuito da API

### Mensagens não chegam
- Verifique se o webhook está configurado corretamente no Twilio
- Confirme que a URL é acessível publicamente (use ngrok para testes)
- Verifique os logs da aplicação

### Lembretes não são enviados
- Verifique se o scheduler está rodando
- Confirme que a aplicação não foi reiniciada (lembretes são recarregados no startup)

## Contribuindo 🤝

1. Fork o projeto
2. Crie uma branch para sua feature (`git checkout -b feature/AmazingFeature`)
3. Commit suas mudanças (`git commit -m 'Add some AmazingFeature'`)
4. Push para a branch (`git push origin feature/AmazingFeature`)
5. Abra um Pull Request

## Licença 📄

Este projeto está sob a licença MIT. Veja o arquivo `LICENSE` para mais detalhes.

## Autor ✍️

Desenvolvido com dedicação para facilitar o gerenciamento de tarefas via WhatsApp.

## Suporte 💬

Se tiver dúvidas ou problemas:
- Abra uma [Issue](https://github.com/sudanvannin/wpp-task-manager/issues)
- Entre em contato

---

⭐ Se este projeto foi útil, considere dar uma estrela no GitHub!

