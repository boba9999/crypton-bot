from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler,
    CallbackQueryHandler, MessageHandler, filters, ContextTypes, ConversationHandler
)
import random
from datetime import datetime
import json
import os
from threading import Lock

BOT_TOKEN = "8582200506:AAEv3bRCtCVtLXuj2ljFnPxg_zsFUCIz6TY"
ADMIN_IDS = [1726815033, 5035178641, 1956543617]  # Список админов
BANK_NUMBER = "+79255792167"
RESET_PASSWORD = "526724www"

# -------------------- ХРАНИЛИЩА --------------------
users = {}  # user_id: {points, stars, weekly_points, weekly_stars, name, username}
pending = {}  # submission_id: {user_id, stars, points, order_id, task_type}

DATA_FILE = "users_data.json"
DATA_LOCK = Lock()

# -------------------- Функции сохранения/загрузки --------------------
def save_data():
    """Сохраняем данные с преобразованием ключей в строки"""
    current_dir = os.path.dirname(os.path.abspath(__file__))
    data_file_path = os.path.join(current_dir, DATA_FILE)
    
    with DATA_LOCK:
        try:
            users_to_save = {str(k): v for k, v in users.items()}
            with open(data_file_path, "w", encoding="utf-8") as f:
                json.dump(users_to_save, f, ensure_ascii=False, indent=4)
        except Exception as e:
            print(f"⚠️ Ошибка при сохранении данных: {e}")

def load_data():
    global users
    current_dir = os.path.dirname(os.path.abspath(__file__))
    data_file_path = os.path.join(current_dir, DATA_FILE)
    
    if os.path.exists(data_file_path):
        try:
            with open(data_file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                users = {int(k): v for k, v in data.items()}
                print(f"✅ Загружено {len(users)} пользователей")
        except json.JSONDecodeError:
            print("❌ Ошибка чтения JSON, создаем новый файл")
            users = {}
        except Exception as e:
            print(f"⚠️ Ошибка при загрузке данных: {e}")
            users = {}
    else:
        print("📁 Файл данных не найден, создаем новый")
        users = {}

def update_user_info(user_id, name, username):
    """Обновляем информацию о пользователе при каждом взаимодействии"""
    with DATA_LOCK:
        if user_id not in users:
            users[user_id] = {
                "points": 0, 
                "stars": 0, 
                "weekly_points": 0, 
                "weekly_stars": 0,
                "name": name,
                "username": username or ""
            }
        else:
            users[user_id]["name"] = name
            users[user_id]["username"] = username or ""

def get_user_display(user_id):
    """Возвращает отображаемое имя пользователя"""
    with DATA_LOCK:
        if user_id in users:
            info = users[user_id]
            if info.get("username"):
                return f"@{info['username']}"
            elif info.get("name"):
                return info["name"]
        return str(user_id)

# -------------------- ПАКЕТЫ --------------------
PACKAGES = [50, 100, 250, 500, 1000, 2500, 9999]
PRICE_PER_STAR = 1.6
POINTS_PER_50_STARS = 5

# -------------------- КЛАВИАТУРЫ --------------------
def main_menu(uid):
    with DATA_LOCK:
        points = users.get(uid, {}).get("points", 0)
    buttons = [
        [InlineKeyboardButton("💫 Купить звёзды", callback_data="buy")],
        [InlineKeyboardButton(f"🏆 Конкурс (Баллы: {points})", callback_data="contest")],
        [InlineKeyboardButton("📊 Статистика", callback_data="stats")],
        [InlineKeyboardButton("❓ Помощь", callback_data="help")]
    ]
    if uid in ADMIN_IDS:
        buttons.append([InlineKeyboardButton("⚙ Админ-панель", callback_data="admin")])
    return InlineKeyboardMarkup(buttons)

def contest_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("👍 Реакция (+1)", callback_data="task_react")],
        [InlineKeyboardButton("💬 Комментарий (+3)", callback_data="task_comment")],
        [InlineKeyboardButton("💫 Покупка звёзд", callback_data="task_buy")],
        [InlineKeyboardButton("👥 Пригласить друга (+10)", callback_data="task_invite")],
        [InlineKeyboardButton("🏆 Таблица лидеров", callback_data="leaders")],
        [InlineKeyboardButton("⬅ Назад", callback_data="main")]
    ])

def buy_menu():
    buttons = []
    for stars in PACKAGES:
        points = (stars // 50) * POINTS_PER_50_STARS
        buttons.append([InlineKeyboardButton(f"{stars} ⭐ = {points} баллов", callback_data=f"buy_{stars}")])
    buttons.append([InlineKeyboardButton("⬅ Назад", callback_data="main")])
    return InlineKeyboardMarkup(buttons)

def admin_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Проверка заявок", callback_data="admin_tasks")],
        [InlineKeyboardButton("📊 Статистика пользователей", callback_data="admin_stats")],
        [InlineKeyboardButton("🗑 Обнуление конкурса", callback_data="admin_reset")],
        [InlineKeyboardButton("⬅ Назад", callback_data="main")]
    ])

# -------------------- КОМАНДЫ АДМИНОВ --------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    update_user_info(uid, update.effective_user.full_name, update.effective_user.username)
    save_data()
    await update.message.reply_text(
        "👋 Добро пожаловать в бота [КрипTON](https://t.me/CrypTON_true)!\nВыберите действие:",
        reply_markup=main_menu(uid),
        parse_mode="Markdown"
    )

async def backup_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Создает и отправляет резервную копию данных (только для админов)"""
    uid = update.effective_user.id
    if uid not in ADMIN_IDS:
        await update.message.reply_text("❌ Только для администраторов")
        return
    
    # Создаем имя файла с датой и временем
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_filename = f"backup_{timestamp}.json"
    
    # Путь где будет создан файл
    current_dir = os.path.dirname(os.path.abspath(__file__))
    backup_path = os.path.join(current_dir, backup_filename)
    
    # Сообщаем что начинаем
    await update.message.reply_text("🔄 Создаю резервную копию...")
    
    try:
        # Блокируем доступ к данным на время создания копии
        with DATA_LOCK:
            # Создаем копию данных
            backup_data = {
                "timestamp": timestamp,
                "total_users": len(users),
                "users": {str(k): v for k, v in users.items()}
            }
            
            # Сохраняем в файл
            with open(backup_path, "w", encoding="utf-8") as f:
                json.dump(backup_data, f, ensure_ascii=False, indent=4)
        
        # Получаем информацию о файле
        file_size = os.path.getsize(backup_path)
        file_size_kb = file_size / 1024
        
        # Отправляем файл админу
        with open(backup_path, 'rb') as file:
            await update.message.reply_document(
                document=file,
                filename=backup_filename,
                caption=(
                    f"📦 Резервная копия создана\n"
                    f"📅 Дата: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}\n"
                    f"👥 Пользователей: {len(users)}\n"
                    f"📏 Размер: {file_size_kb:.1f} КБ\n"
                    f"💾 Сохраните этот файл в надежном месте!"
                )
            )
        
        # Удаляем временный файл с сервера
        os.remove(backup_path)
        
        # Логируем в консоль
        print(f"✅ Создан бэкап: {backup_filename}, пользователей: {len(users)}")
        
    except Exception as e:
        await update.message.reply_text(f"❌ Ошибка при создании бэкапа: {str(e)}")
        print(f"❌ Ошибка бэкапа: {e}")

async def backups_list_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает список доступных бэкапов"""
    uid = update.effective_user.id
    if uid not in ADMIN_IDS:
        await update.message.reply_text("❌ Только для администраторов")
        return
    
    current_dir = os.path.dirname(os.path.abspath(__file__))
    
    # Ищем файлы бэкапов
    backup_files = []
    for filename in os.listdir(current_dir):
        if filename.startswith(('backup_', 'auto_backup_')) and filename.endswith('.json'):
            file_path = os.path.join(current_dir, filename)
            if os.path.exists(file_path):
                try:
                    size = os.path.getsize(file_path)
                    created = datetime.fromtimestamp(os.path.getctime(file_path))
                    
                    # Читаем информацию о пользователях
                    with open(file_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        user_count = data.get('total_users', '?')
                    
                    backup_files.append((filename, size, created, user_count))
                except:
                    continue
    
    if not backup_files:
        await update.message.reply_text("📭 Бэкапы не найдены")
        return
    
    # Сортируем по дате (новые первые)
    backup_files.sort(key=lambda x: x[2], reverse=True)
    
    text = "📁 ДОСТУПНЫЕ БЭКАПЫ:\n\n"
    for i, (filename, size, created, user_count) in enumerate(backup_files[:10], 1):
        size_kb = size / 1024
        text += f"{i}. **{filename}**\n"
        text += f"   📅 {created.strftime('%d.%m.%Y %H:%M')}\n"
        text += f"   👥 Пользователей: {user_count}\n"
        text += f"   📏 Размер: {size_kb:.1f} КБ\n\n"
    
    text += f"ℹ️ Всего бэкапов: {len(backup_files)}\n"
    text += f"📂 Папка: `{current_dir}`\n\n"
    text += "💡 Используйте /backup чтобы создать новый бэкап"
    
    await update.message.reply_text(text, parse_mode="Markdown")

# -------------------- CALLBACK HANDLER --------------------
async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    uid = q.from_user.id
    data = q.data
    
    # Обновляем информацию о пользователе при каждом взаимодействии
    update_user_info(uid, q.from_user.full_name, q.from_user.username)
    save_data()

    # Главное меню
    if data == "main":
        await q.message.edit_text("Главное меню:", reply_markup=main_menu(uid))
        return

    # Статистика
    if data == "stats":
        with DATA_LOCK:
            u = users[uid].copy()
        await q.message.edit_text(
            f"📊 Ваша статистика:\n⭐ Звёзды: {u['stars']}\n🏆 Баллы: {u['points']}",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅ Назад", callback_data="main")]])
        )
        return

    # Помощь
    if data == "help":
        await q.message.edit_text(
            "Если возникли вопросы или проблемы, обратитесь к администратору:\n@boba_9_9",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅ Назад", callback_data="main")]])
        )
        return

    # Конкурс
    if data == "contest":
        await q.message.edit_text(
            "👋 Привет! \nЭто конкурс активности.\n"
            "Зарабатывай баллы и выигрывай подарки.\n"
            "Активности:\n"
            "• Реакции (+1 балл)\n"
            "• Комментарии (+3 балла)\n"
            "• Покупка звёзд (по количеству)\n"
            "• Пригласить друга (+10 баллов)\n"
            "😁 Итоги в конце каждой недели. Удачи!\n"
            "Выберите действие:",
            reply_markup=contest_menu()
        )
        return

    # Задания
    if data.startswith("task_"):
        if data == "task_buy":
            await q.message.edit_text("Выберите пакет:", reply_markup=buy_menu())
            return

        pts = {"task_react":1, "task_comment":3, "task_invite":10}.get(data, 0)
        sid = random.randint(100000,999999)
        task_names = {"task_react":"Реакция (+1)", "task_comment":"Комментарий (+3)",
                      "task_invite":"Пригласить друга (+10)", "task_buy":"Покупка звёзд"}
        pending[sid] = {"user": uid, "stars": 0, "points": pts, "order_id": None, "task_type": task_names.get(data, "Задание")}

        if data == "task_invite":
            await q.message.reply_text(
                "👥 Пригласите друга и пришлите скрин, что он подписался на канал.\nПосле проверки вы получите +10 баллов!",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅ Назад", callback_data="contest")]])
            )
        else:
            await q.message.reply_text(
                "📸 Отправьте скрин выполнения задания",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅ Назад", callback_data="contest")]])
            )
        return

    # Лидеры
    if data == "leaders":
        with DATA_LOCK:
            sorted_users = sorted(users.items(), key=lambda x: x[1]["points"], reverse=True)
        text = "🏆 ТОП УЧАСТНИКОВ:\n"
        for i, (uid_, info) in enumerate(sorted_users[:10], 1):
            display_name = get_user_display(uid_)
            text += f"{i}. {display_name} — {info['points']} баллов\n"
        await q.message.edit_text(text, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅ Назад", callback_data="contest")]]))
        return

    # Покупка с проверкой времени - ИСПРАВЛЕННЫЙ БЛОК
    if data == "buy":
        await q.message.edit_text("Выберите пакет:", reply_markup=buy_menu())
        return

    if data.startswith("buy_"):
        # Проверяем текущее время (по МСК = UTC+3)
        from datetime import datetime
        now = datetime.utcnow()
        moscow_hour = (now.hour + 3) % 24  # UTC+3
        moscow_minute = now.minute
        
        # Форматируем время
        current_time = f"{(moscow_hour):02d}:{moscow_minute:02d}"
        
        # Определяем режим работы
        is_night_mode = 1 <= moscow_hour < 9  # С 1:00 до 9:00 - ночной режим
        
        stars = int(data.split("_")[1])
        points = (stars // 50) * POINTS_PER_50_STARS
        price = stars * PRICE_PER_STAR
        order_id = random.randint(100000, 999999)
        sid = random.randint(100000, 999999)
        pending[sid] = {"user": uid, "stars": stars, "points": points, "order_id": order_id, "task_type": "Покупка звёзд"}

        # Базовое сообщение
        message = (
            f"💫 *ПОКУПКА ЗВЁЗД* 💫\n"
            f"▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n\n"
            f"📦 *Выбранный пакет:*\n"
            f"   ⭐ {stars} звёзд\n"
            f"   💰 {price} ₽\n"
            f"   🏆 +{points} баллов\n\n"
            f"💳 *Данные для оплаты:*\n"
            f"   🏦 Банк: `Т-Банк`\n"
            f"   📱 Номер: `{BANK_NUMBER}`\n"
            f"   💵 Сумма: `{price} ₽`\n"
            f"   🆔 Номер заказа: `{order_id}`\n"
            f"   📝 Комментарий: `{order_id}`\n\n"
            f"ℹ️ *Инструкция:*\n"
            f"1. Переведите {price} ₽ на номер выше\n"
            f"2. В комментарии укажите номер заказа\n"
            f"3. Нажмите «Я оплатил»\n\n"
        )
        
        # Добавляем информацию о времени
        if is_night_mode:
            message += (
                f"🌙 *НОЧНОЙ РЕЖИМ* 🌙\n"
                f"Сейчас: {current_time} (по МСК)\n\n"
                f"⚠️ *Касса работает с 9:00 до 00:00*\n"
                f"📋 *Но вы все равно можете оплатить:*\n"
                f"• Перевод будет принят\n"
                f"• Проверка пройдет утром после 9:00\n"
                f"• Баллы и звёзды начислятся утром\n\n"
                f"✅ *После оплаты:*\n"
                f"Нажмите «Я оплатил» и ждите проверки утром\n\n"
                f"⏰ *Проверка:* после 9:00 утра\n"
            )
        else:
            message += (
                f"🕐 *Время работы кассы:*\n"
                f"   С 9:00 до 00:00 (по МСК)\n"
                f"   Сейчас: {current_time}\n\n"
                f"✅ *После оплаты:*\n"
                f"Нажмите кнопку «Я оплатил» ниже\n\n"
                f"⏰ *Проверка:* 5-10 минут\n"
            )
        
        message += f"▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬"

        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("Я оплатил", callback_data=f"paid_{sid}")],
            [InlineKeyboardButton("⬅ Назад", callback_data="main")]
        ])
        await q.message.edit_text(message, reply_markup=kb, parse_mode="Markdown")
        return

    # Оплата подтверждение с учетом времени
    if data.startswith("paid_"):
        sid = int(data.split("_")[1])
        if sid in pending:
            info = pending[sid]
            stars = info["stars"]
            points = info["points"]
            price = stars * PRICE_PER_STAR

            # Проверяем время для умного сообщения
            from datetime import datetime
            now = datetime.utcnow()
            moscow_hour = (now.hour + 3) % 24  # UTC+3
            
            if 1 <= moscow_hour < 9:  # Ночное время
                await context.bot.send_message(
                    uid,
                    "✅ Заявка на оплату получена! 🌙\n\n"
                    "⏰ *Сейчас ночное время*\n"
                    "📋 Перевод будет проверен утром после 9:00 (по МСК)\n"
                    "💤 Спасибо за оплату, проверка пройдет после 9:00 утра!"
                )
            else:
                await context.bot.send_message(
                    uid,
                    "✅ Заявка на оплату получена! Администратор проверит перевод в течение 5-10 минут."
                )

            # Отправка всем админам
            for admin in ADMIN_IDS:
                try:
                    await context.bot.send_message(
                        chat_id=admin,
                        text=(
                            f"💰 *НОВАЯ ОПЛАТА*\n"
                            f"👤 @{update.callback_query.from_user.username if update.callback_query.from_user.username else uid}\n"
                            f"⭐ {stars} звёзд\n"
                            f"💵 {price} ₽\n"
                            f"🏆 +{points} баллов\n"
                            f"🆔 {info['order_id']}"
                        ),
                        reply_markup=InlineKeyboardMarkup([
                            [InlineKeyboardButton("✅ Подтвердить", callback_data=f"approve_{sid}"),
                             InlineKeyboardButton("❌ Отклонить", callback_data=f"reject_{sid}")]
                        ])
                    )
                except Exception as e:
                    print(f"Ошибка при отправке администратору {admin}: {e}")
        return

    # Подтверждение/отклонение
    if data.startswith("approve_") or data.startswith("reject_"):
        if uid not in ADMIN_IDS:
            await q.answer("Нет доступа")
            return
        sid = int(data.split("_")[1])
        if sid not in pending:
            await q.answer("Заявка не найдена")
            return
        info = pending.pop(sid)
        target = info["user"]
        stars = info["stars"]
        points = info["points"]
        task_type = info.get("task_type","Задание")

        user_display = get_user_display(target)

        if data.startswith("approve"):
            with DATA_LOCK:
                if target not in users:
                    users[target] = {"points": 0, "stars": 0, "weekly_points": 0, "weekly_stars": 0}
                users[target]["points"] += points
                users[target]["stars"] += stars
                users[target]["weekly_points"] += points
                users[target]["weekly_stars"] += stars
            save_data()

            if task_type == "Покупка звёзд":
                await context.bot.send_message(
                    chat_id=target,
                    text="✅ Ваша заявка одобрена!\n\n🏆 Баллы уже зачислены на ваш счет\n⭐ Звёзды будут начислены в ближайшее время (примерно 5-10 минут)"
                )
            else:
                await context.bot.send_message(
                    chat_id=target,
                    text="✅ Заявка одобрена, баллы начислены."
                )

            for admin in ADMIN_IDS:
                await context.bot.send_message(
                    chat_id=admin,
                    text=f"✅ {user_display} — {task_type} — начислено: {points} баллов, {stars} ⭐️\nПодтвердил: @{q.from_user.username if q.from_user.username else q.from_user.first_name}"
                )
        else:
            await context.bot.send_message(
                chat_id=target,
                text="❌ Заявка отклонена. Баллы и звёзды не начислены."
            )
            for admin in ADMIN_IDS:
                await context.bot.send_message(
                    chat_id=admin,
                    text=f"❌ {user_display} — {task_type} отклонено\nОтказал: @{q.from_user.username if q.from_user.username else q.from_user.first_name}"
                )

    # Админ-панель
    if data == "admin":
        if uid not in ADMIN_IDS:
            await q.answer("Нет доступа")
            return
        await q.message.edit_text("🏅 Админ-панель:", reply_markup=admin_menu())
        return

    # Проверка заявок
    if data == "admin_tasks":
        if uid not in ADMIN_IDS:
            await q.answer("Нет доступа")
            return
        text = "📌 Заявки на проверку:\n"
        kb = []
        for sid, info in pending.items():
            uid_ = info["user"]
            points = info["points"]
            stars = info["stars"]
            task_type = info.get("task_type", "Задание")
            
            user_display = get_user_display(uid_)
            
            text += f"{sid}. {user_display} — {task_type} (+{points} баллов)\n"
            kb.append([InlineKeyboardButton(f"✅ Подтвердить {sid}", callback_data=f"approve_{sid}"),
                       InlineKeyboardButton(f"❌ Отклонить {sid}", callback_data=f"reject_{sid}")])
        kb.append([InlineKeyboardButton("⬅ Назад", callback_data="main")])
        await q.message.edit_text(text or "Заявок нет", reply_markup=InlineKeyboardMarkup(kb))
        return

    # Статистика пользователей
    if data == "admin_stats":
        if uid not in ADMIN_IDS:
            await q.answer("Нет доступа")
            return
        
        with DATA_LOCK:
            total_points = sum(u["points"] for u in users.values())
            total_stars = sum(u["stars"] for u in users.values())
            weekly_points = sum(u["weekly_points"] for u in users.values())
            weekly_stars = sum(u["weekly_stars"] for u in users.values())
            
            # Топ-5 за все время
            all_time_top = sorted(users.items(), key=lambda x: x[1]["points"], reverse=True)[:5]
            # Топ-5 за неделю
            weekly_top = sorted(users.items(), key=lambda x: x[1]["weekly_points"], reverse=True)[:5]
        
        # Информация о файле данных
        current_dir = os.path.dirname(os.path.abspath(__file__))
        data_file_path = os.path.join(current_dir, DATA_FILE)
        
        if os.path.exists(data_file_path):
            size = os.path.getsize(data_file_path)
            file_info = f"📁 Файл данных: {size/1024:.1f} КБ\n"
        else:
            file_info = "📁 Файл данных: не найден\n"
        
        text = "📊 ОБЩАЯ СТАТИСТИКА:\n"
        text += f"👥 Всего пользователей: {len(users)}\n"
        text += f"🏆 Всего баллов: {total_points}\n"
        text += f"⭐ Всего звёзд: {total_stars}\n"
        text += f"📅 Баллов за неделю: {weekly_points}\n"
        text += f"📅 Звёзд за неделю: {weekly_stars}\n"
        text += file_info + "\n"
        
        text += "🏆 ТОП-5 ВСЕГДА:\n"
        for i, (uid_, info) in enumerate(all_time_top, 1):
            name = get_user_display(uid_)
            text += f"{i}. {name} — {info['points']} баллов\n"
        
        text += "\n📅 ТОП-5 ЗА НЕДЕЛЮ:\n"
        for i, (uid_, info) in enumerate(weekly_top, 1):
            name = get_user_display(uid_)
            text += f"{i}. {name} — {info['weekly_points']} баллов\n"
        
        await q.message.edit_text(text, reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅ Назад", callback_data="main")]]))
        return

    # Обнуление конкурса
    if data == "admin_reset":
        if uid not in ADMIN_IDS:
            await q.answer("Нет доступа")
            return
        await q.message.reply_text("Введите пароль для обнуления конкурса:")
        return "WAIT_PASSWORD"

# -------------------- ОБРАБОТКА ПАРОЛЯ --------------------
async def reset_password_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.message.from_user.id
    if uid not in ADMIN_IDS:
        await update.message.reply_text("Нет доступа")
        return ConversationHandler.END

    if update.message.text.strip() == RESET_PASSWORD:
        with DATA_LOCK:
            for u in users.values():
                u["points"] = 0
                u["weekly_points"] = 0
                u["weekly_stars"] = 0
        save_data()
        text = f"🗑 Конкурс обнулён администратором @{update.message.from_user.username if update.message.from_user.username else update.message.from_user.first_name} в {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
        for admin in ADMIN_IDS:
            await context.bot.send_message(chat_id=admin, text=text)
        await update.message.reply_text("✅ Конкурс успешно обнулён!")
    else:
        await update.message.reply_text("❌ Неверный пароль. Обнуление не выполнено.")
    return ConversationHandler.END

# -------------------- Фото --------------------
async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.message.from_user.id
    update_user_info(uid, update.message.from_user.full_name, update.message.from_user.username)
    
    for sid, data in pending.items():
        if data["user"] == uid and data["stars"] == 0:
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ Принять", callback_data=f"approve_{sid}"),
                 InlineKeyboardButton("❌ Отклонить", callback_data=f"reject_{sid}")]
            ])
            task_type = data.get("task_type", "Задание")
            for admin in ADMIN_IDS:
                try:
                    await context.bot.send_photo(
                        chat_id=admin,
                        photo=update.message.photo[-1].file_id,
                        caption=f"Проверка от @{update.message.from_user.username}\nЗадание: {task_type}",
                        reply_markup=kb
                    )
                except Exception as e:
                    print(f"Ошибка при отправке админу {admin}: {e}")
            await update.message.reply_text("⏳ Скрин отправлен на проверку, администрация проверяет.")
            return

# -------------------- СТАРТ --------------------
def main():
    load_data()
    
    conv_handler = ConversationHandler(
        entry_points=[CallbackQueryHandler(buttons)],
        states={"WAIT_PASSWORD": [MessageHandler(filters.TEXT & ~filters.COMMAND, reset_password_handler)]},
        fallbacks=[],
        per_message=False
    )

    app = ApplicationBuilder().token(BOT_TOKEN).build()
    
    # Регистрируем команды
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("backup", backup_command))          # 📦 Создать бэкап
    app.add_handler(CommandHandler("backups", backups_list_command))   # 📁 Список бэкапов
    app.add_handler(conv_handler)
    app.add_handler(CallbackQueryHandler(buttons))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    
    print("="*60)
    print("🤖 БОТ ЗАПУЩЕН")
    print("="*60)
    print(f"👥 Пользователей: {len(users)}")
    print("💾 Система бэкапов: АКТИВИРОВАНА")
    print("🕐 Время работы кассы: 9:00-00:00 (по МСК)")
    print("="*60)
    print("\n📋 КОМАНДЫ ДЛЯ АДМИНОВ:")
    print("/backup  - создать резервную копию")
    print("/backups - список бэкапов")
    print("="*60)
    
    app.run_polling()

if __name__ == "__main__":
    main()
