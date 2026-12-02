import asyncio
import csv
import io
import logging
import os
import re
import secrets
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import aiosqlite
from aiogram import Bot, Dispatcher, types
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiogram.dispatcher import FSMContext
from aiogram.dispatcher.filters.state import State, StatesGroup
from aiogram.types import ContentType
from aiogram.utils import executor
from aiogram.utils.exceptions import (
    BotBlocked,
    ChatNotFound,
    RetryAfter,
    TelegramAPIError,
    UserDeactivated,
)
from apscheduler.schedulers.asyncio import AsyncIOScheduler

# Serverda BOT_TOKEN muhit o'zgaruvchisidan oladi, bo'lmasa zaxira qiymatdan foydalanadi
TOKEN = (os.getenv("BOT_TOKEN") or "Kamronbek").strip()

DB_PATH = os.getenv("DB_PATH", "bot.db")
TZ = ZoneInfo("Asia/Tashkent")
ADMIN_KEYS = {"asilbek"}
ADMIN_TG_IDS = {
    int(x) for x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",") if x.isdigit()
}

POSITIONS = {
    "tutor": "Tyutor / Yetakchi",
    "curator": "Kurator / Registrator",
    "dean": "Dekan",
    "vice_dean": "Prorektor / Zam dekan",
}

logging.basicConfig(level=logging.INFO)
bot = Bot(TOKEN)
storage = MemoryStorage()
dp = Dispatcher(bot, storage=storage)

# ---------------------------------------------------------
# KOORDINATORLAR BAZASI
# ---------------------------------------------------------
COORDINATORS_DB = {
    "zaxro": {"name": "Zaxro", "role": "Ijodkor yoshlar koordinatori"},
    "shaxina": {"name": "Shaxina", "role": "Besh tashabbus koordinatori"},
    "sevinch_qizlar": {"name": "Sevinch", "role": "Talaba qizlar koordinatori"},
    "intizor": {"name": "Intizor", "role": "Iqtidorli talabalar (Yerqo‘rg‘on) koordinatori"},
    "afsona": {"name": "Afsona", "role": "Talaba qizlar koordinatori"},
    "farangiz": {"name": "Farangiz", "role": "Ta'lim va ilm-fan koordinatori"},
    "olimjon": {"name": "Olimjon", "role": "Mehnat jamoasi koordinatori"},
    "alijon": {"name": "Alijon", "role": "Ma'naviy va ma'rifiy ishlar (intellektual loyihalar) koordinatori"},
    "dilnura": {"name": "Dilnura", "role": "Tashkiliy nazorat va talabalar bilan ishlash koordinatori"},
    "timur": {"name": "Timur", "role": "Kibersport koordinatori"},
    "mushtariy": {"name": "Mushtariy", "role": "Volontyorlik koordinatori"},
    "ro'zimurod": {"name": "Ro'zimurod", "role": "Besh tashabbus koordinatori"},
    "husniddin": {"name": "Hazratqulov Husniddin", "role": "Volontyorlik koordinatori"},
    "kamronbek": {"name": "Xudayqulov Kamronbek", "role": "Tadbirkorlik va innovatsion g'oyalar koordinatori"},
    "dilnura_iqtidorli": {"name": "Raxmatova Dilnura", "role": "Iqtidorli talabalar koordinatori"},
    "oqiljon": {"name": "Qurbonov Oqiljon", "role": "Intellektual loyihalar koordinatori"},
    "murodbek": {"name": "Murodbek", "role": "Mehnat jamoasi koordinatori"},
    "nurbek": {"name": "Nurbek", "role": "Mehnat jamoasi koordinatori"},
    "faxriddin": {"name": "Faxriddin", "role": "Matbuot kotibi"},
    "quvonch": {"name": "Quvonch", "role": "Matbuot kotibi"},
    "zarnigor": {"name": "Saydullayeva Zarnigor", "role": "Talaba qizlar koordinatori"},
    "aziza": {"name": "Aziza", "role": "Qizlar ovozi koordinatori"},
    "feruza": {"name": "Feruza", "role": "Vatanparvar koordinatori"},
    "rushana": {"name": "Bekmurodova Rushana", "role": "Vatanparvar koordinatori"},
    "barno": {"name": "Barno", "role": "Qizlar sardori"},
    "sumbila": {"name": "Sumbila", "role": "Qizlar ovozi koordinatori"},
    "mahliyo": {"name": "Xolmamatova Mahliyo", "role": "Vatanparvar koordinatori"},
    "sardor": {"name": "Sardor", "role": "Intellektual loyihalar koordinatori"},
    "asilbek": {"name": "Maxmudov Asilbek", "role": "Koordinatorlar sardori"},
    "fotima": {"name": "Fotima", "role": "Iqtidorli talabalar koordinatori"},
    "gulasal": {"name": "Xoliyorova Gulasal", "role": "Intellektual loyihalar koordinatori"},
    "sevinch": {"name": "Sevinch", "role": "Ijodkor yoshlar koordinatori"},
    "aziza_talaba": {"name": "Aziza", "role": "Talaba qizlar koordinatori"},
    "gulasal_iqtidorli": {"name": "Gulasal", "role": "Iqtidorli talabalar koordinatori"},
}

# ---------------------------------------------------------
# RAHBARIYAT VA FAKULTET RAXBARLARI BAZASI
# ---------------------------------------------------------
STAFF_INITIAL_DATA = [
    {"login": "shamiljon123", "name": "Rustamov Shamiljon Xasanovich", "position": "dean", "phone": "+998 91 962 01 01", "email": "shamiljon1988@gmail.com", "faculty": "it"},
    {"login": "muzaffar123", "name": "Ochilov Muzaffar Rayimberdiyevich", "position": "curator", "phone": "+998 90 607 80 50", "email": "", "faculty": "it"},
    {"login": "husan123", "name": "Naimov Husan Asqarovich", "position": "curator", "phone": "+998 98 888 89 92", "email": "", "faculty": "it"},
    {"login": "azamat123", "name": "Xayriddinov Azamat Botirovich", "position": "vice_dean", "phone": "+998-75-230-09-02", "email": "xayriddinov@atmu.uz", "faculty": "it"},
    {"login": "bekzod123", "name": "Axmedov Bekzod Abdirahmonovich", "position": "vice_dean", "phone": "+998-75-230-09-01", "email": "b.ahmedov@atmu.uz", "faculty": "it"},
    {"login": "abdimalik123", "name": "Berdiyev Abdimalik Hakimovich", "position": "vice_dean", "phone": "+998-99-204-05-75", "email": "a.berdiyev@atmu.uz", "faculty": "it"},
    {"login": "shaxrux123", "name": "Raxmanov Shaxrux Tojiddinovich", "position": "vice_dean", "phone": "+998-99-223-66-66", "email": "sh.raxmanov@atmu.uz", "faculty": "it"},
    {"login": "bobir123", "name": "Hamroyev Bobir Shoyimovich", "position": "vice_dean", "phone": "+998 55 404 55 55", "email": "hosilov@atmu.uz", "faculty": "it"},
    {"login": "gulom123", "name": "Karomov G‘ulom Xamitovich", "position": "dean", "phone": "+998 97 456 91 19", "email": "karomovgulom@gmail.com", "faculty": "social"},
    {"login": "shamsiddin123", "name": "Xasanov Shamsiddin Xafizovich", "position": "curator", "phone": "+998 77 237 14 06", "email": "", "faculty": "social"},
    {"login": "sherzod123", "name": "Normatov Sherzod Mirzayevich", "position": "curator", "phone": "+998 93 930 79 30", "email": "", "faculty": "social"},
    {"login": "tolqin123", "name": "Andoqulov To‘lqin Xolmirza o‘g‘li", "position": "curator", "phone": "+998 98 777 05 28", "email": "", "faculty": "social"},
    {"login": "erkinjon123", "name": "Islomov Erkinjon Odiljonovich", "position": "tutor", "phone": "+998 91 464 10 20", "email": "", "faculty": "it"},
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    telegram_id INTEGER PRIMARY KEY,
    full_name   TEXT,
    username    TEXT,
    role        TEXT NOT NULL DEFAULT 'student',
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS coordinators (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    login         TEXT NOT NULL UNIQUE,
    full_name     TEXT NOT NULL,
    direction     TEXT,
    coord_key     TEXT,
    is_admin      INTEGER NOT NULL DEFAULT 0,
    is_busy       INTEGER NOT NULL DEFAULT 0,
    telegram_id   INTEGER UNIQUE,
    last_login    TEXT
);
CREATE TABLE IF NOT EXISTS staff (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    position    TEXT NOT NULL,
    full_name   TEXT NOT NULL,
    login       TEXT UNIQUE,
    invite_code TEXT UNIQUE,
    phone       TEXT,
    email       TEXT,
    faculty     TEXT DEFAULT 'it',
    telegram_id INTEGER UNIQUE,
    is_active   INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS applications (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    app_code      TEXT,
    student_tg_id INTEGER NOT NULL,
    student_name  TEXT NOT NULL,
    phone         TEXT NOT NULL,
    direction     TEXT NOT NULL,
    coord_key     TEXT,
    message_text  TEXT,
    file_id       TEXT,
    file_type     TEXT,
    status        TEXT NOT NULL DEFAULT 'Kutilmoqda',
    reply_text    TEXT,
    created_at    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tickets (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    student_tg_id INTEGER NOT NULL,
    staff_id      INTEGER NOT NULL REFERENCES staff(id),
    status        TEXT NOT NULL DEFAULT 'open',
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ticket_messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id  INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
    sender     TEXT NOT NULL CHECK (sender IN ('student','staff')),
    text       TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS scheduled_messages (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    created_by    INTEGER NOT NULL,
    text          TEXT,
    photo_file_id TEXT,
    button_text   TEXT,
    button_url    TEXT,
    target        TEXT NOT NULL DEFAULT 'all',
    send_at       TEXT NOT NULL,
    repeat        TEXT NOT NULL DEFAULT 'once',
    status        TEXT NOT NULL DEFAULT 'pending',
    sent_count    INTEGER NOT NULL DEFAULT 0
);
"""
TARGET_ROLE = {"students": "student", "coordinators": "coordinator"}
TARGET_NAMES = {"all": "Hamma", "students": "Talabalar", "coordinators": "Koordinatorlar"}
REPEAT_NAMES = {"once": "bir marta", "daily": "har kuni", "weekly": "har hafta"}

QUICK_REPLIES = {
    "accepted": "✅ Qabul qilindi",
    "info": "ℹ️ Qo‘shimcha ma’lumot kerak",
    "deanery": "🏛 Dekanatga yo‘naltirildi",
    "solved": "✔️ Hal qilindi",
}


def now_str() -> str:
    return datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")


async def _connect():
    conn = await aiosqlite.connect(DB_PATH)
    conn.row_factory = aiosqlite.Row
    await conn.execute("PRAGMA foreign_keys = ON")
    return conn


async def fetch_one(query, params=()):
    conn = await _connect()
    try:
        async with conn.execute(query, params) as cur:
            return await cur.fetchone()
    finally:
        await conn.close()


async def fetch_all(query, params=()):
    conn = await _connect()
    try:
        async with conn.execute(query, params) as cur:
            return await cur.fetchall()
    finally:
        await conn.close()


async def execute(query, params=()) -> int:
    conn = await _connect()
    try:
        cur = await conn.execute(query, params)
        await conn.commit()
        return cur.lastrowid
    finally:
        await conn.close()


async def _ensure_column(conn, table: str, column: str, definition: str):
    async with conn.execute(f"PRAGMA table_info({table})") as cur:
        cols = [row["name"] for row in await cur.fetchall()]
    if column not in cols:
        await conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


async def init_db():
    conn = await _connect()
    try:
        await conn.executescript(SCHEMA)
        await _ensure_column(conn, "coordinators", "is_busy", "INTEGER NOT NULL DEFAULT 0")
        await _ensure_column(conn, "applications", "app_code", "TEXT")
        await _ensure_column(conn, "applications", "message_text", "TEXT")
        await _ensure_column(conn, "applications", "file_id", "TEXT")
        await _ensure_column(conn, "applications", "file_type", "TEXT")
        await _ensure_column(conn, "applications", "status", "TEXT NOT NULL DEFAULT 'Kutilmoqda'")
        await _ensure_column(conn, "applications", "reply_text", "TEXT")
        await conn.commit()
    finally:
        await conn.close()


async def seed_coordinators():
    for key, info in COORDINATORS_DB.items():
        login = f"{key}123".lower()
        if await fetch_one("SELECT 1 FROM coordinators WHERE login=?", (login,)):
            continue
        await execute(
            "INSERT INTO coordinators(login, full_name, direction, coord_key, is_admin) VALUES (?,?,?,?,?)",
            (login, info["name"], info["role"], key, int(key in ADMIN_KEYS)),
        )


async def seed_staff():
    for item in STAFF_INITIAL_DATA:
        if await fetch_one("SELECT 1 FROM staff WHERE login=?", (item["login"],)):
            continue
        code = secrets.token_hex(4).upper()
        faculty = item.get("faculty", "it")
        await execute(
            "INSERT INTO staff(position, full_name, login, invite_code, phone, email, faculty) VALUES (?,?,?,?,?,?,?)",
            (item["position"], item["name"], item["login"], code, item["phone"], item["email"], faculty),
        )


async def upsert_user(u: types.User):
    await execute(
        """INSERT INTO users(telegram_id, full_name, username, created_at) VALUES (?,?,?,?)
           ON CONFLICT(telegram_id) DO UPDATE SET full_name=excluded.full_name, username=excluded.username""",
        (u.id, u.full_name, u.username, now_str()),
    )


async def set_role(tg_id, role):
    await execute("UPDATE users SET role=? WHERE telegram_id=?", (role, tg_id))


async def audience(target):
    if target == "all":
        rows = await fetch_all("SELECT telegram_id FROM users")
    else:
        rows = await fetch_all("SELECT telegram_id FROM users WHERE role=?", (TARGET_ROLE[target],))
    return [r["telegram_id"] for r in rows]


async def get_coordinator_by_tg(tg_id):
    row = await fetch_one("SELECT * FROM coordinators WHERE telegram_id=?", (tg_id,))
    if row is None and tg_id in ADMIN_TG_IDS:
        return {
            "id": 0,
            "full_name": "Administrator",
            "direction": "Admin",
            "coord_key": None,
            "is_admin": 1,
            "is_busy": 0,
            "telegram_id": tg_id,
        }
    return row


async def applications_for(coord):
    if coord["is_admin"] or not coord["coord_key"]:
        return await fetch_all("SELECT * FROM applications ORDER BY id DESC")
    return await fetch_all("SELECT * FROM applications WHERE coord_key=? ORDER BY id DESC", (coord["coord_key"],))


async def get_staff_by_tg(tg_id):
    return await fetch_one("SELECT * FROM staff WHERE telegram_id=? AND is_active=1", (tg_id,))


async def get_ticket(ticket_id):
    return await fetch_one(
        """SELECT t.*, s.telegram_id AS staff_tg_id, s.full_name AS staff_name, s.position
           FROM tickets t JOIN staff s ON s.id=t.staff_id WHERE t.id=?""",
        (ticket_id,),
    )


async def add_ticket_message(ticket_id, sender, text):
    ts = now_str()
    await execute(
        "INSERT INTO ticket_messages(ticket_id, sender, text, created_at) VALUES (?,?,?,?)",
        (ticket_id, sender, text, ts),
    )
    await execute("UPDATE tickets SET updated_at=? WHERE id=?", (ts, ticket_id))


async def set_ticket_status(ticket_id, status):
    await execute("UPDATE tickets SET status=?, updated_at=? WHERE id=?", (status, now_str(), ticket_id))


async def is_coordinator(uid) -> bool:
    return bool(await get_coordinator_by_tg(uid))


class StudentRegistration(StatesGroup):
    waiting_for_name = State()
    waiting_for_phone = State()
    waiting_for_attachment = State()


class CoordinatorLogin(StatesGroup):
    waiting_for_login = State()
    waiting_for_telegram_id = State()


class StaffLogin(StatesGroup):
    waiting_for_login = State()
    waiting_for_telegram_id = State()


class BroadcastState(StatesGroup):
    waiting_for_content = State()
    waiting_for_button = State()
    waiting_for_target = State()
    waiting_for_when = State()
    waiting_for_datetime = State()
    waiting_for_repeat = State()
    waiting_for_confirm = State()


class TicketState(StatesGroup):
    waiting_for_text = State()


class StudentReply(StatesGroup):
    waiting_for_text = State()


class StaffReply(StatesGroup):
    waiting_for_text = State()


BTN_STUDENT = "🎓 Talaba sifatida kirish"
BTN_MY_APPS = "📄 Mening arizalarim"
BTN_COORDINATOR = "👔 Koordinator sifatida kirish"
BTN_CONTACT_STAFF = "💬 Xodimlar bilan muloqot"
BTN_STAFF_PANEL = "🧑‍🏫 Xodim sifatida kirish"
BTN_FAC_IT = "💻 Raqamli texnologiyalar fakulteti"
BTN_FAC_SOCIAL = "📚 Ijtimoiy fanlar fakulteti"
BTN_APPLICATIONS = "📋 Kelgan Arizalar Ro'yxati"
BTN_BROADCAST = "📢 Talabalarga E'lon / Tadbir Yuborish"
BTN_SCHEDULED = "🗓 Rejalashtirilgan xabarlar"
BTN_STATS = "📊 Statistika"
BTN_BUSY_TOGGLE = "🎓 Darsdaman rejimi"
BTN_EXPORT_CSV = "📥 CSV yuklab olish"
BTN_LOGOUT = "🚪 Chiqish (Logout)"
BTN_BACK = "⬅️ Bosh Menyuga Qaytish"
BTN_CANCEL = "❌ Bekor qilish"
BTN_SKIP_FILE = "⏭ Faylsiz yuborish"
BTN_OPEN_TICKETS = "🎫 Ochiq murojaatlar"


def main_menu(is_staff=False):
    k = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=1)
    k.add(types.KeyboardButton(BTN_FAC_IT), types.KeyboardButton(BTN_FAC_SOCIAL))
    k.add(types.KeyboardButton(BTN_STUDENT), types.KeyboardButton(BTN_MY_APPS))
    k.add(types.KeyboardButton(BTN_COORDINATOR), types.KeyboardButton(BTN_STAFF_PANEL))
    return k


def cancel_kb():
    return types.ReplyKeyboardMarkup(resize_keyboard=True).add(types.KeyboardButton(BTN_CANCEL))


def attachment_kb():
    return types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=1).add(
        types.KeyboardButton(BTN_SKIP_FILE),
        types.KeyboardButton(BTN_CANCEL),
    )


def coordinator_menu():
    k = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    k.add(
        types.KeyboardButton(BTN_APPLICATIONS),
        types.KeyboardButton(BTN_BROADCAST),
        types.KeyboardButton(BTN_SCHEDULED),
        types.KeyboardButton(BTN_STATS),
        types.KeyboardButton(BTN_BUSY_TOGGLE),
        types.KeyboardButton(BTN_EXPORT_CSV),
        types.KeyboardButton(BTN_LOGOUT),
        types.KeyboardButton(BTN_BACK),
    )
    return k


def staff_menu():
    k = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=1)
    k.add(types.KeyboardButton(BTN_OPEN_TICKETS), types.KeyboardButton(BTN_LOGOUT), types.KeyboardButton(BTN_BACK))
    return k


def inline(rows, width=1):
    k = types.InlineKeyboardMarkup(row_width=width)
    k.add(*(types.InlineKeyboardButton(t, callback_data=d) for t, d in rows))
    return k


def quick_reply_kb(app_code: str) -> types.InlineKeyboardMarkup:
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        types.InlineKeyboardButton(QUICK_REPLIES["accepted"], callback_data=f"qrep:{app_code}:accepted"),
        types.InlineKeyboardButton(QUICK_REPLIES["info"], callback_data=f"qrep:{app_code}:info"),
        types.InlineKeyboardButton(QUICK_REPLIES["deanery"], callback_data=f"qrep:{app_code}:deanery"),
        types.InlineKeyboardButton(QUICK_REPLIES["solved"], callback_data=f"qrep:{app_code}:solved"),
    )
    return kb


def staff_ticket_kb(tid):
    return inline([("↩️ Javob berish", f"ans_{tid}"), ("✅ Yopish", f"cls_{tid}")], 2)


async def send_content(chat_id, text, photo, btn_text=None, btn_url=None):
    markup = None
    if btn_text and btn_url:
        markup = types.InlineKeyboardMarkup().add(types.InlineKeyboardButton(btn_text, url=btn_url))
    if photo:
        await bot.send_photo(chat_id, photo, caption=text or None, reply_markup=markup)
    else:
        await bot.send_message(chat_id, text, reply_markup=markup)


async def broadcast(text, photo, btn_text, btn_url, target):
    ok = fail = 0
    for uid in await audience(target):
        for _ in range(2):
            try:
                await send_content(uid, text, photo, btn_text, btn_url)
                ok += 1
                break
            except RetryAfter as e:
                await asyncio.sleep(e.timeout)
            except (BotBlocked, UserDeactivated, ChatNotFound):
                fail += 1
                break
            except TelegramAPIError:
                fail += 1
                break
        await asyncio.sleep(0.05)
    return ok, fail


FMT = "%Y-%m-%d %H:%M:%S"
STEP = {"daily": timedelta(days=1), "weekly": timedelta(weeks=1)}
scheduler = AsyncIOScheduler(timezone=TZ)


async def process_due():
    for m in await fetch_all(
        "SELECT * FROM scheduled_messages WHERE status='pending' AND send_at<=? ORDER BY send_at",
        (now_str(),),
    ):
        if m["repeat"] in STEP:
            nxt, now = datetime.strptime(m["send_at"], FMT), datetime.now(TZ).replace(tzinfo=None)
            while nxt <= now:
                nxt += STEP[m["repeat"]]
            await execute("UPDATE scheduled_messages SET send_at=? WHERE id=?", (nxt.strftime(FMT), m["id"]))
        else:
            await execute("UPDATE scheduled_messages SET status='done' WHERE id=?", (m["id"],))
        ok, _ = await broadcast(m["text"], m["photo_file_id"], m["button_text"], m["button_url"], m["target"])
        await execute("UPDATE scheduled_messages SET sent_count=sent_count+? WHERE id=?", (ok, m["id"]))


@dp.message_handler(commands=["start"], state="*")
async def send_welcome(message: types.Message, state: FSMContext):
    await state.finish()
    await upsert_user(message.from_user)
    uid = message.from_user.id

    coord = await get_coordinator_by_tg(uid)
    if coord:
        return await message.answer(
            f"Xush kelibsiz, {coord['full_name']}! Siz allaqachon ro'yxatdan o'tgansiz.",
            reply_markup=coordinator_menu(),
        )

    staff = await get_staff_by_tg(uid)
    if staff:
        return await message.answer(
            f"Xush kelibsiz, {staff['full_name']}! Siz allaqachon ro'yxatdan o'tgansiz.",
            reply_markup=staff_menu(),
        )

    await show_main_menu(
        message,
        "Assalomu alaykum! Axborot texnologiyalari va menejment universiteti "
        "Talabalar va Koordinatorlar Portali botiga xush kelibsiz.\n\n"
        "Tizimga kim sifatida kirmoqchisiz yoki fakultetni tanlang:",
    )


async def show_main_menu(message: types.Message, text="Bosh menyu:"):
    staff = await get_staff_by_tg(message.from_user.id)
    await message.answer(text, reply_markup=main_menu(is_staff=bool(staff)))


@dp.message_handler(commands=["cancel"], state="*")
@dp.message_handler(text=BTN_CANCEL, state="*")
async def cancel_any(message: types.Message, state: FSMContext):
    await state.finish()
    await show_main_menu(message, "Bekor qilindi.")


@dp.message_handler(text=BTN_BACK, state="*")
async def go_back(message: types.Message, state: FSMContext):
    await state.finish()
    await show_main_menu(message)


@dp.message_handler(text=BTN_FAC_IT, state="*")
async def show_it_faculty(message: types.Message, state: FSMContext):
    await state.finish()
    staff_list = await fetch_all("SELECT * FROM staff WHERE faculty='it' AND is_active=1")
    if not staff_list:
        return await message.answer("Bu fakultet bo'yicha rahbarlar topilmadi.")
    text = "💻 <b>Raqamli texnologiyalar fakulteti rahbarlari va xodimlari:</b>\n\n"
    for s in staff_list:
        pos_name = POSITIONS.get(s["position"], s["position"])
        text += (
            f"👤 <b>{s['full_name']}</b>\n"
            f"📌 Lavozimi: {pos_name}\n"
            f"📞 Tel: {s['phone'] or 'Kiritilmagan'}\n"
            f"✉️ Email: {s['email'] or 'Kiritilmagan'}\n\n"
        )
    await message.answer(text, parse_mode="HTML")


@dp.message_handler(text=BTN_FAC_SOCIAL, state="*")
async def show_social_faculty(message: types.Message, state: FSMContext):
    await state.finish()
    staff_list = await fetch_all("SELECT * FROM staff WHERE faculty='social' AND is_active=1")
    if not staff_list:
        return await message.answer("Bu fakultet bo'yicha rahbarlar topilmadi.")
    text = "📚 <b>Ijtimoiy fanlar fakulteti rahbarlari va xodimlari:</b>\n\n"
    for s in staff_list:
        pos_name = POSITIONS.get(s["position"], s["position"])
        text += (
            f"👤 <b>{s['full_name']}</b>\n"
            f"📌 Lavozimi: {pos_name}\n"
            f"📞 Tel: {s['phone'] or 'Kiritilmagan'}\n"
            f"✉️ Email: {s['email'] or 'Kiritilmagan'}\n\n"
        )
    await message.answer(text, parse_mode="HTML")


@dp.message_handler(text=BTN_STUDENT, state="*")
async def student_entry(message: types.Message, state: FSMContext):
    await state.finish()
    rows = [(f"{v['name']} ({v['role']})", f"coord_{k}") for k, v in COORDINATORS_DB.items()]
    await message.answer(
        "O'zingiz bog'lanmoqchi bo'lgan yo'nalish yoki koordinatorni tanlang:",
        reply_markup=inline(rows),
    )


@dp.callback_query_handler(lambda c: c.data.startswith("coord_"), state="*")
async def select_coordinator(callback_query: types.CallbackQuery, state: FSMContext):
    coord_key = callback_query.data.split("_", 1)[1]
    info = COORDINATORS_DB.get(coord_key)
    await callback_query.answer()
    if not info:
        return
    await state.update_data(coord_key=coord_key, direction=info["role"], coord_name=info["name"])
    await StudentRegistration.waiting_for_name.set()
    await bot.send_message(
        callback_query.from_user.id,
        f"🎯 Tanlangan yo'nalish: {info['role']}\n"
        f"👤 Mas'ul Koordinator: {info['name']}\n\n"
        f"✍️ Ushbu yo'nalishga ariza topshirish uchun Ism va Familiyangizni kiriting:",
        reply_markup=cancel_kb(),
    )


@dp.message_handler(state=StudentRegistration.waiting_for_name)
async def get_name(message: types.Message, state: FSMContext):
    if not message.text or len(message.text.strip()) < 3:
        return await message.answer("Iltimos, to'liq ism va familiyangizni yozing.")
    await state.update_data(student_name=message.text.strip())
    await StudentRegistration.waiting_for_phone.set()
    await message.answer("Endi aloqa uchun Telefon raqamingizni kiriting (Masalan: +998901234567):")


@dp.message_handler(state=StudentRegistration.waiting_for_phone)
async def get_phone(message: types.Message, state: FSMContext):
    phone = (message.text or "").replace(" ", "")
    if not re.match(r"^\+?\d{9,13}$", phone):
        return await message.answer("❗ Telefon raqami noto'g'ri. Masalan: +998901234567")
    await state.update_data(phone=phone)
    await StudentRegistration.waiting_for_attachment.set()
    await message.answer(
        "📎 Arizaga rasm yoki hujjat biriktirasizmi?\n"
        "Rasm/hujjat/izoh yuboring yoki pastdagi <b>«⏭ Faylsiz yuborish»</b> tugmasini bosing.",
        parse_mode="HTML",
        reply_markup=attachment_kb(),
    )


async def _finalize_application(
    message: types.Message,
    state: FSMContext,
    file_id: str = None,
    file_type: str = None,
    extra_note: str = None,
):
    d = await state.get_data()
    await state.finish()

    created = now_str()
    last_row = await fetch_one("SELECT COALESCE(MAX(id), 0) AS max_id FROM applications")
    next_num = 100 + int(last_row["max_id"] if last_row else 0) + 1
    app_code = f"#AR-{next_num}"

    note_text = extra_note or f"Yo'nalish: {d['direction']}"
    await execute(
        """INSERT INTO applications(
               app_code, student_tg_id, student_name, phone, direction, coord_key,
               message_text, file_id, file_type, status, created_at
           ) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (
            app_code,
            message.from_user.id,
            d["student_name"],
            d["phone"],
            d["direction"],
            d["coord_key"],
            note_text,
            file_id,
            file_type,
            "Kutilmoqda",
            created,
        ),
    )

    busy_coords = await fetch_all(
        "SELECT telegram_id FROM coordinators WHERE coord_key=? AND telegram_id IS NOT NULL AND is_busy=1",
        (d["coord_key"],),
    )
    coord_caption = (
        f"🆕 <b>Yangi ariza ({app_code})</b>\n"
        f"👤 {d['student_name']}\n"
        f"📞 {d['phone']}\n"
        f"🎯 {d['direction']}"
    )
    if note_text and note_text != f"Yo'nalish: {d['direction']}":
        coord_caption += f"\n📝 Izoh: {note_text}"

    kb = quick_reply_kb(app_code)
    for r in await fetch_all(
        "SELECT telegram_id FROM coordinators WHERE coord_key=? AND telegram_id IS NOT NULL",
        (d["coord_key"],),
    ):
        try:
            if file_type == "photo" and file_id:
                await bot.send_photo(
                    r["telegram_id"], file_id, caption=coord_caption, parse_mode="HTML", reply_markup=kb
                )
            elif file_type == "document" and file_id:
                await bot.send_document(
                    r["telegram_id"], file_id, caption=coord_caption, parse_mode="HTML", reply_markup=kb
                )
            else:
                await bot.send_message(
                    r["telegram_id"], coord_caption, parse_mode="HTML", reply_markup=kb
                )
        except TelegramAPIError:
            pass

    student_msg = (
        f"🎉 Arizangiz muvaffaqiyatli qabul qilindi!\n\n"
        f"🆔 Ariza kodi: <b>{app_code}</b>\n"
        f"📌 Holat: <b>Kutilmoqda</b>\n"
        f"👤 Talaba: {d['student_name']}\n"
        f"📞 Tel: {d['phone']}\n"
        f"🎯 Yo'nalish: {d['direction']}\n"
        f"👔 Koordinator: {d['coord_name']}"
    )
    if busy_coords:
        student_msg += "\n\n⏳ <i>Koordinator hozir darsda — javob biroz kechikishi mumkin.</i>"

    await message.answer(student_msg, parse_mode="HTML")
    await show_main_menu(message)


@dp.message_handler(
    state=StudentRegistration.waiting_for_attachment,
    content_types=[ContentType.PHOTO, ContentType.DOCUMENT, ContentType.TEXT],
)
async def get_attachment(message: types.Message, state: FSMContext):
    if message.text and message.text == BTN_SKIP_FILE:
        return await _finalize_application(message, state)
    if message.photo:
        return await _finalize_application(
            message,
            state,
            file_id=message.photo[-1].file_id,
            file_type="photo",
            extra_note=(message.caption or "").strip() or None,
        )
    if message.document:
        return await _finalize_application(
            message,
            state,
            file_id=message.document.file_id,
            file_type="document",
            extra_note=(message.caption or "").strip() or None,
        )
    if message.text and message.text.strip():
        return await _finalize_application(message, state, extra_note=message.text.strip())
    await message.answer("Iltimos, rasm/hujjat yuboring yoki «⏭ Faylsiz yuborish» tugmasini bosing.")


@dp.message_handler(text=BTN_MY_APPS, state="*")
async def my_applications(message: types.Message, state: FSMContext):
    await state.finish()
    rows = await fetch_all(
        """SELECT app_code, id, direction, status, reply_text, created_at
           FROM applications
           WHERE student_tg_id=?
           ORDER BY id DESC LIMIT 15""",
        (message.from_user.id,),
    )
    if not rows:
        return await message.answer("📄 Sizda hali yuborilgan arizalar mavjud emas.")

    lines = ["📄 <b>Sizning arizalaringiz:</b>\n"]
    for r in rows:
        code = r["app_code"] or f"#AR-{100 + r['id']}"
        status = r["status"] or "Kutilmoqda"
        line = f"• <b>{code}</b> — {r['direction']}\n  📌 Holat: <b>{status}</b> ({r['created_at'][:16]})"
        if r["reply_text"]:
            line += f"\n  💬 Javob: <i>{r['reply_text']}</i>"
        lines.append(line)

    await message.answer("\n\n".join(lines), parse_mode="HTML")


@dp.callback_query_handler(lambda c: c.data and c.data.startswith("qrep:"), state="*")
async def handle_quick_reply(call: types.CallbackQuery):
    _, app_code, key = call.data.split(":", 2)
    reply_label = QUICK_REPLIES.get(key)
    if not reply_label:
        return await call.answer("Noma'lum tugma", show_alert=True)

    app_row = await fetch_one("SELECT * FROM applications WHERE app_code=?", (app_code,))
    if not app_row:
        return await call.answer("Ariza topilmadi", show_alert=True)

    new_status = "Hal qilindi" if key == "solved" else "Ko‘rib chiqilmoqda"
    await execute(
        "UPDATE applications SET status=?, reply_text=? WHERE app_code=?",
        (new_status, reply_label, app_code),
    )

    try:
        await bot.send_message(
            app_row["student_tg_id"],
            f"🔔 <b>{app_code}</b> arizangiz bo‘yicha yangilanish:\n"
            f"📌 Holat: <b>{new_status}</b>\n"
            f"💬 Javob: <b>{reply_label}</b>",
            parse_mode="HTML",
        )
    except TelegramAPIError:
        pass

    await call.answer("Javob yuborildi!")
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramAPIError:
        pass


@dp.message_handler(text=BTN_COORDINATOR, state="*")
async def coordinator_entry(message: types.Message, state: FSMContext):
    await state.finish()
    uid = message.from_user.id
    coord = await get_coordinator_by_tg(uid)
    if coord:
        return await message.answer(f"Xush kelibsiz, {coord['full_name']}!", reply_markup=coordinator_menu())
    await CoordinatorLogin.waiting_for_login.set()
    await message.answer(
        "👔 Koordinator sifatida kirish uchun loginingizni kiriting\n(Masalan: <code>kamronbek123</code>):",
        parse_mode="HTML",
        reply_markup=cancel_kb(),
    )


@dp.message_handler(state=CoordinatorLogin.waiting_for_login)
async def get_login_step(message: types.Message, state: FSMContext):
    login = (message.text or "").strip().lower()
    coord = await fetch_one("SELECT * FROM coordinators WHERE login=?", (login,))
    if not coord:
        return await message.answer("❌ Bunday login topilmadi. Qaytadan urinib ko'ring:")
    await state.update_data(coord_id=coord["id"], coord_name=coord["full_name"])
    await CoordinatorLogin.waiting_for_telegram_id.set()
    await message.answer(
        f"✅ Topildi: <b>{coord['full_name']}</b>\n\nEndi shaxsiy <b>Telegram ID</b> raqamingizni kiriting:",
        parse_mode="HTML",
        reply_markup=cancel_kb(),
    )


@dp.message_handler(state=CoordinatorLogin.waiting_for_telegram_id)
async def get_telegram_id_step(message: types.Message, state: FSMContext):
    text = (message.text or "").strip()
    if not text.isdigit():
        return await message.answer("❗ Telegram ID faqat raqamlardan iborat bo'lishi kerak. Qaytadan kiriting:")
    tg_id = int(text)
    d = await state.get_data()
    await state.finish()
    await execute("UPDATE coordinators SET telegram_id=?, last_login=? WHERE id=?", (tg_id, now_str(), d["coord_id"]))
    await set_role(tg_id, "coordinator")
    await message.answer(
        f"🎉 Tabriklaymiz, {d['coord_name']}! Telegram ID muvaffaqiyatli bog'landi.",
        reply_markup=coordinator_menu(),
    )


@dp.message_handler(text=BTN_LOGOUT, state="*")
async def logout(message: types.Message, state: FSMContext):
    await state.finish()
    await show_main_menu(message, "Tizimdan chiqdingiz.")


@dp.message_handler(text=BTN_APPLICATIONS, state="*")
async def show_applications(message: types.Message, state: FSMContext):
    await state.finish()
    coord = await get_coordinator_by_tg(message.from_user.id)
    if not coord:
        return await message.answer("⛔ Avval koordinator sifatida tizimga kiring.")
    apps = await applications_for(coord)
    if not apps:
        return await message.answer("📋 Hozircha hech qanday ariza kelmadi.")
    chunk = f"📋 Jami kelgan arizalar: {len(apps)} ta\n\n"
    for i, a in enumerate(apps, 1):
        code = a["app_code"] or f"#AR-{100 + a['id']}"
        status = a["status"] or "Kutilmoqda"
        item = (
            f"{i}. <b>{code}</b> — {a['student_name']}\n"
            f"   📞 Tel: {a['phone']}\n"
            f"   🎯 Yo'nalish: {a['direction']}\n"
            f"   📌 Holat: {status}\n"
            f"   🕒 {a['created_at'][:16]}\n\n"
        )
        if len(chunk) + len(item) > 4000:
            await message.answer(chunk, parse_mode="HTML")
            chunk = ""
        chunk += item
    if chunk:
        await message.answer(chunk, parse_mode="HTML")


@dp.message_handler(text=BTN_STATS, state="*")
async def show_stats(message: types.Message, state: FSMContext):
    await state.finish()
    if not await is_coordinator(message.from_user.id):
        return await message.answer("⛔ Avval koordinator sifatida tizimga kiring.")

    today_prefix = datetime.now(TZ).strftime("%Y-%m-%d")
    today_row = await fetch_one(
        "SELECT COUNT(*) AS cnt FROM applications WHERE created_at LIKE ?",
        (f"{today_prefix}%",),
    )
    active_users_row = await fetch_one("SELECT COUNT(*) AS cnt FROM users WHERE role='student'")
    top_dirs = await fetch_all(
        """SELECT direction, COUNT(*) AS cnt
           FROM applications
           GROUP BY direction
           ORDER BY cnt DESC LIMIT 5"""
    )

    top_text = "Ma'lumot yetarli emas"
    if top_dirs:
        top_text = "\n".join(f"  • {d['direction']}: <b>{d['cnt']}</b> ta" for d in top_dirs)

    await message.answer(
        f"📊 <b>Statistika ({today_prefix})</b>\n\n"
        f"📥 Bugungi arizalar: <b>{today_row['cnt']}</b> ta\n"
        f"🎓 Faol talabalar: <b>{active_users_row['cnt']}</b> nafar\n\n"
        f"🔥 <b>Ko‘p murojaat tushgan yo‘nalishlar:</b>\n{top_text}",
        parse_mode="HTML",
    )


@dp.message_handler(text=BTN_BUSY_TOGGLE, state="*")
async def toggle_busy_mode(message: types.Message, state: FSMContext):
    await state.finish()
    uid = message.from_user.id
    row = await fetch_one("SELECT is_busy, full_name FROM coordinators WHERE telegram_id=?", (uid,))
    if not row:
        return await message.answer("⛔ Bu tugma faqat bazadagi koordinatorlar uchun.")
    new_val = 0 if row["is_busy"] else 1
    await execute("UPDATE coordinators SET is_busy=? WHERE telegram_id=?", (new_val, uid))
    if new_val:
        await message.answer(
            "🎓 <b>Darsdaman rejimi YOQILDI.</b> Yangi ariza yuborgan talabalarga javob kechikishi mumkinligi xabar qilinadi.",
            parse_mode="HTML",
        )
    else:
        await message.answer("✅ <b>Darsdaman rejimi O‘CHIRILDI.</b>", parse_mode="HTML")


@dp.message_handler(text=BTN_EXPORT_CSV, state="*")
async def export_csv(message: types.Message, state: FSMContext):
    await state.finish()
    coord = await get_coordinator_by_tg(message.from_user.id)
    if not coord:
        return await message.answer("⛔ Avval koordinator sifatida tizimga kiring.")
    apps = await applications_for(coord)
    if not apps:
        return await message.answer("Eksport qilish uchun arizalar yo‘q.")

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Kod", "Talaba", "Telefon", "Yo'nalish", "Holat", "Javob", "Sana"])
    for a in apps:
        code = a["app_code"] or f"#AR-{100 + a['id']}"
        writer.writerow([
            code,
            a["student_name"],
            a["phone"],
            a["direction"],
            a["status"] or "Kutilmoqda",
            a["reply_text"] or "",
            a["created_at"],
        ])

    data = io.BytesIO(buf.getvalue().encode("utf-8-sig"))
    data.name = f"arizalar_{datetime.now(TZ).strftime('%Y%m%d_%H%M')}.csv"
    await message.answer_document(data, caption="📥 Arizalar ro‘yxati (CSV)")


@dp.message_handler(text=BTN_BROADCAST, state="*")
async def start_broadcast(message: types.Message, state: FSMContext):
    await state.finish()
    if not await is_coordinator(message.from_user.id):
        return await message.answer("⛔ Avval koordinator sifatida tizimga kiring.")
    await BroadcastState.waiting_for_content.set()
    await message.answer(
        "📝 E'lon matnini yozing yoki rasm yuboring (matn rasmga izoh bo'lib ketadi).",
        reply_markup=cancel_kb(),
    )


@dp.message_handler(state=BroadcastState.waiting_for_content, content_types=[ContentType.TEXT, ContentType.PHOTO])
async def bc_content(message: types.Message, state: FSMContext):
    photo = message.photo[-1].file_id if message.photo else None
    text = message.caption if photo else message.text
    if photo and text and len(text) > 1024:
        return await message.answer("❗ Rasm izohi 1024 belgidan oshmasligi kerak.")
    await state.update_data(text=text, photo=photo)
    await BroadcastState.waiting_for_button.set()
    await message.answer("🔘 Inline tugma qo'shasizmi?\nFormat: Tugma matni | https://havola.uz\nKerak bo'lmasa: yo'q")


@dp.message_handler(state=BroadcastState.waiting_for_button)
async def bc_button(message: types.Message, state: FSMContext):
    raw = (message.text or "").strip()
    btn_text = btn_url = None
    if raw.lower() not in {"yo'q", "yoq", "yo‘q", "-", "no"}:
        if "|" not in raw:
            return await message.answer("❗ Format: Tugma matni | https://havola.uz  (yoki: yo'q)")
        btn_text, btn_url = (p.strip() for p in raw.split("|", 1))
        if not btn_text or not btn_url.startswith(("http://", "https://", "tg://")):
            return await message.answer("❗ Havola http:// yoki https:// bilan boshlanishi kerak.")
    await state.update_data(btn_text=btn_text, btn_url=btn_url)
    await BroadcastState.waiting_for_target.set()
    await message.answer(
        "👥 Kimga yuboriladi?",
        reply_markup=inline([
            ("👥 Hamma foydalanuvchilar", "target_all"),
            ("🎓 Faqat talabalar", "target_students"),
            ("👔 Faqat koordinatorlar", "target_coordinators"),
        ]),
    )


@dp.callback_query_handler(lambda c: c.data.startswith("target_"), state=BroadcastState.waiting_for_target)
async def bc_target(call: types.CallbackQuery, state: FSMContext):
    await call.answer()
    await state.update_data(target=call.data.split("_", 1)[1])
    await BroadcastState.waiting_for_when.set()
    await call.message.edit_text(
        "⏰ Qachon yuboriladi?",
        reply_markup=inline([("⚡ Hozir yuborish", "when_now"), ("🗓 Rejalashtirish", "when_later")]),
    )


@dp.callback_query_handler(lambda c: c.data.startswith("when_"), state=BroadcastState.waiting_for_when)
async def bc_when(call: types.CallbackQuery, state: FSMContext):
    await call.answer()
    if call.data == "when_now":
        await state.update_data(when="now", send_at=None, repeat="once")
        await call.message.delete()
        return await bc_show_confirm(call.from_user.id, state)
    await state.update_data(when="later")
    await BroadcastState.waiting_for_datetime.set()
    await call.message.edit_text("🗓 Sana va vaqtni kiriting (Toshkent vaqti):\nFormat: 2026-12-01 09:30")


@dp.message_handler(state=BroadcastState.waiting_for_datetime)
async def bc_datetime(message: types.Message, state: FSMContext):
    try:
        dt = datetime.strptime((message.text or "").strip(), "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
    except ValueError:
        return await message.answer("❗ Format noto'g'ri. Masalan: 2026-12-01 09:30")
    if dt <= datetime.now(TZ):
        return await message.answer("❗ Vaqt kelajakda bo'lishi kerak.")
    await state.update_data(send_at=dt.strftime(FMT))
    await BroadcastState.waiting_for_repeat.set()
    await message.answer(
        "🔁 Takrorlansinmi?",
        reply_markup=inline([("1️⃣ Bir marta", "rep_once"), ("📆 Har kuni", "rep_daily"), ("🔁 Har hafta", "rep_weekly")]),
    )


@dp.callback_query_handler(lambda c: c.data.startswith("rep_"), state=BroadcastState.waiting_for_repeat)
async def bc_repeat(call: types.CallbackQuery, state: FSMContext):
    await call.answer()
    await state.update_data(repeat=call.data.split("_", 1)[1])
    await call.message.delete()
    await bc_show_confirm(call.from_user.id, state)


async def bc_show_confirm(chat_id, state: FSMContext):
    d = await state.get_data()
    await BroadcastState.waiting_for_confirm.set()
    await bot.send_message(chat_id, "👁 Xabar ko'rinishi:")
    await send_content(chat_id, d["text"], d["photo"], d["btn_text"], d["btn_url"])
    when = "hozir" if d["when"] == "now" else f"{d['send_at'][:16]} ({REPEAT_NAMES[d['repeat']]})"
    await bot.send_message(
        chat_id,
        f"👥 Auditoriya: {TARGET_NAMES[d['target']]}\n⏰ Yuborish: {when}\n\nTasdiqlaysizmi?",
        reply_markup=inline([("✅ Tasdiqlash", "confirm_yes"), ("❌ Bekor", "confirm_no")], 2),
    )


async def _send_now(chat_id, d):
    ok, fail = await broadcast(d["text"], d["photo"], d["btn_text"], d["btn_url"], d["target"])
    await bot.send_message(
        chat_id,
        f"✅ E'loningiz {ok} ta foydalanuvchiga yetkazildi!\n⚠️ Yetib bormadi: {fail} ta",
        reply_markup=coordinator_menu(),
    )


@dp.callback_query_handler(lambda c: c.data.startswith("confirm_"), state=BroadcastState.waiting_for_confirm)
async def bc_confirm(call: types.CallbackQuery, state: FSMContext):
    await call.answer()
    d = await state.get_data()
    await state.finish()
    await call.message.edit_reply_markup()
    if call.data == "confirm_no":
        return await call.message.answer("Bekor qilindi.", reply_markup=coordinator_menu())
    if d["when"] == "now":
        await call.message.answer("⏳ Yuborilmoqda...")
        asyncio.create_task(_send_now(call.from_user.id, d))
    else:
        sid = await execute(
            """INSERT INTO scheduled_messages(created_by, text, photo_file_id, button_text, button_url, target, send_at, repeat)
               VALUES (?,?,?,?,?,?,?,?)""",
            (call.from_user.id, d["text"], d["photo"], d["btn_text"], d["btn_url"], d["target"], d["send_at"], d["repeat"]),
        )
        await call.message.answer(f"🗓 Rejalashtirildi (#{sid}): {d['send_at'][:16]}", reply_markup=coordinator_menu())


@dp.message_handler(text=BTN_SCHEDULED, state="*")
async def list_scheduled(message: types.Message, state: FSMContext):
    await state.finish()
    if not await is_coordinator(message.from_user.id):
        return await message.answer("⛔ Avval koordinator sifatida tizimga kiring.")
    rows = await fetch_all("SELECT * FROM scheduled_messages WHERE status='pending' ORDER BY send_at LIMIT 10")
    if not rows:
        return await message.answer("Rejalashtirilgan xabarlar yo'q.")
    for r in rows:
        await message.answer(
            f"#{r['id']} • {r['send_at'][:16]} • {REPEAT_NAMES[r['repeat']]} • {TARGET_NAMES[r['target']]}\n"
            f"{(r['text'] or '[rasm]')[:80]}",
            reply_markup=inline([("🗑 Bekor qilish", f"sched_cancel_{r['id']}")]),
        )


@dp.callback_query_handler(lambda c: c.data.startswith("sched_cancel_"), state="*")
async def cancel_scheduled(call: types.CallbackQuery):
    if not await is_coordinator(call.from_user.id):
        return await call.answer("⛔ Ruxsat yo'q", show_alert=True)
    await execute(
        "UPDATE scheduled_messages SET status='cancelled' WHERE id=? AND status='pending'",
        (int(call.data.rsplit("_", 1)[1]),),
    )
    await call.answer("Bekor qilindi")
    await call.message.edit_text("🗑 Bekor qilingan.")


TICKET_RE = re.compile(r"#T(\d+)")


@dp.message_handler(text=BTN_CONTACT_STAFF, state="*")
async def contact_start(message: types.Message, state: FSMContext):
    await state.finish()
    await message.answer(
        "Kim bilan bog'lanmoqchisiz?",
        reply_markup=inline([(t, f"pos_{k}") for k, t in POSITIONS.items()]),
    )


@dp.callback_query_handler(lambda c: c.data.startswith("pos_"), state="*")
async def choose_position(call: types.CallbackQuery):
    await call.answer()
    position = call.data[4:]
    staff = await fetch_all("SELECT * FROM staff WHERE position=? AND is_active=1", (position,))
    if not staff:
        return await call.message.answer("Hozircha bu bo'limda xodim yo'q.")
    await call.message.edit_text(
        f"{POSITIONS[position]} — xodimni tanlang:",
        reply_markup=inline([(s["full_name"], f"stf_{s['id']}") for s in staff]),
    )


@dp.callback_query_handler(lambda c: c.data.startswith("stf_"), state="*")
async def choose_staff(call: types.CallbackQuery, state: FSMContext):
    await call.answer()
    staff = await fetch_one("SELECT * FROM staff WHERE id=?", (int(call.data[4:]),))
    if not staff:
        return await call.message.answer("Bu xodim topilmadi.")
    await state.update_data(staff_id=staff["id"])
    await TicketState.waiting_for_text.set()
    await call.message.answer(f"✍️ {staff['full_name']}ga murojaatingizni yozing:", reply_markup=cancel_kb())


async def deliver_student_message(message: types.Message, state: FSMContext, ticket_id: int):
    text = message.text or ""
    if not text.strip():
        return await message.answer("❗ Iltimos, matn yuboring.")
    if len(text) > 3500:
        return await message.answer("❗ Xabar 3500 belgidan oshmasligi kerak.")
    ticket = await get_ticket(ticket_id)
    await add_ticket_message(ticket_id, "student", text)
    await set_ticket_status(ticket_id, "open")
    await state.finish()
    u = message.from_user
    if ticket["staff_tg_id"]:
        try:
            await bot.send_message(
                ticket["staff_tg_id"],
                f"🎫 #T{ticket_id}\n👤 {u.full_name}{f' (@{u.username})' if u.username else ''}\n\n{text}\n\n"
                "↩️ Javob berish uchun shu xabarga Reply qiling yoki tugmani bosing.",
                reply_markup=staff_ticket_kb(ticket_id),
            )
        except TelegramAPIError:
            pass
    await message.answer(f"✅ Murojaatingiz yuborildi (#T{ticket_id}). Javobni shu yerda olasiz.")
    await show_main_menu(message)


@dp.message_handler(state=TicketState.waiting_for_text)
async def new_ticket(message: types.Message, state: FSMContext):
    staff_id = (await state.get_data())["staff_id"]
    ts = now_str()
    ticket_id = await execute(
        "INSERT INTO tickets(student_tg_id, staff_id, created_at, updated_at) VALUES (?,?,?,?)",
        (message.from_user.id, staff_id, ts, ts),
    )
    await deliver_student_message(message, state, ticket_id)


@dp.callback_query_handler(lambda c: c.data.startswith("cont_"), state="*")
async def student_continue(call: types.CallbackQuery, state: FSMContext):
    ticket = await get_ticket(int(call.data[5:]))
    if not ticket or ticket["student_tg_id"] != call.from_user.id:
        return await call.answer("⛔ Ruxsat yo'q", show_alert=True)
    if ticket["status"] == "closed":
        return await call.answer("Bu murojaat yopilgan.", show_alert=True)
    await call.answer()
    await state.update_data(ticket_id=ticket["id"])
    await StudentReply.waiting_for_text.set()
    await call.message.answer("✍️ Javobingizni yozing:", reply_markup=cancel_kb())


@dp.message_handler(state=StudentReply.waiting_for_text)
async def student_reply(message: types.Message, state: FSMContext):
    await deliver_student_message(message, state, (await state.get_data())["ticket_id"])


@dp.message_handler(text=BTN_STAFF_PANEL, state="*")
async def staff_panel(message: types.Message, state: FSMContext):
    await state.finish()
    uid = message.from_user.id
    staff = await get_staff_by_tg(uid)
    if staff:
        return await message.answer(f"Xush kelibsiz, {staff['full_name']}!", reply_markup=staff_menu())
    await StaffLogin.waiting_for_login.set()
    await message.answer(
        "🧑‍🏫 Rahbariyat / Xodim sifatida kirish uchun loginingizni kiriting\n(Masalan: <code>shamiljon123</code>):",
        parse_mode="HTML",
        reply_markup=cancel_kb(),
    )


@dp.message_handler(state=StaffLogin.waiting_for_login)
async def staff_login_entered(message: types.Message, state: FSMContext):
    login = (message.text or "").strip().lower()
    staff = await fetch_one("SELECT * FROM staff WHERE login=?", (login,))
    if not staff:
        return await message.answer("❌ Bunday login topilmadi. Qaytadan urinib ko'ring:")
    await state.update_data(staff_id=staff["id"], staff_name=staff["full_name"])
    await StaffLogin.waiting_for_telegram_id.set()
    await message.answer(
        f"✅ Topildi: <b>{staff['full_name']}</b>\n\nEndi shaxsiy <b>Telegram ID</b> raqamingizni kiriting:",
        parse_mode="HTML",
        reply_markup=cancel_kb(),
    )


@dp.message_handler(state=StaffLogin.waiting_for_telegram_id)
async def staff_telegram_id_entered(message: types.Message, state: FSMContext):
    text = (message.text or "").strip()
    if not text.isdigit():
        return await message.answer("❗ Telegram ID faqat raqamlardan iborat bo'lishi kerak. Qaytadan kiriting:")
    tg_id = int(text)
    d = await state.get_data()
    await state.finish()
    await execute("UPDATE staff SET telegram_id=? WHERE id=?", (tg_id, d["staff_id"]))
    await set_role(tg_id, "staff")
    await message.answer(
        f"🎉 Tabriklaymiz, {d['staff_name']}! Telegram ID muvaffaqiyatli bog'landi.",
        reply_markup=staff_menu(),
    )


@dp.message_handler(text=BTN_OPEN_TICKETS, state="*")
async def open_tickets(message: types.Message, state: FSMContext):
    await state.finish()
    staff = await get_staff_by_tg(message.from_user.id)
    if not staff:
        return await message.answer("⛔ Siz xodim sifatida tasdiqlanmagansiz.")
    tickets = await fetch_all(
        "SELECT * FROM tickets WHERE staff_id=? AND status!='closed' ORDER BY updated_at DESC LIMIT 20",
        (staff["id"],),
    )
    if not tickets:
        return await message.answer("Ochiq murojaatlar yo'q 🎉")
    await message.answer(
        "Ochiq murojaatlar:",
        reply_markup=inline([(f"#T{t['id']} • {t['status']} • {t['updated_at'][:16]}", f"view_{t['id']}") for t in tickets]),
    )


async def own_ticket(user_id, ticket_id):
    t = await get_ticket(ticket_id)
    return t if t and t["staff_tg_id"] == user_id else None


@dp.callback_query_handler(lambda c: c.data.startswith("view_"), state="*")
async def view_ticket(call: types.CallbackQuery):
    t = await own_ticket(call.from_user.id, int(call.data[5:]))
    if not t:
        return await call.answer("⛔ Ruxsat yo'q", show_alert=True)
    await call.answer()
    hist = await fetch_all("SELECT * FROM ticket_messages WHERE ticket_id=? ORDER BY id DESC LIMIT 10", (t["id"],))
    lines = [f"{'👤' if m['sender'] == 'student' else '🧑‍🏫'} {m['text']}" for m in reversed(hist)]
    await call.message.answer(
        f"🎫 #T{t['id']} ({t['status']})\n\n" + "\n\n".join(lines),
        reply_markup=staff_ticket_kb(t["id"]),
    )


@dp.callback_query_handler(lambda c: c.data.startswith("ans_"), state="*")
async def staff_answer_button(call: types.CallbackQuery, state: FSMContext):
    t = await own_ticket(call.from_user.id, int(call.data[4:]))
    if not t:
        return await call.answer("⛔ Ruxsat yo'q", show_alert=True)
    await call.answer()
    await state.update_data(ticket_id=t["id"])
    await StaffReply.waiting_for_text.set()
    await call.message.answer(f"✍️ #T{t['id']} uchun javobingizni yozing:", reply_markup=cancel_kb())


async def send_staff_answer(message: types.Message, state: FSMContext, ticket_id: int):
    t = await own_ticket(message.from_user.id, ticket_id)
    if not t:
        return await message.answer("⛔ Bu murojaat sizga tegishli emas.")
    if t["status"] == "closed":
        return await message.answer("Bu murojaat yopilgan.")
    await add_ticket_message(ticket_id, "staff", message.text)
    await set_ticket_status(ticket_id, "answered")
    await state.finish()
    try:
        await bot.send_message(
            t["student_tg_id"],
            f"📩 {POSITIONS[t['position']]} {t['staff_name']} javobi (#T{ticket_id}):\n\n{message.text}",
            reply_markup=inline([("✍️ Javob yozish", f"cont_{ticket_id}")]),
        )
        await message.answer("✅ Javob talabaga yuborildi.", reply_markup=staff_menu())
    except TelegramAPIError:
        await message.answer("⚠️ Talabaga yetkazib bo'lmadi.", reply_markup=staff_menu())


@dp.message_handler(state=StaffReply.waiting_for_text)
async def staff_answer_text(message: types.Message, state: FSMContext):
    await send_staff_answer(message, state, (await state.get_data())["ticket_id"])


def _is_ticket_reply(m: types.Message) -> bool:
    return bool(m.reply_to_message and m.reply_to_message.text and TICKET_RE.search(m.reply_to_message.text))


@dp.message_handler(_is_ticket_reply, content_types=ContentType.TEXT, state="*")
async def staff_native_reply(message: types.Message, state: FSMContext):
    await send_staff_answer(message, state, int(TICKET_RE.search(message.reply_to_message.text).group(1)))


@dp.callback_query_handler(lambda c: c.data.startswith("cls_"), state="*")
async def close_ticket(call: types.CallbackQuery):
    t = await own_ticket(call.from_user.id, int(call.data[4:]))
    if not t:
        return await call.answer("⛔ Ruxsat yo'q", show_alert=True)
    await set_ticket_status(t["id"], "closed")
    await call.answer("Yopildi")
    try:
        await bot.send_message(t["student_tg_id"], f"✅ Murojaatingiz #T{t['id']} yopildi.")
    except TelegramAPIError:
        pass


async def on_startup(dispatcher):
    await init_db()
    await seed_coordinators()
    await seed_staff()
    scheduler.add_job(
        process_due,
        "interval",
        minutes=1,
        max_instances=1,
        coalesce=True,
        id="process_due",
        replace_existing=True,
    )
    scheduler.start()


async def on_shutdown(dispatcher):
    scheduler.shutdown(wait=False)
    await dispatcher.storage.close()
    await bot.session.close()


if __name__ == "__main__":
    executor.start_polling(dp, skip_updates=True, on_startup=on_startup, on_shutdown=on_shutdown)