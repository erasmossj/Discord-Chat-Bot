# Discord Chat Bot with Gemini 🤖

[English](#english) · [Português](#português)

## English

A Discord bot that chats using **Google Gemini** and stores every interaction in a database, so it keeps context across messages and leaves data ready for usage metrics.

### About

A personal project to experiment with large language models (LLMs) inside Discord. The bot replies when it is mentioned or when someone replies to one of its messages, and uses that user's latest interactions in the channel as context for the answer.

### Features

- Replies when the bot is **mentioned** or when someone **replies to one of its messages**; ignores other bots and forwarded messages.
- Generates answers with **Google Gemini** (async `google-genai` client), with a configurable model and *system prompt*.
- Keeps context **per user and per channel**: the latest interactions (5 by default) are sent to the model as conversation turns.
- Stores every interaction with status, latency and token usage, ready for metrics.
- Splits answers longer than Discord's 2000-character limit into several messages.
- Never lets the model's output ping `@everyone`, roles or users.
- If Gemini fails, replies with a friendly message and records the error; if the database is down, still answers without context.
- Works with **SQLite** or **PostgreSQL**, including [Supabase](https://supabase.com/).

### Tech stack

- [Python](https://www.python.org/) 3.11+
- [discord.py](https://discordpy.readthedocs.io/)
- [Google Gen AI SDK (`google-genai`)](https://ai.google.dev/)
- [SQLAlchemy](https://www.sqlalchemy.org/) 2.0 (async) with [asyncpg](https://github.com/MagicStack/asyncpg) and [aiosqlite](https://github.com/omnilib/aiosqlite)
- [python-dotenv](https://pypi.org/project/python-dotenv/)

### Getting started

1. Install the dependencies:

   ```bash
   pip install -r requirements.txt
   ```

2. Copy `.env.example` to `.env` and fill it in:

   | Variable | Required | Description |
   |---|---|---|
   | `DISCORD_API_KEY` | yes | Bot token. |
   | `GEMINI_API_KEY` | yes | Gemini API key. |
   | `GEMINI_MODEL` | yes | ID of a stable [Gemini model](https://aistudio.google.com/docs/models), e.g. `gemini-3.5-flash-lite`. Check the [deprecations page](https://aistudio.google.com/docs/deprecations) from time to time. |
   | `DATABASE_URL` | yes | `sqlite:///gemini_bot.db` or a PostgreSQL URL. The async driver is added automatically. |
   | `SYSTEM_PROMPT` | no | Bot instructions. A generic prompt is used if empty. |
   | `SYSTEM_PROMPT_FILE` | no | Path to a text file with the prompt (takes precedence over `SYSTEM_PROMPT`). |
   | `HISTORY_LIMIT` | no | Past interactions sent as context. Default `5`. |
   | `ERROR_REPLY` | no | Message sent when the answer cannot be generated. |
   | `LOG_LEVEL` | no | `DEBUG`, `INFO` (default), `WARNING`… |
   | `CREATOR_ID` | no | Your Discord user ID. The bot is told when its creator is talking, and that anyone else claiming to be the creator is not. |
   | `STARTUP_CHANNEL_ID` | no | Channel ID where the bot posts a message every time it starts (deploys and restarts). |
   | `STARTUP_MESSAGE` | no | Text of that message. Default: `I'm back online!` |

   The SDK uses the Gemini API `v1` by default. Aliases such as `gemini-flash-latest` and some `-preview` models only exist on `v1beta`; to use them, also set `GOOGLE_GENAI_API_VERSION=v1beta`.

3. In the [Discord Developer Portal](https://discord.com/developers/applications), enable the bot's **Message Content Intent**.

4. Start the bot:

   ```bash
   python app.py
   ```

   Tables are created on startup. When `Online as …` shows up in the log, the bot is connected.

### Using Supabase

1. In your project, click **Connect** and copy the **Session pooler** connection string (it works over IPv4):

   ```env
   DATABASE_URL=postgresql://postgres.<project-ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres
   ```

   If the password has special characters, URL-encode them (`@` → `%40`). A `?sslmode=…` parameter is accepted.

2. Start the bot. Besides creating the tables, it enables **Row Level Security** on them, which blocks reading them through Supabase's public API (`anon` key). The bot itself is not affected, since it owns the tables.

The transaction pooler (port 6543) is not supported, since asyncpg relies on prepared statements.

### Data model

- `discord_users`: id, current display name, `created_at`, `last_seen_at`.
- `discord_guilds`: id, current server name, `created_at`, `last_seen_at`.
- `interactions`: one row per message answered (or not, if it failed): Discord ids (message, user, server, channel), message and reply, `status` (`ok`/`error`), error, model, latency and tokens, `created_at`. Rows are never deleted.

Older versions used the `users` and `chat_history` tables. They are left untouched and are no longer used.

### Docker

```bash
docker build -t discord-chat-bot .
docker run --env-file .env discord-chat-bot
```

For SQLite inside the container, use `DATABASE_URL=sqlite:////app/data/bot.db` and mount a volume at `/app/data`.

### Tests

```bash
pip install -r requirements-dev.txt
pytest
```

Set `TEST_DATABASE_URL` to a disposable PostgreSQL database to also run the database tests against it (its tables are dropped).

### Author

Developed by **Erasmo da Silva Sá Junior** — [GitHub](https://github.com/erasmossj) · [LinkedIn](https://www.linkedin.com/in/erasmo-junior-883010309/).

### License

Distributed under the [MIT License](./LICENSE).

## Português

Bot de Discord que conversa usando o **Google Gemini** e guarda todas as interações em um banco de dados, para manter o contexto entre as mensagens e deixar os dados prontos para métricas de uso.

### Sobre

Projeto pessoal para experimentar aplicações com modelos de linguagem (LLMs) dentro do Discord. O bot responde quando é mencionado ou quando alguém responde a uma mensagem dele, e usa as últimas interações daquele usuário no canal como contexto para a resposta.

### Funcionalidades

- Responde quando o bot é **mencionado** ou quando alguém **responde a uma mensagem dele**; ignora outros bots e mensagens encaminhadas.
- Gera as respostas com o **Google Gemini** (cliente assíncrono do `google-genai`), com modelo e *system prompt* configuráveis.
- Mantém o contexto **por usuário e por canal**: as interações mais recentes (5 por padrão) vão para o modelo como turnos da conversa.
- Salva cada interação com status, latência e uso de tokens, pronta para métricas.
- Divide respostas maiores que o limite de 2000 caracteres do Discord em várias mensagens.
- Nunca deixa a resposta do modelo mencionar `@everyone`, cargos ou usuários.
- Se o Gemini falhar, responde com uma mensagem amigável e registra o erro; se o banco cair, responde mesmo sem contexto.
- Funciona com **SQLite** ou **PostgreSQL**, incluindo o [Supabase](https://supabase.com/).

### Tecnologias

- [Python](https://www.python.org/) 3.11+
- [discord.py](https://discordpy.readthedocs.io/)
- [Google Gen AI SDK (`google-genai`)](https://ai.google.dev/)
- [SQLAlchemy](https://www.sqlalchemy.org/) 2.0 (assíncrono) com [asyncpg](https://github.com/MagicStack/asyncpg) e [aiosqlite](https://github.com/omnilib/aiosqlite)
- [python-dotenv](https://pypi.org/project/python-dotenv/)

### Como rodar

1. Instale as dependências:

   ```bash
   pip install -r requirements.txt
   ```

2. Copie o `.env.example` para `.env` e preencha:

   | Variável | Obrigatória | Descrição |
   |---|---|---|
   | `DISCORD_API_KEY` | sim | Token do bot. |
   | `GEMINI_API_KEY` | sim | Chave da API do Gemini. |
   | `GEMINI_MODEL` | sim | ID de um [modelo estável do Gemini](https://aistudio.google.com/docs/models), por exemplo `gemini-3.5-flash-lite`. Confira de tempos em tempos a [página de descontinuações](https://aistudio.google.com/docs/deprecations). |
   | `DATABASE_URL` | sim | `sqlite:///gemini_bot.db` ou uma URL do PostgreSQL. O driver assíncrono é adicionado automaticamente. |
   | `SYSTEM_PROMPT` | não | Instruções do bot. Se vazio, usa um prompt genérico. |
   | `SYSTEM_PROMPT_FILE` | não | Caminho de um arquivo de texto com o prompt (tem prioridade sobre `SYSTEM_PROMPT`). |
   | `HISTORY_LIMIT` | não | Quantas interações anteriores vão como contexto. Padrão `5`. |
   | `ERROR_REPLY` | não | Mensagem enviada quando não dá para gerar a resposta. |
   | `LOG_LEVEL` | não | `DEBUG`, `INFO` (padrão), `WARNING`… |
   | `CREATOR_ID` | não | Seu ID de usuário no Discord. O bot é avisado quando quem fala é o criador, e de que qualquer outra pessoa que diga ser o criador não é. |
   | `STARTUP_CHANNEL_ID` | não | ID do canal onde o bot manda uma mensagem toda vez que inicia (deploys e reinícios). |
   | `STARTUP_MESSAGE` | não | Texto dessa mensagem. Padrão: `I'm back online!` |

   O SDK usa a API `v1` do Gemini por padrão. Aliases como `gemini-flash-latest` e alguns modelos `-preview` só existem na `v1beta`; para usá-los, defina também `GOOGLE_GENAI_API_VERSION=v1beta`.

3. No [Discord Developer Portal](https://discord.com/developers/applications), ative o **Message Content Intent** do bot.

4. Inicie o bot:

   ```bash
   python app.py
   ```

   As tabelas são criadas na inicialização. Quando aparecer `Online as …` no log, o bot está conectado.

### Usando o Supabase

1. No seu projeto, clique em **Connect** e copie a connection string do **Session pooler** (funciona via IPv4):

   ```env
   DATABASE_URL=postgresql://postgres.<project-ref>:<senha>@aws-0-<regiao>.pooler.supabase.com:5432/postgres
   ```

   Se a senha tiver caracteres especiais, codifique-os na URL (`@` → `%40`). O parâmetro `?sslmode=…` é aceito.

2. Inicie o bot. Além de criar as tabelas, ele ativa o **Row Level Security** nelas, o que impede a leitura pela API pública do Supabase (chave `anon`). O bot não é afetado, porque é o dono das tabelas.

O transaction pooler (porta 6543) não é suportado, porque o asyncpg depende de prepared statements.

### Modelo de dados

- `discord_users`: id, nome de exibição atual, `created_at`, `last_seen_at`.
- `discord_guilds`: id, nome atual do servidor, `created_at`, `last_seen_at`.
- `interactions`: uma linha por mensagem respondida (ou não, em caso de falha): ids do Discord (mensagem, usuário, servidor, canal), mensagem e resposta, `status` (`ok`/`error`), erro, modelo, latência e tokens, `created_at`. As linhas nunca são apagadas.

Versões anteriores usavam as tabelas `users` e `chat_history`. Elas não são alteradas e deixaram de ser usadas.

### Docker

```bash
docker build -t discord-chat-bot .
docker run --env-file .env discord-chat-bot
```

Para usar SQLite dentro do container, defina `DATABASE_URL=sqlite:////app/data/bot.db` e monte um volume em `/app/data`.

### Testes

```bash
pip install -r requirements-dev.txt
pytest
```

Defina `TEST_DATABASE_URL` com um banco PostgreSQL descartável para rodar os testes de banco também nele (as tabelas são apagadas).

### Autor

Desenvolvido por **Erasmo da Silva Sá Junior** — [GitHub](https://github.com/erasmossj) · [LinkedIn](https://www.linkedin.com/in/erasmo-junior-883010309/).

### Licença

Distribuído sob a [Licença MIT](./LICENSE).
