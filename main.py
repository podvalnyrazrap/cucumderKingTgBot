import asyncio
from aiogram import Bot, Dispatcher
from config import BOT_TOKEN



#from fun import router as fun_router
#from games import router as games_router
from handlers.mafia import router as mafia_router

from handlers.moderation import router as moderation_router

# из папки utils
from utils.welcome import router as welcome_router

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
from handlers.cucumber import router as cucumber_router
dp.include_router(cucumber_router)
dp.include_router(welcome_router)
dp.include_router(mafia_router)

dp.include_router(moderation_router)
#dp.include_router(oderation_router)
#dp.include_router(fun_router)

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())