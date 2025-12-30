import asyncio
import logging
import os
import time


from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart
from database import get_total_users, get_passed_users
from aiogram.types import (
    Message,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    CallbackQuery,
    ReplyKeyboardMarkup,
    KeyboardButton,
    FSInputFile,
)
from dotenv import load_dotenv

from database import (
    get_user,
    add_user,
    set_pending_referrer,
    finalize_referral,
    get_referrals_count,
    get_stars,
    add_stars,
    remove_stars,
    get_last_click_ts,
    update_last_click_ts,
    mark_passed_check,     # ← ВАЖНО
    get_total_users,       # ← ВАЖНО
    get_passed_users,      # ← ВАЖНО
    get_all_user_ids
)

# ================== CONFIG ==================

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
BOT_USERNAME = os.getenv("BOT_USERNAME")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SPONSOR_PHOTO_PATH = os.path.join(BASE_DIR, "sponsors.jpg")
STARSHUB_PHOTO_PATH = os.path.join(BASE_DIR, "starshub.jpg")
PROFILE_PHOTO_PATH = os.path.join(BASE_DIR, "profil.jpg")

ADMIN_IDS = [
    7518767005,
    750849032,
]

CLICK_COOLDOWN = 5 * 60
CLICK_REWARD = 0.1

# ===== КАНАЛЫ =====

# НУЖНА ПРОВЕРКА
SPONSOR_CHANNELS = [
    ("Спонсор 1", "https://t.me/+ulFUL_9h62FiMmIx"),
    ("Спонсор 2", "https://t.me/+YQsi6xCjJa5mMmIy"),
    ("Спонсор 3", "https://t.me/starsfreehub"),
]

# @username ТОЛЬКО ДЛЯ ПРОВЕРЯЕМЫХ
CHECKABLE_CHANNELS = [
    "@starsfreehub",
    "@wan_1win_wik",
    "@minecraft_skachat_chity",
]

# БЕЗ ПРОВЕРКИ
INVITE_CHANNELS = [
    ("Спонсор 4", "https://t.me/+iT016U5AwVU4NjYy"),
    ("Спонсор 5", "https://t.me/+9TcTeCgtdaY1MTIy"),
]

logging.basicConfig(level=logging.INFO)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# ================== KEYBOARDS ==================

def sponsor_keyboard():
    kb = []

    for title, link in SPONSOR_CHANNELS:
        kb.append([InlineKeyboardButton(text=f"Подписаться • {title}", url=link)])

    for title, link in INVITE_CHANNELS:
        kb.append([InlineKeyboardButton(text=f"Подписаться • {title}", url=link)])

    kb.append([InlineKeyboardButton(text="✅ Продолжить", callback_data="continue")])
    return InlineKeyboardMarkup(inline_keyboard=kb)


def main_menu_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="💰 Заработать")],
            [KeyboardButton(text="🖱 Кликер")],
            [KeyboardButton(text="👤 Профиль")],
            [KeyboardButton(text="⭐️ Вывести звезды")],
        ],
        resize_keyboard=True,
    )


def withdraw_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="15 ⭐(🧸)", callback_data="withdraw_15")],
            [InlineKeyboardButton(text="25 ⭐(🌹)", callback_data="withdraw_25")],
            [InlineKeyboardButton(text="50 ⭐(🎄)", callback_data="withdraw_50")],
            [InlineKeyboardButton(text="100 ⭐(🏆)", callback_data="withdraw_100")],
        ]
    )


def admin_paid_keyboard(user_id: int, amount: int):
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✅ Выплачено", callback_data=f"paid:{user_id}:{amount}")]
        ]
    )

# ================== CHECK ==================

async def check_sponsor_subscriptions(user_id: int) -> bool:
    for channel in CHECKABLE_CHANNELS:
        try:
            member = await bot.get_chat_member(channel, user_id)
            if member.status not in ("member", "administrator", "creator"):
                return False
        except:
            return False
    return True


async def ensure_subscribed_or_redirect(user_id: int) -> bool:
    if not await check_sponsor_subscriptions(user_id):
        await send_sponsor_screen(user_id)
        return False
    return True

# ================== SCREENS ==================

async def send_sponsor_screen(user_id: int):
    await bot.send_photo(
        chat_id=user_id,
        photo=FSInputFile(SPONSOR_PHOTO_PATH),
        caption="Подпишитесь на каналы 👇\nПосле этого нажмите «Продолжить»",
        reply_markup=sponsor_keyboard(),
    )


async def send_success_screen(user_id: int):
    await bot.send_photo(
        chat_id=user_id,
        photo=FSInputFile(STARSHUB_PHOTO_PATH),
        caption=(
            "🎉 Добро пожаловать!\n\n"
            "💰 +2 ⭐ за каждого друга\n"
            "🖱 Кликер — +0.1 ⭐ каждые 5 минут"
        ),
        reply_markup=main_menu_keyboard(),
    )

# ================== START ==================

@dp.message(CommandStart())
@dp.message(CommandStart())
async def start_handler(message: Message):
    args = message.text.split()
    ref_id = int(args[1]) if len(args) > 1 and args[1].isdigit() else None

    user_id = message.from_user.id
    username = message.from_user.username

    if not get_user(user_id):
        add_user(user_id, username)
        if ref_id and ref_id != user_id:
            set_pending_referrer(user_id, ref_id)

    # 👇 ПРИВЕТСТВИЕ С ФОТО
    await bot.send_photo(
        chat_id=user_id,
        photo=FSInputFile(SPONSOR_PHOTO_PATH),
        caption=(
            "👋 Привет!\n\n"
            "Ты в боте, где можно бесплатно зарабатывать ⭐ звёзды и подарки 🎁\n\n"
            "Выполняй простые действия, приглашай друзей\n"
            "и обменивай звёзды на реальные призы.\n\n"
            "👇 Начнём — подпишись на каналы ниже"
        ),
        reply_markup=sponsor_keyboard(),
    )



@dp.callback_query(lambda c: c.data == "continue")
async def continue_callback(callback: CallbackQuery):
    user_id = callback.from_user.id

    if not await check_sponsor_subscriptions(user_id):
        await callback.answer("❗️ Подпишитесь на все каналы", show_alert=True)
        return

    finalize_referral(user_id)
    mark_passed_check(user_id)
    await send_success_screen(user_id)
    await callback.answer()

# ================== MENU ==================

@dp.message(lambda m: m.text == "💰 Заработать")
async def earn_handler(message: Message):
    user_id = message.from_user.id
    if not await ensure_subscribed_or_redirect(user_id):
        return

    ref_link = f"https://t.me/{BOT_USERNAME}?start={user_id}"
    await message.answer(f"🔗 Твоя ссылка:\n{ref_link}\n\nПриглашайте друзей по этой ссылке  и зарабатывайте 2 ⭐️ за каждогоча")


@dp.message(lambda m: m.text == "🖱 Кликер")
async def clicker_handler(message: Message):
    user_id = message.from_user.id
    if not await ensure_subscribed_or_redirect(user_id):
        return

    now = int(time.time())
    last = get_last_click_ts(user_id)

    if now - last < CLICK_COOLDOWN:
        remain = CLICK_COOLDOWN - (now - last)
        await message.answer(f"⏳ Осталось {remain//60}м {remain%60}с")
        return

    add_stars(user_id, CLICK_REWARD)
    update_last_click_ts(user_id)
    await message.answer("⭐ +0.1 начислено!")


@dp.message(lambda m: m.text == "👤 Профиль")
async def profile_handler(message: Message):
    user_id = message.from_user.id
    if not await ensure_subscribed_or_redirect(user_id):
        return

    user = message.from_user
    await bot.send_photo(
        chat_id=user_id,
        photo=FSInputFile(PROFILE_PHOTO_PATH),
        caption=(
            f"👤 Профиль\n\n"
            f"🧑 {user.full_name}\n"
            f"🆔 {user_id}\n"
            f"🔗 @{user.username if user.username else '—'}\n\n"
            f"👥 Приглашено: {get_referrals_count(user_id)}\n"
            f"⭐ Баланс: {get_stars(user_id)}"
        ),
        reply_markup=main_menu_keyboard(),
    )


@dp.message(lambda m: m.text == "⭐️ Вывести звезды")
async def withdraw_handler(message: Message):
    user_id = message.from_user.id
    if not await ensure_subscribed_or_redirect(user_id):
        return

    await message.answer("Выберите сумму 👇", reply_markup=withdraw_keyboard())

# ================== WITHDRAW ==================

@dp.callback_query(lambda c: c.data.startswith("withdraw_"))
async def withdraw_callback(callback: CallbackQuery):
    user_id = callback.from_user.id
    amount = int(callback.data.split("_")[1])

    if get_stars(user_id) < amount:
        await callback.message.answer("❌ Недостаточно ⭐")
        return

    user = callback.from_user
    username = f"@{user.username}" if user.username else "—"

    for admin in ADMIN_IDS:
        await bot.send_message(
            admin,
            (
                "⭐ ЗАЯВКА НА ВЫВОД\n\n"
                f"👤 Пользователь: {username}\n"
                f"🆔 ID: {user_id}\n"
                f"💫 Сумма: {amount} ⭐"
            ),
            reply_markup=admin_paid_keyboard(user_id, amount),
        )

    await callback.message.answer("✅ Заявка отправлена")
    await callback.answer()

# ================== ADMIN ==================
@dp.message(lambda m: m.text and m.text.startswith("/broadcast") and m.from_user.id in ADMIN_IDS)
async def broadcast_handler(message: Message):
    if not message.reply_to_message:
        await message.answer(
            "❗ Использование:\n"
            "Ответь командой /broadcast на сообщение или фото"
        )
        return

    users = get_all_user_ids()
    sent = 0
    failed = 0

    await message.answer(f"📣 Начинаю рассылку ({len(users)} пользователей)...")

    for user_id in users:
        try:
            await message.reply_to_message.copy_to(user_id)
            sent += 1
            await asyncio.sleep(0.05)
        except Exception as e:
            failed += 1

    await message.answer(
        f"✅ Рассылка завершена\n\n"
        f"📤 Отправлено: {sent}\n"
        f"❌ Ошибок: {failed}"
    )


@dp.callback_query(lambda c: c.data.startswith("paid:"))
async def admin_paid(callback: CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("Нет доступа", show_alert=True)
        return

    _, user_id, amount = callback.data.split(":")
    user_id, amount = int(user_id), int(amount)

    if not remove_stars(user_id, amount):
        await callback.answer("Ошибка баланса", show_alert=True)
        return

    await callback.message.edit_text(callback.message.text + "\n\n✅ Выплачено")
    await bot.send_message(user_id, f"🎉 Выплата {amount} ⭐ подтверждена!")
    (await callback.answer("Готово"))


# ================== RUN ==================

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())


