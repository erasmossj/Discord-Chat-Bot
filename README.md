# Discord Chat Bot with Gemini 🤖

[English](#english) · [Português](#português)

## English

A Discord bot that chats using **Google Gemini** and stores each user's recent history in a database, so it keeps context across messages.

### About

A personal project to experiment with large language models (LLMs) inside Discord. The bot replies when it is mentioned or when someone replies to one of its messages, and uses that user's latest interactions in the channel as context for the answer.

### Features

- Replies when the bot is **mentioned** or when someone **replies to one of its messages**.
- Ignores messages from other bots.
- Generates answers with **Google Gemini** (`google-genai` library), using a configurable *system prompt*.
- Stores users and conversation history (message and reply) with **SQLAlchemy**, per user and per channel.
- Keeps only the **5 most recent interactions** of each user in each channel, deleting older ones.
- Before replying, sends the user's saved history in that channel back to the model as context.
- Reads the API keys and database URL from a `.env` file, with nothing sensitive in the code.

### Tech stack

- [Python](https://www.python.org/)
- [discord.py](https://discordpy.readthedocs.io/)
- [Google Gen AI SDK (`google-genai`)](https://ai.google.dev/)
- [SQLAlchemy](https://www.sqlalchemy.org/)
- [python-dotenv](https://pypi.org/project/python-dotenv/)

### Getting started

1. Install the dependencies:

   ```bash
   pip install -r requirements.txt
   ```

2. Create a `.env` file in the project root:

   ```env
   DISCORD_API_KEY=your_bot_token
   DATABASE_URL=sqlite:///gemini_bot.db   # or any other database URL supported by SQLAlchemy
   GEMINI_API_KEY=your_gemini_key
   ```

3. In the [Discord Developer Portal](https://discord.com/developers/applications), enable the bot's **Message Content Intent** (the code uses `intents.message_content = True`).

4. In `app.py`, replace the placeholder values `system_prompt = 'System Prompt'` and `model="Gemini-Model"` with your prompt and a valid Gemini model.

5. Start the bot:

   ```bash
   python app.py
   ```

   When `Online!` shows up in the terminal, the bot is connected.

### Author

Developed by **Erasmo da Silva Sá Junior** — [GitHub](https://github.com/erasmossj) · [LinkedIn](https://www.linkedin.com/in/erasmo-junior-883010309/).

### License

Distributed under the [MIT License](./LICENSE).

## Português

Bot de Discord que conversa usando o **Google Gemini** e guarda o histórico recente de cada usuário em um banco de dados, para manter o contexto entre as mensagens.

### Sobre

Projeto pessoal para experimentar aplicações com modelos de linguagem (LLMs) dentro do Discord. O bot responde quando é mencionado ou quando alguém responde a uma mensagem dele, e usa as últimas interações daquele usuário no canal como contexto para a resposta.

### Funcionalidades

- Responde quando o bot é **mencionado** ou quando alguém **responde a uma mensagem dele**.
- Ignora mensagens de outros bots.
- Gera as respostas com o **Google Gemini** (biblioteca `google-genai`), com um *system prompt* configurável.
- Salva usuários e histórico de conversa (mensagem e resposta) com **SQLAlchemy**, separado por usuário e por canal.
- Mantém só as **5 interações mais recentes** de cada usuário em cada canal, apagando as mais antigas.
- Antes de responder, reenvia ao modelo o histórico salvo daquele usuário no canal, para dar contexto.
- Lê as chaves e a URL do banco de um arquivo `.env`, sem nada sensível no código.

### Tecnologias

- [Python](https://www.python.org/)
- [discord.py](https://discordpy.readthedocs.io/)
- [Google Gen AI SDK (`google-genai`)](https://ai.google.dev/)
- [SQLAlchemy](https://www.sqlalchemy.org/)
- [python-dotenv](https://pypi.org/project/python-dotenv/)

### Como rodar

1. Instale as dependências:

   ```bash
   pip install -r requirements.txt
   ```

2. Crie um arquivo `.env` na raiz do projeto:

   ```env
   DISCORD_API_KEY=token_do_seu_bot
   DATABASE_URL=sqlite:///gemini_bot.db   # ou a URL de outro banco suportado pelo SQLAlchemy
   GEMINI_API_KEY=sua_chave_do_gemini
   ```

3. No [Discord Developer Portal](https://discord.com/developers/applications), ative o **Message Content Intent** do bot (o código usa `intents.message_content = True`).

4. Em `app.py`, troque os valores de exemplo `system_prompt = 'System Prompt'` e `model="Gemini-Model"` pelo prompt desejado e por um modelo válido do Gemini.

5. Inicie o bot:

   ```bash
   python app.py
   ```

   Quando aparecer `Online!` no terminal, o bot está conectado.

### Autor

Desenvolvido por **Erasmo da Silva Sá Junior** — [GitHub](https://github.com/erasmossj) · [LinkedIn](https://www.linkedin.com/in/erasmo-junior-883010309/).

### Licença

Distribuído sob a [Licença MIT](./LICENSE).
