import asyncio
import requests
from aiogram import Bot, Dispatcher, types
from aiogram.types import Message
from aiogram.filters import Command

# === НАСТРОЙКИ ===
BOT_TOKEN = "8665227118:AAEL8DysVOnTAzq0268mYcDylNoQjv2uq4A"
CRYPTO_TOKEN = "569144:AAs82ABvMXw8uTlYYfIrZOMWZA5C7bYhfdr"

BASE = "https://pay.crypt.bot/api"
HEADERS = {"Crypto-Pay-API-Token": CRYPTO_TOKEN}

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


# === ФУНКЦИЯ: получить чеки ===
def get_checks():
    r = requests.get(
        f"{BASE}/getChecks",
        headers=HEADERS,
        params={"status": "active"}
    )
    return r.json().get("result", {}).get("items", [])


# === ФУНКЦИЯ: удалить чек ===
def delete_check(check_id):
    r = requests.get(
        f"{BASE}/deleteCheck",
        headers=HEADERS,
        params={"check_id": check_id}
    )
    return r.json()


# === КОМАНДА: /start ===
@dp.message(Command("start"))
async def start(message: Message):
    await message.answer(
        "Бот для работы с Crypto Pay\n\n"
        "/checks - показать чеки\n"
        "/delete - удалить все чеки"
    )


# === КОМАНДА: показать чеки ===
@dp.message(Command("checks"))
async def checks_handler(message: Message):
    checks = get_checks()

    if not checks:
        await message.answer("Нет активных чеков")
        return

    text = ""
    for check in checks:
        text += (
            f"ID: {check['check_id']}\n"
            f"Сумма: {check['amount']} {check['asset']}\n"
            f"Ссылка: {check['bot_check_url']}\n"
            f"------\n"
        )

    await message.answer(text)


# === КОМАНДА: удалить чеки ===
@dp.message(Command("delete"))
async def delete_handler(message: Message):
    checks = get_checks()

    if not checks:
        await message.answer("Нет чеков для удаления")
        return

    deleted = 0

    for check in checks:
        delete_check(check["check_id"])
        deleted += 1

    await message.answer(f"Удалено чеков: {deleted}")


# === ЗАПУСК ===
async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())