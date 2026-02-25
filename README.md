<div align="center">
  <img width="200" src="https://cdn-icons-png.flaticon.com/512/6231/6231457.png">
</div>

---

<h1 align="center"><img width="40" src="https://cdn-icons-png.flaticon.com/512/8943/8943377.png" />Chatbot com IA</h1>

> [!NOTE]
> <h3>🏗️ STATUS: em construção 🚧</h3>
---

<h2 align="center">📖 Sobre</h2>

<p align="center">
  <strong>O chatbot mais inteligente que você pode ter.</strong><br><br>
  Este não é um bot com respostas programadas. É um <strong>backend em Django</strong> que entrega <strong>assistentes virtuais com IA de verdade</strong> via <strong>Telegram</strong> (e pronto para WhatsApp, web ou qualquer canal).<br><br>
  A IA (<strong>Groq/LLaMA 3.1</strong>) processa mensagens em tempo real, entende <strong>intenções complexas</strong> (produto, sintoma, localização, pagamento, entrega), consulta o banco de dados, faz <strong>busca fuzzy com correção ortográfica automática</strong>, recomenda produtos baseado em sintomas, calcula <strong>frete por CEP com geolocalização real</strong>, formata respostas perfeitas com botões contextuais e mantém estado da conversa por usuário.<br><br>
  <strong>Tudo isso com uma arquitetura modular que permite trocar o nicho (farmácia, petshop, e-commerce, suporte), o provedor de IA (Groq, OpenAI, Gemini, Claude, modelos locais) ou a plataforma de entrega (Telegram, WhatsApp, web).</strong>
</p>


---

<h2 align="center">✔ O projeto contém:</h2>

✅ Processamento com IA<br>
✅ Busca inteligente<br>
✅ Recomendação de solução por problema<br>
✅ Frete por CEP via API<br>
✅ Multi-plataforma<br>
✅ Painel administrativo<br>
✅ Botões dinâmicos<br>
✅ Integração com banco de dados relacional<br>

---

<h2 align="center" >🚀 Instalando</h2>

## Clone o repositório
```
git clone https://github.com/gabriell-c/Chatbot-com-IA
```

## Acesse o diretório do projeto

```
python -m venv venv
venv\Scripts\activate
```

## Instale as dependências
```
pip install -r requirements.txt
```

## Aplique as migrations do banco de dados

```
python manage.py migrate
```

## Crie um usuário administrador

```
python manage.py createsuperuser
```

## Inicie o servidor

```
python manage.py runserver
```

## Execute o arquivo do bot

```
python bots/telegram_bot.py
```

Acesse o painel administrativo http://127.0.0.1:8000/admin

<h2 align="center">💻Preview</h2>

<img src="read_me/readme1.png" alt="Previw_desktop1"></img>
<br>
<br>
<img src="read_me/readme2.png" alt="Previw_desktop2"></img>
<br>
<br>


---

<h2 align="center">🛠 Tecnologias usadas</h2>
<div align="center">
  <img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/Django-092E20?style=for-the-badge&logo=django&logoColor=white" alt="Django" />
  <img src="https://img.shields.io/badge/MySQL-005C84?style=for-the-badge&logo=mysql&logoColor=white" alt="MySQL" />
  <img src="https://img.shields.io/badge/Groq-f55036?style=for-the-badge&logo=goodreads&logoColor=white" alt="Groq" />
  <img src="https://img.shields.io/badge/Telegram_Bot-26A5E4?style=for-the-badge&logo=telegram&logoColor=white" alt="Telegram Bot" />
  <img src="https://img.shields.io/badge/Unfold_Admin-4B4B4B?style=for-the-badge&logo=django&logoColor=white" alt="Django Unfold" />
</div>

---

<h2 align="center">📝Licença</h2>

<p align="center">
   Este repositório está sob licença MIT. Você pode ver o arquivo <a href="https://github.com/gabriell-c/Chatbot-com-IA/blob/main/LICENSE"> LICENSE</a>
   para mais detalhes. 😉
</p>
