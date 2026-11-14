import os
import aiohttp
from pyrogram import Client, filters
from pyrogram.types import Message

IMGBB_API_KEY = os.environ.get("IMGBB_API_KEY", "d4cc3d793cb68b2c6cdc2197588e895c")

@Client.on_message(filters.command(["img", "cup", "telegraph"], prefixes="/") & filters.reply)
async def c_upload(client, message: Message):
    reply = message.reply_to_message
    if not reply.media:
        return await message.reply_text("Reply to a media to upload it to Cloud.")
    if reply.document and reply.document.file_size > 5 * 1024 * 1024:  # 5 MB
        return await message.reply_text("File size limit is 5 MB.")
    msg = await message.reply_text("Processing...")
    downloaded_media = None
    try:
        downloaded_media = await reply.download()
        if not downloaded_media:
            return await msg.edit_text("Something went wrong during download.")

        data = aiohttp.FormData()
        data.add_field("key", IMGBB_API_KEY)
        with open(downloaded_media, "rb") as f:
            data.add_field("image", f.read(), filename=os.path.basename(downloaded_media))

        async with aiohttp.ClientSession() as session:
            async with session.post("https://api.imgbb.com/1/upload", data=data, timeout=aiohttp.ClientTimeout(total=30)) as resp:
                if resp.status == 200:
                    result = await resp.json()
                    if result.get("success"):
                        await msg.edit_text(f"{result['data']['url']}")
                    else:
                        await msg.edit_text("Something went wrong. Please try again later.")
                else:
                    await msg.edit_text("Something went wrong. Please try again later.")

    except Exception as e:
        await msg.edit_text(f"Error: {str(e)}")
    finally:
        if downloaded_media and os.path.exists(downloaded_media):
            try:
                os.remove(downloaded_media)
            except OSError:
                pass
