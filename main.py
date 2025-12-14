import os
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    CallbackQueryHandler,
    ContextTypes,
    CallbackContext
)
from telegram.error import TelegramError

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Конфигурация (замените на свои данные)
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "YOUR_BOT_TOKEN")
CHANNEL_ID = os.getenv("CHANNEL_ID", "-100XXXXXXXXXX")  # ID канала/группы куда пересылать

# Глобальные переменные для хранения данных
user_data_storage = {}  # Для временного хранения сообщений

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    welcome_text = """
👋 Привет! Я бот-пересылка для канала.

📤 Отправь мне любое сообщение (текст, фото, документ, видео, голосовое), и я перешлю его в канал.

⚠️ Сообщения будут отправлены анонимно, но администраторы смогут ответить тебе через бота.

❓ Для помощи используй /help
"""
    await update.message.reply_text(welcome_text)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /help"""
    help_text = """
📋 Доступные команды:

/start - Начать работу с ботом
/help - Показать это сообщение
/status - Проверить статус бота

📤 Просто отправьте:
- Текстовое сообщение
- Фотографию (с подписью или без)
- Видео
- Документы
- Голосовые сообщения
- Стикеры
- Видео-сообщения

🔄 Все будет переслано в канал, а администраторы смогут ответить вам.
"""
    await update.message.reply_text(help_text)

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Проверка статуса бота"""
    await update.message.reply_text("✅ Бот работает исправно!")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка входящих сообщений от пользователей"""
    try:
        user = update.effective_user
        message = update.message
        
        # Сохраняем данные пользователя
        user_data_storage[message.message_id] = {
            'user_id': user.id,
            'username': user.username,
            'first_name': user.first_name,
            'message_id': message.message_id
        }
        
        # Отправляем сообщение в канал
        if message.text:
            # Текстовое сообщение
            sent_message = await context.bot.send_message(
                chat_id=CHANNEL_ID,
                text=message.text,
                parse_mode='HTML'
            )
        elif message.photo:
            # Фото
            photo = message.photo[-1]
            caption = message.caption if message.caption else ""
            sent_message = await context.bot.send_photo(
                chat_id=CHANNEL_ID,
                photo=photo.file_id,
                caption=caption,
                parse_mode='HTML'
            )
        elif message.video:
            # Видео
            sent_message = await context.bot.send_video(
                chat_id=CHANNEL_ID,
                video=message.video.file_id,
                caption=message.caption if message.caption else "",
                parse_mode='HTML'
            )
        elif message.document:
            # Документ
            sent_message = await context.bot.send_document(
                chat_id=CHANNEL_ID,
                document=message.document.file_id,
                caption=message.caption if message.caption else "",
                parse_mode='HTML'
            )
        elif message.voice:
            # Голосовое сообщение
            sent_message = await context.bot.send_voice(
                chat_id=CHANNEL_ID,
                voice=message.voice.file_id
            )
        elif message.sticker:
            # Стикер
            sent_message = await context.bot.send_sticker(
                chat_id=CHANNEL_ID,
                sticker=message.sticker.file_id
            )
        else:
            await message.reply_text("❌ Этот тип сообщения не поддерживается.")
            return
        
        # Отправляем вторым сообщением информацию об отправителе
        user_info = (
            f"📨 Отправитель:\n"
            f"🆔 ID: {user.id}\n"
            f"👤 Имя: {user.first_name}\n"
            f"📛 Username: @{user.username if user.username else 'не указан'}"
        )
        
        # Отправляем кнопку для ответа
        keyboard = [[
            InlineKeyboardButton(
                "📨 Ответить отправителю", 
                callback_data=f"reply_{user.id}_{message.message_id}"
            )
        ]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await context.bot.send_message(
            chat_id=CHANNEL_ID,
            text=user_info,
            reply_markup=reply_markup,
            reply_to_message_id=sent_message.message_id
        )
        
        # Подтверждаем отправку пользователю
        await message.reply_text("✅ Ваше сообщение отправлено в канал!")
        
    except Exception as e:
        logger.error(f"Ошибка при обработке сообщения: {e}")
        await update.message.reply_text("❌ Произошла ошибка при отправке сообщения.")

async def handle_channel_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка ответов в канале"""
    if update.channel_post and update.channel_post.reply_to_message:
        try:
            replied_message = update.channel_post.reply_to_message
            
            # Ищем информацию об отправителе
            target_user_id = None
            
            # Ищем в тексте сообщения ID пользователя
            if replied_message.text and "Отправитель:" in replied_message.text:
                for line in replied_message.text.split('\n'):
                    if "ID:" in line:
                        target_user_id = int(line.split(":")[1].strip())
                        break
            
            # Если не нашли в тексте, проверяем кнопку
            if not target_user_id and replied_message.reply_markup:
                # Пытаемся извлечь из callback_data
                for row in replied_message.reply_markup.inline_keyboard:
                    for button in row:
                        if button.callback_data and button.callback_data.startswith('reply_'):
                            target_user_id = int(button.callback_data.split('_')[1])
                            break
            
            if target_user_id:
                # Пересылаем ответ пользователю
                if update.channel_post.text:
                    await context.bot.send_message(
                        chat_id=target_user_id,
                        text=f"📩 Ответ от администратора:\n\n{update.channel_post.text}"
                    )
                elif update.channel_post.photo:
                    await context.bot.send_photo(
                        chat_id=target_user_id,
                        photo=update.channel_post.photo[-1].file_id,
                        caption=f"📩 Ответ от администратора:\n\n{update.channel_post.caption if update.channel_post.caption else ''}"
                    )
                
                # Уведомляем в канале
                await context.bot.send_message(
                    chat_id=CHANNEL_ID,
                    text=f"✅ Ответ отправлен пользователю ID: {target_user_id}",
                    reply_to_message_id=update.channel_post.message_id
                )
                
        except Exception as e:
            logger.error(f"Ошибка при отправке ответа: {e}")

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка нажатий на кнопки"""
    query = update.callback_query
    await query.answer()
    
    if query.data.startswith('reply_'):
        # Отправляем инструкцию для ответа
        await query.edit_message_text(
            text=f"📨 Для ответа пользователю, ответьте (reply) на это сообщение текстом или медиа.",
            reply_markup=None
        )

async def error_handler(update: Update, context: CallbackContext):
    """Обработчик ошибок"""
    logger.error(f"Ошибка: {context.error}")
    if update and update.effective_message:
        await update.effective_message.reply_text("❌ Произошла ошибка. Попробуйте позже.")

def main():
    """Запуск бота"""
    # Создаем Application
    application = Application.builder().token(TOKEN).build()
    
    # Добавляем обработчики команд
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("status", status))
    
    # Добавляем обработчик кнопок
    application.add_handler(CallbackQueryHandler(button_callback))
    
    # Добавляем обработчик сообщений от пользователей
    application.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND, handle_message
    ))
    application.add_handler(MessageHandler(
        filters.PHOTO | filters.VIDEO | filters.DOCUMENT | 
        filters.VOICE | filters.STICKER | filters.VIDEO_NOTE,
        handle_message
    ))
    
    # Добавляем обработчик сообщений в канале (для ответов)
    application.add_handler(MessageHandler(
        filters.ChatType.CHANNEL, handle_channel_reply
    ))
    
    # Добавляем обработчик ошибок
    application.add_error_handler(error_handler)
    
    # Запускаем бота
    print("🤖 Бот запущен...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()