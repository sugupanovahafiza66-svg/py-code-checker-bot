import ast
import asyncio
import logging
import os
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import Message
from dotenv import load_dotenv
from google import genai
from google.genai import types

# Қоршаған орта айнымалыларын жүктеу
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Логтарды баптау
logging.basicConfig(level=logging.INFO)

# Бот және Gemini клиентін инициализациялау
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
ai_client = genai.Client(api_key=GEMINI_API_KEY)

SYSTEM_PROMPT = """
Сен — тәжірибелі Python бағдарламалау оқытушысы және оқу-көмекшісің.
Студент жіберген Python кодын мұқият тексеріп, келесі құрылым бойынша жауап бер:

1. **Синтаксис және орындалуы**: Кодта синтаксистік қателер бар ма?
2. **Логикалық талдау**: Код логикасы дұрыс па, тиімділігі қандай, шеткі жағдайлар (edge cases) ескерілген бе?
3. **Қателер мен ұсыныстар**: Қателер болса, оларды қарапайым тілмен түсіндір және дұрыс нұсқасын көрсет.
4. **Алдын ала баға**: Кодты 10 балдық шкала бойынша бағала (мысалы: **Баға: 8/10**) және неге бұл баға қойылғанын қысқаша негізде.

Жауапты қазақ тілінде, студентке түсінікті әрі қолдау көрсететін форматта жаз.
"""


def check_syntax_locally(code: str) -> str:
    """Python-ның кіріктірілген ast модулі арқылы синтаксисті жылдам тексеру."""
    try:
        ast.parse(code)
        return "Синтаксистік қате табылмады."
    except SyntaxError as e:
        return f"Синтаксистік қате (жол {e.lineno}): {e.msg}"


async def analyze_code_with_ai(code: str, syntax_status: str) -> str:
    """Кодты Gemini API арқылы талдау."""
    prompt = (
        f"Алдын ала синтаксис тексерісінің нәтижесі: {syntax_status}\n\n"
        f"Студенттің коды:\n```python\n{code}\n```"
    )
    try:
        response = await asyncio.to_thread(
            ai_client.models.generate_content,
            model="gemini-3.5-flash-lite",
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.3,
            ),
        )
        return response.text
    except Exception as e:
        logging.error(f"AI талдау қатесі: {e}")
        return "Кешіріңіз, кодты талдау кезінде техникалық қате орын алды. Кейінірек қайталап көріңіз."


@dp.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(
        "Сәлем! Мен Python кодтарын тексеретін оқу-көмекші ботпын.\n\n"
        "Маған Python кодын мәтін түрінде жіберіңіз немесе `.py` файлын жүктеңіз. "
        "Мен синтаксис пен логиканы тексеріп, қателерді түсіндіріп, 10 балдық шкаламен алдын ала баға беремін."
    )


@dp.message(F.document)
async def handle_document(message: Message):
    doc = message.document
    if not doc.file_name or not doc.file_name.endswith(".py"):
        await message.answer("Тек `.py` форматындағы Python файлдарын жіберіңіз.")
        return

    wait_msg = await message.answer("Файл жүктеліп, талдануда...")
    file = await bot.get_file(doc.file_id)
    file_bytes = await bot.download_file(file.file_path)
    code = file_bytes.read().decode("utf-8", errors="replace")

    syntax_status = check_syntax_locally(code)
    analysis = await analyze_code_with_ai(code, syntax_status)

    await wait_msg.delete()
    await message.answer(analysis, parse_mode="Markdown")


@dp.message(F.text)
async def handle_text_code(message: Message):
    code = message.text.strip()
    if not code:
        return

    wait_msg = await message.answer("Код тексерілуде, күте тұрыңыз...")
    syntax_status = check_syntax_locally(code)
    analysis = await analyze_code_with_ai(code, syntax_status)

    await wait_msg.delete()
    await message.answer(analysis, parse_mode="Markdown")


async def main():
    logging.info("Бот іске қосылды...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())