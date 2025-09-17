from telebot import types
import telebot
import json
from threading import Thread
import time
from collections import defaultdict



ADMIN_ID = "TG-ID админа"

token = "ВАШ ТОКЕН"
bot = telebot.TeleBot(token)

@bot.message_handler(commands=['start'])
def start(message):
    bot.send_message(message.chat.id, """Рад приветствовать вас/тебя! Я бот компаньон, созданный для улучшения, и добавления комфорта в связи между подчиненными и их покровителями.
     Напиши/те /help чтобы получить список команд""")

@bot.message_handler(commands=['help'])
def help(message):
    bot.send_message(message.chat.id, """
    /YaNePan -- зарегистрироваться как простолюдин
    /YaPan -- зарегистрироваться как должностное лицо/рыцарь/дворянин
    /uvolitsa -- сообщить покровителю о невозможности учавствовать в событии (для подчиненных)
    /vestochka -- отправить весть по всему королевству
    /lvestochka -- отправить весть по своему подданству
    /opros -- запустить опрос по всему королевству
    /lopros -- запустить опрос по своему подданству
    """)

def load_weather_options():
    with open('pogoda.txt', 'r', encoding='utf-8') as file:
        weather_options = [line.strip() for line in file if line.strip()]
    return weather_options


#ОТПРАВЛЯЕМ ОПРОС
     # Ваш chat_id

# Хранилище
active_polls = {}  # {chat_id: message_id}
global_results = defaultdict(int)
poll_data = {}  # Для хранения данных опроса

@bot.message_handler(commands=['opros'])
def start_poll_command(message):
    if message.from_user.id != ADMIN_ID:
        return bot.send_message(message.chat.id, "⛔ Доступ запрещен")

    # Запрашиваем время работы опроса в минутах
    msg = bot.send_message(
        message.chat.id,
        "⏳ На сколько минут оставить опрос активным?\n"
        "Минимум 1 минута, максимум 1440 (24 часа):"
    )
    bot.register_next_step_handler(msg, process_duration_step)

def process_duration_step(message):
    try:
        minutes = int(message.text)
        if not 1 <= minutes <= 1440:
            raise ValueError("Некорректное время (1-1440 минут)")

        poll_data['duration_minutes'] = minutes
        poll_data['duration_seconds'] = minutes * 60  # Конвертируем в секунды

        # Запрашиваем вопрос опроса
        msg = bot.send_message(message.chat.id, "📝 Введите вопрос для опроса:")
        bot.register_next_step_handler(msg, process_question_step)
    except Exception as e:
        bot.reply_to(message, f"❌ Ошибка: {str(e)}\nПопробуйте снова /startpoll")

def process_question_step(message):
    try:
        poll_data['question'] = message.text

        # Запрашиваем варианты ответов
        msg = bot.send_message(
            message.chat.id,
            "📋 Введите варианты ответов (каждый с новой строки):\n"
            "Например:\nPython\nJavaScript\nC++\nJava\nДругое"
        )
        bot.register_next_step_handler(msg, process_options_step)
    except Exception as e:
        bot.reply_to(message, f"❌ Ошибка: {str(e)}")

def process_options_step(message):
    try:
        options = [opt.strip() for opt in message.text.split('\n') if opt.strip()]

        if len(options) < 2:
            raise ValueError("Нужно минимум 2 варианта ответа")

        poll_data['options'] = options

        # Подтверждаем данные
        confirm_text = (
            "✅ Данные опроса:\n\n"
            f"⏱ Длительность: {poll_data['duration_minutes']} мин. ({poll_data['duration_seconds']} сек.)\n"
            f"📝 Вопрос: {poll_data['question']}\n\n"
            "📋 Варианты:\n" + "\n".join(f"• {opt}" for opt in poll_data['options'])
        )

        markup = telebot.types.ReplyKeyboardMarkup(one_time_keyboard=True)
        markup.add("✅ Да, отправить", "❌ Нет, отменить")

        msg = bot.send_message(
            message.chat.id,
            confirm_text + "\n\nПодтверждаете отправку опроса?",
            reply_markup=markup
        )
        bot.register_next_step_handler(msg, process_confirmation_step)
    except Exception as e:
        bot.reply_to(message, f"❌ Ошибка: {str(e)}")

def process_confirmation_step(message):
    try:
        if message.text.lower() in ['да', '✅ да, отправить']:
            bot.send_message(message.chat.id, "🔄 Начинаю рассылку...", reply_markup=telebot.types.ReplyKeyboardRemove())
            send_polls_to_users(message)
        else:
            bot.send_message(message.chat.id, "❌ Опрос отменен", reply_markup=telebot.types.ReplyKeyboardRemove())
    except Exception as e:
        bot.reply_to(message, f"❌ Ошибка: {str(e)}")

def send_polls_to_users(message):
    global global_results
    global_results = defaultdict(int)

    with open("user_data.json", "r", encoding="utf-8") as file:
        data = json.load(file)
    with open("pokroviteli.json", "r", encoding="utf-8") as file1:
        data1 = json.load(file1)

    k = list(data.keys())
    if str(message.chat.id) in data.keys():
        k.remove(str(message.chat.id))

    v = list(data1.values())
    if message.chat.id in data1.values():
        v.remove(message.chat.id)

    for i in v:
        k.append(i)

    success_count = 0
    for user_id in k:
        try:
            sent_poll = bot.send_poll(
                chat_id=user_id,
                question=poll_data['question'],
                options=poll_data['options'],
                is_anonymous=False,
                allows_multiple_answers=False,
                type="regular"
            )
            active_polls[user_id] = sent_poll.message_id
            success_count += 1
            print(f"📤 Опрос отправлен пользователю {user_id} (ID сообщения: {sent_poll.message_id})")
        except Exception as e:
            print(f"❌ Ошибка отправки пользователю {user_id}: {str(e)}")

    Thread(target=stop_and_delete_polls, args=(poll_data['duration_seconds'],)).start()

    end_time = time.strftime("%H:%M:%S", time.localtime(time.time() + poll_data['duration_seconds']))
    bot.reply_to(
        message,
        f"📩 Опрос отправлен {success_count} пользователям.\n"
        f"⏳ Автоматическое закрытие в {end_time}\n"
        f"⏱ Длительность: {poll_data['duration_minutes']} минут"
    )

def stop_and_delete_polls(duration_seconds):
    print(f"⏳ Таймер запущен на {duration_seconds} секунд ({duration_seconds/60:.1f} минут)")
    time.sleep(duration_seconds)

    for chat_id, message_id in active_polls.copy().items():
        try:
            print(f"🛑 Останавливаю опрос в чате {chat_id} (ID сообщения: {message_id})")
            stopped_poll = bot.stop_poll(chat_id, message_id)

            print("📊 Данные опроса:", stopped_poll)
            for option in stopped_poll.options:
                global_results[option.text] += option.voter_count
                print(f"🔢 Собраны голоса: {option.text} - {option.voter_count}")

            bot.delete_message(chat_id, message_id)
            print(f"🗑 Опрос удален в чате {chat_id}")
        except Exception as e:
            print(f"❌ Критическая ошибка в чате {chat_id}: {str(e)}")

    send_summary_to_admin()
    active_polls.clear()

def send_summary_to_admin():
    if not global_results:
        bot.send_message(ADMIN_ID, "❌ Нет данных для отчета")
        return

    total_votes = sum(global_results.values())
    report = [
        "📊 ИТОГИ ОПРОСА",
        f"⏱ Длительность: {poll_data['duration_minutes']} минут",
        f"📝 Вопрос: {poll_data['question']}",
        f"👥 Участников: {len(active_polls)}",
        f"✅ Всего голосов: {total_votes}",
        "",
        "📋 РЕЗУЛЬТАТЫ:"
    ]

    for option in poll_data['options']:
        votes = global_results.get(option, 0)
        percentage = (votes / total_votes * 100) if total_votes else 0
        report.append(f"{option}: {votes} гол. ({percentage:.1f}%)")

    report.append("")
    report.append(f"🕒 Опрос завершен в {time.strftime('%H:%M:%S')}")

    bot.send_message(ADMIN_ID, "\n".join(report))
    print("📤 Отчет отправлен администратору")

#ОТПРАВЛЕНИЕ ВЕСТИ
@bot.message_handler(commands=['vestochka'])
def provpan(message):
    msg = bot.send_message(message.chat.id, "Скажите пароль")
    bot.register_next_step_handler(msg, formsg)

def formsg(message):
    if message.text == "Ратай":
        msg = bot.send_message(message.chat.id, "Теперь напишите то что хотите разослать всем!")
        bot.register_next_step_handler(msg, vestochka)

def vestochka(message):
    with open("user_data.json", "r", encoding="utf-8") as file:
            data = json.load(file)
    with open("pokroviteli.json", "r", encoding="utf-8") as file1:
        data1 = json.load(file1)

    try:
        # Формируем базовый текст с информацией об отправителе
        caption = message.caption if message.caption else None

        k = list(data.keys())
        if str(message.chat.id) in data.keys():
            k.remove(str(message.chat.id))

        v = list(data1.values())
        if message.chat.id in data1.values():
            v.remove(message.chat.id)



        # Обработка разных типов медиа
        if message.content_type == 'photo':
            file_id = message.photo[-1].file_id
            for i in k:
                bot.send_photo(i, file_id, caption=caption)

            for i in v:
                bot.send_photo(i, file_id, caption=caption)


        elif message.content_type == 'video':
            file_id = message.video.file_id
            for i in k:
                bot.send_video(i, file_id, caption=caption)

            for i in v:
                bot.send_video(i, file_id, caption=caption)


        elif message.content_type == 'animation':  # GIF
            file_id = message.animation.file_id
            for i in k:
                bot.send_animation(i, file_id, caption=caption)

            for i in v:
                bot.send_animation(i, file_id, caption=caption)


        elif message.content_type == 'document':
            file_id = message.document.file_id
            for i in k:
                bot.send_document(i, file_id, caption=caption)

            for i in v:
                bot.send_document(i, file_id, caption=caption)

        bot.reply_to(message, "✅ Медиафайл с описанием успешно переслан!")

    except Exception as e:
        error_msg = f"❌ Ошибка: {str(e)} Обратитесь к @artbl12"
        bot.reply_to(message, error_msg)
        print(error_msg)

    bot.send_message(message.chat.id, "Весть доставлена!")

    with open("user_data.json", "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)
    with open("pokroviteli.json", "w", encoding="utf-8") as file1:
        json.dump(data1, file1, indent=4, ensure_ascii=False)

#ОТПРАВЛЕНИЕ ВЕСТИ ПО ПОДДАННСТВУ
@bot.message_handler(commands=['vestochka'])
def lprovpan(message):
    msg = bot.send_message(message.chat.id, "Скажите пароль")
    bot.register_next_step_handler(msg, formsg)

def lformsg(message):
    if message.text == "Ратай":
        msg = bot.send_message(message.chat.id, "Теперь напишите то что хотите разослать всем!")
        bot.register_next_step_handler(msg, lvestochka)

def lvestochka(message):
    with open("user_data.json", "r", encoding="utf-8") as file:
            data = json.load(file)
    with open("pokroviteli.json", "r", encoding="utf-8") as file1:
        data1 = json.load(file1)

    try:
        # Формируем базовый текст с информацией об отправителе
        caption = message.caption if message.caption else None

        k = list(data.keys())
        if str(message.chat.id) in data.keys():
            k.remove(str(message.chat.id))

        v = list(data1.values())
        if message.chat.id in data1.values():
            v.remove(message.chat.id)



        # Обработка разных типов медиа
        if message.content_type == 'photo':
            file_id = message.photo[-1].file_id
            for i in k:
                bot.send_photo(i, file_id, caption=caption)

            for i in v:
                bot.send_photo(i, file_id, caption=caption)


        elif message.content_type == 'video':
            file_id = message.video.file_id
            for i in k:
                bot.send_video(i, file_id, caption=caption)

            for i in v:
                bot.send_video(i, file_id, caption=caption)


        elif message.content_type == 'animation':  # GIF
            file_id = message.animation.file_id
            for i in k:
                bot.send_animation(i, file_id, caption=caption)

            for i in v:
                bot.send_animation(i, file_id, caption=caption)


        elif message.content_type == 'document':
            file_id = message.document.file_id
            for i in k:
                bot.send_document(i, file_id, caption=caption)

            for i in v:
                bot.send_document(i, file_id, caption=caption)

        bot.reply_to(message, "✅ Медиафайл с описанием успешно переслан!")

    except Exception as e:
        error_msg = f"❌ Ошибка: {str(e)} Обратитесь к @artbl12"
        bot.reply_to(message, error_msg)
        print(error_msg)

    bot.send_message(message.chat.id, "Весть доставлена!")

    with open("user_data.json", "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)
    with open("pokroviteli.json", "w", encoding="utf-8") as file1:
        json.dump(data1, file1, indent=4, ensure_ascii=False)



#УВОЛЬНЕНИЕ С УКАЗАНИЕМ ДАТЫ И ОТПРАВЛЕНИЕМ ПОКРОВИТЕЛЮ
@bot.message_handler(commands=['uvolitsa'])
def start_uvolitsa(message):
    with open("user_data.json", "r", encoding="utf-8") as file:
        data = json.load(file)

    if str(message.chat.id) not in data.keys():
        bot.send_message(message.chat.id, "Вы не зарегистрированы как простолюдин!")
        return

    msg = bot.send_message(message.chat.id, "Введите дату начала отсутствия (в формате ДД.ММ):")
    bot.register_next_step_handler(msg, process_start_date)

def process_start_date(message):
    try:
        # Проверяем корректность введенной даты (день.месяц)
        day, month = map(int, message.text.split('.'))
        if month < 1 or month > 12 or day < 1 or day > 31:
            raise ValueError

        start_date_str = f"{day:02d}.{month:02d}"
        msg = bot.send_message(message.chat.id, "Введите дату окончания отсутствия (в формате ДД.ММ):")
        bot.register_next_step_handler(msg, process_end_date, start_date_str)
    except (ValueError, IndexError):
        msg = bot.send_message(message.chat.id, "Некорректный формат даты. Пожалуйста, введите дату начала отсутствия в формате ДД.ММ:")
        bot.register_next_step_handler(msg, process_start_date)

def process_end_date(message, start_date_str):
    try:
        # Проверяем корректность введенной даты (день.месяц)
        day, month = map(int, message.text.split('.'))
        if month < 1 or month > 12 or day < 1 or day > 31:
            raise ValueError

        end_date_str = f"{day:02d}.{month:02d}"

        # Формируем строку с периодом отсутствия
        period = f"с {start_date_str} по {end_date_str}"

        # Отправляем покровителю
        send_to_pokrovitel(message.chat.id, period)

    except (ValueError, IndexError):
        msg = bot.send_message(message.chat.id, "Некорректный формат даты. Пожалуйста, введите дату окончания отсутствия в формате ДД.ММ:")
        bot.register_next_step_handler(msg, process_end_date, start_date_str)

def send_to_pokrovitel(user_id, period):
    with open("user_data.json", "r", encoding="utf-8") as file:
        data = json.load(file)
    with open("pokroviteli.json", "r", encoding="utf-8") as file1:
        data1 = json.load(file1)

    user_info = data[str(user_id)]
    pokrovitel_id = data1[user_info[1]]

    bot.send_message(pokrovitel_id, f"Ваш подчиненный {user_info[0]} будет отсутствовать {period}")

    with open("user_data.json", "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)
    with open("pokroviteli.json", "w", encoding="utf-8") as file1:
        json.dump(data1, file1, indent=4, ensure_ascii=False)





#ДОБАВЛЕНИЕ ИМЯ ПОДЧИНЕННОГО И ЕГО CHAT ID
@bot.message_handler(commands=['YaNePan'])
def chat_Id_nePana(message):
    msg = bot.send_message(message.chat.id, "Как твое имя?")
    bot.register_next_step_handler(msg, handle_message)

def handle_message(message):
    # Читаем данные пользователя
    try:
        with open("user_data.json", "r", encoding="utf-8") as file:
            data = json.load(file)
    except FileNotFoundError:
        data = {}

    # Сохраняем имя пользователя
    data[str(message.chat.id)] = [message.text]

    # Записываем данные пользователя
    with open("user_data.json", "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)

    # Читаем список покровителей
    with open("pokroviteli.json", "r", encoding="utf-8") as file:
        data1 = json.load(file)

    # Создаем клавиатуру с кнопками
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    buttons = [types.KeyboardButton(key) for key in data1.keys()]
    markup.add(*buttons)

    msg = bot.send_message(message.chat.id, "К кому принадлежишь?", reply_markup=markup)
    bot.register_next_step_handler(msg, primknut)

def primknut(message):
    # Убираем клавиатуру после выбора
    remove_markup = types.ReplyKeyboardRemove()

    # Читаем данные пользователя
    with open("user_data.json", "r", encoding="utf-8") as file:
        data = json.load(file)

    # Читаем список покровителей (но не изменяем его)
    with open("pokroviteli.json", "r", encoding="utf-8") as file:
        data1 = json.load(file)

    if message.text in data1.keys():
        # Обновляем данные пользователя
        user_data = data.get(str(message.chat.id), [])
        user_data.append(message.text)
        data[str(message.chat.id)] = user_data

        # Сохраняем обновленные данные пользователя
        with open("user_data.json", "w", encoding="utf-8") as file:
            json.dump(data, file, indent=4, ensure_ascii=False)

        bot.send_message(
            message.chat.id,
            f"Вы зарегистрированы как {data[str(message.chat.id)][0]} под покровительством {data[str(message.chat.id)][1]}",
            reply_markup=remove_markup
        )
    else:
        bot.send_message(
            message.chat.id,
            "Ошибка. Начни регистрацию сначала (/YaNePan) и используй только кнопки!",
            reply_markup=remove_markup
        )




#ДОБАВЛЕНИЕ ИМЯ ДВОРЯНИНА И ЕГО CHAT ID

def load_data():
    try:
        with open("pokroviteli.json", "r", encoding="utf-8") as file:
            return json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

# Функция для сохранения данных в JSON
def save_data(data):
    with open("pokroviteli.json", "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)



@bot.message_handler(commands=['YaPan'])
def chat_Id_pana(message):
    msg = bot.send_message(message.chat.id, "Скажите секретное слово")
    # Регистрируем следующий шаг -- проверку пароля
    bot.register_next_step_handler(msg, check_secret_word)

def check_secret_word(message):
    if message.text == "Ратай":
        # Если пароль верный, запрашиваем имя
        msg = bot.send_message(message.chat.id, "Как ваше имя?")
        # Регистрируем следующий шаг - сохранение имени
        bot.register_next_step_handler(msg, save_name)
    else:
        bot.send_message(message.chat.id, "Неверное секретное слово!")

def save_name(message):
    # Загружаем текущие данные
    data = load_data()
    # Добавляем новую запись
    data[message.text] = message.chat.id
    # Сохраняем обновленные данные
    save_data(data)

    # Отправляем подтверждение
    bot.send_message(message.chat.id, f"Ваше имя '{message.text}' сохранено!")
    print(f"Данные обновлены: {data}")

if __name__ == "__main__":
    bot.polling(none_stop=True)
