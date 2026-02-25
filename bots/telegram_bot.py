import os
import sys
import django
from pathlib import Path
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))
load_dotenv()

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from chatbot.services import ChatbotService

TELEGRAM_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
GROQ_API_KEY = os.getenv('GROQ_API_KEY')

print(f"🔑 TELEGRAM_TOKEN: {'✅' if TELEGRAM_TOKEN else '❌'}")
print(f"🔑 GROQ_API_KEY: {'✅' if GROQ_API_KEY else '❌'}")

try:
    super_ai = ChatbotService(groq_api_key=GROQ_API_KEY)
    print("\n" + "="*60)
    print("🤖 IA SUPER INTELIGENTE - FAZ TUDO SOZINHA")
    print("="*60)
    print("🧠 IA analisa, busca, formata, decide")
    print("📊 Acessa banco de dados completo")
    print("🎯 Formatação perfeita como exemplos")
    print("="*60)
except Exception as e:
    print(f"❌ Erro: {e}")
    super_ai = None


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Início - IA inteligente"""
    try:
        if not super_ai:
            await update.message.reply_text("🏥 Farmácia Saúde Total\n📱 (16) 99297-4306")
            return
        
        # Usa a IA para criar resposta de início
        start_result = await super_ai.process_message("/start", str(update.effective_user.id))
        
        text = start_result.get("text", "Bem-vindo!")
        buttons = start_result.get("buttons", [])
        
        if buttons:
            keyboard = []
            for btn in buttons:
                if "url" in btn:
                    keyboard.append([InlineKeyboardButton(btn["text"], url=btn["url"])])
                elif "callback_data" in btn:
                    keyboard.append([InlineKeyboardButton(btn["text"], callback_data=btn["callback_data"])])
            
            await update.message.reply_text(
                text,
                parse_mode='Markdown',
                reply_markup=InlineKeyboardMarkup(keyboard),
                disable_web_page_preview=True
            )
        else:
            await update.message.reply_text(text, parse_mode='Markdown')
    
    except Exception as e:
        print(f"❌ Erro start: {e}")
        # Fallback manual
        welcome_text = """Bom dia! Sou o assistente da Farmácia Saúde Total. 🤗

💡 Como posso ajudar você hoje?

• 💊 Pesquisar medicamentos
• 🤒 Recomendar para sintomas
• 💰 Consultar preços
• 🕒 Ver horários
• 🚚 Informações de entrega

Por onde vamos começar?"""
        
        keyboard = [
            [InlineKeyboardButton("💊 Pesquisar", callback_data="search")],
            [InlineKeyboardButton("🤒 Sintomas", callback_data="symptoms")],
            [InlineKeyboardButton("💬 WhatsApp", url="https://wa.me/5516992974306")]
        ]
        
        await update.message.reply_text(
            welcome_text,
            parse_mode='Markdown',
            reply_markup=InlineKeyboardMarkup(keyboard)
        )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Processa mensagem - IA super inteligente"""
    message = update.message.text
    user_id = str(update.effective_user.id)
    
    print(f"\n👤 {user_id[:6]}: {message}")
    
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
    
    try:
        if not super_ai:
            await update.message.reply_text(f"💭 {message}\n\n📱 (16) 99297-4306")
            return
        
        result = await super_ai.process_message(message, user_id)
        
        text = result.get("text", "💭")
        buttons = result.get("buttons", [])
        
        # Garante resposta mínima
        if not text or len(text.strip()) < 10:
            text = f"💭 **{message}**\n\n🏥 Farmácia Saúde Total\n📱 (16) 99297-4306"
        
        if buttons:
            keyboard = []
            for btn in buttons:
                if "url" in btn:
                    keyboard.append([InlineKeyboardButton(btn["text"], url=btn["url"])])
                elif "callback_data" in btn:
                    keyboard.append([InlineKeyboardButton(btn["text"], callback_data=btn["callback_data"])])
            
            await update.message.reply_text(
                text,
                parse_mode='Markdown',
                reply_markup=InlineKeyboardMarkup(keyboard) if keyboard else None,
                disable_web_page_preview=True
            )
        else:
            await update.message.reply_text(text, parse_mode='Markdown', disable_web_page_preview=True)
    
    except Exception as e:
        print(f"❌ Erro mensagem: {e}")
        await update.message.reply_text(
            f"💭 {message}\n\n🏥 Farmácia Saúde Total\n📱 (16) 99297-4306",
            parse_mode='Markdown'
        )


async def callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Callback - IA inteligente"""
    query = update.callback_query
    await query.answer()
    
    print(f"🔘 Callback: {query.data}")
    
    await context.bot.send_chat_action(chat_id=query.message.chat_id, action="typing")
    
    try:
        if not super_ai:
            await query.edit_message_text("📱 (16) 99297-4306")
            return
        
        result = await super_ai.handle_callback(query.data, str(query.from_user.id))
        
        text = result.get("text", "💭")
        buttons = result.get("buttons", [])
        
        if buttons:
            keyboard = []
            for btn in buttons:
                if "url" in btn:
                    keyboard.append([InlineKeyboardButton(btn["text"], url=btn["url"])])
                elif "callback_data" in btn:
                    keyboard.append([InlineKeyboardButton(btn["text"], callback_data=btn["callback_data"])])
            
            await query.edit_message_text(
                text,
                parse_mode='Markdown',
                reply_markup=InlineKeyboardMarkup(keyboard) if keyboard else None,
                disable_web_page_preview=True
            )
        else:
            await query.edit_message_text(text, parse_mode='Markdown', disable_web_page_preview=True)
    
    except Exception as e:
        print(f"❌ Callback error: {e}")
        await query.edit_message_text("📱 (16) 99297-4306")


def main():
    """Inicia bot SUPER INTELIGENTE"""
    print("\n🚀 Bot IA SUPER INTELIGENTE iniciando...")
    
    if not TELEGRAM_TOKEN:
        print("❌ Token não encontrado")
        return
    
    try:
        app = Application.builder().token(TELEGRAM_TOKEN).build()
        
        app.add_handler(CommandHandler("start", start))
        app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
        app.add_handler(CallbackQueryHandler(callback))
        
        print("\n💊 **A IA FAZ ABSOLUTAMENTE TUDO:**")
        print("1. ✅ Recebe mensagem do cliente")
        print("2. ✅ Obtém TODOS produtos do banco")
        print("3. ✅ Analisa com inteligência própria")
        print("4. ✅ Busca produtos (se necessário)")
        print("5. ✅ Formata resposta PERFEITA")
        print("6. ✅ Decide botões INTELIGENTES")
        print("7. ✅ Tudo em um único processo mental")
        print("\n🎯 **100% IA - 0% lógica programada**")
        print("⏹️ Ctrl+C para parar")
        
        app.run_polling(allowed_updates=Update.ALL_TYPES)
    
    except Exception as e:
        print(f"❌ Erro: {e}")


if __name__ == '__main__':
    main()