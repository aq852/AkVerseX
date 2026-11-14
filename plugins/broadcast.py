import datetime, time, os, asyncio, logging
from pyrogram import Client, filters
from pyrogram.errors import FloodWait
from pyrogram.errors.exceptions.bad_request_400 import MessageTooLong
from database.users_chats_db import db
from info import ADMINS
from utils import users_broadcast, groups_broadcast, temp, get_readable_time, clear_junk, junk_group
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup

logger = logging.getLogger(__name__)
lock = asyncio.Lock()


@Client.on_callback_query(filters.regex(r'^broadcast_cancel'))
async def broadcast_cancel(bot, query):
    _, ident = query.data.split("#")
    if ident == 'users':
        await query.message.edit("<b>ᴛʀʏɪɴɢ ᴛᴏ ᴄᴀɴᴄᴇʟ ᴜsᴇʀs ʙʀᴏᴀᴅᴄᴀsᴛɪɴɢ...⌛</b>")
        temp.B_USERS_CANCEL = True
    elif ident == 'groups':
        temp.B_GROUPS_CANCEL = True
        await query.message.edit("<b>ᴛʀʏɪɴɢ ᴛᴏ ᴄᴀɴᴄᴇʟ ɢʀᴏᴜᴘs ʙʀᴏᴀᴅᴄᴀsᴛɪɴɢ...⌛</b>")


@Client.on_message(filters.command("broadcast") & filters.user(ADMINS) & filters.reply)
async def broadcast_users(bot, message):
    if lock.locked():
        return await message.reply('<b>⚠️ Currently another broadcast is processing, please wait for it to complete.</b>')

    p = await message.reply(
        '<b>📌 Do you want to pin this message for users?</b>',
        reply_markup=ReplyKeyboardMarkup([['Yes', 'No']], one_time_keyboard=True, resize_keyboard=True)
    )
    msg = await bot.listen(chat_id=message.chat.id, user_id=message.from_user.id)
    if msg.text == 'Yes':
        is_pin = True
    elif msg.text == 'No':
        is_pin = False
    else:
        await p.delete()
        return await message.reply_text('❌ Wrong Response! Broadcast cancelled.')
    await p.delete()

    users = await db.get_all_users()
    b_msg = message.reply_to_message
    dreamxbotz_sts = await message.reply_text(text='<b>⚡ Initializing fast broadcast to users...⌛️</b>')
    start_time = time.time()
    total_users = await db.total_users_count()

    done = 0
    blocked = 0
    deleted = 0
    failed = 0
    success = 0
    last_edit = time.time()
    sem = asyncio.Semaphore(15)  # 15 concurrent workers

    async def send_worker(uid):
        nonlocal done, blocked, deleted, failed, success, last_edit
        if temp.B_USERS_CANCEL:
            return
        async with sem:
            if temp.B_USERS_CANCEL:
                return
            try:
                _, sts = await users_broadcast(uid, b_msg, is_pin)
                if sts == 'Success':
                    success += 1
                elif sts == "Blocked":
                    blocked += 1
                elif sts == "Deleted":
                    deleted += 1
                else:
                    failed += 1
            except Exception:
                failed += 1
            done += 1

            now = time.time()
            if now - last_edit >= 4 or done == total_users:
                last_edit = now
                time_taken = get_readable_time(now - start_time)
                percent = round((done / total_users) * 100, 1) if total_users > 0 else 0
                btn = [[InlineKeyboardButton('❌ CANCEL', callback_data='broadcast_cancel#users')]]
                try:
                    await dreamxbotz_sts.edit(
                        f"<b>⚡ <u>ʙʀᴏᴀᴅᴄᴀꜱᴛ ɪɴ ᴘʀᴏɢʀᴇꜱꜱ</u></b>\n\n"
                        f"📊 <b>ᴘʀᴏɢʀᴇꜱꜱ :</b> <code>{done} / {total_users}</code> (<b>{percent}%</b>)\n"
                        f"⏱️ <b>ᴛɪᴍᴇ ᴛᴀᴋᴇɴ :</b> <code>{time_taken}</code>\n\n"
                        f"✅ <b>ꜱᴜᴄᴄᴇꜱꜱ :</b> <code>{success}</code>\n"
                        f"🚫 <b>ʙʟᴏᴄᴋᴇᴅ :</b> <code>{blocked}</code>\n"
                        f"🗑️ <b>ᴅᴇʟᴇᴛᴇᴅ :</b> <code>{deleted}</code>\n"
                        f"⚠️ <b>ꜰᴀɪʟᴇᴅ :</b> <code>{failed}</code>",
                        reply_markup=InlineKeyboardMarkup(btn)
                    )
                except Exception:
                    pass

    async with lock:
        batch = []
        async for user in users:
            if temp.B_USERS_CANCEL:
                break
            batch.append(asyncio.create_task(send_worker(int(user['id']))))
            if len(batch) >= 150:
                await asyncio.gather(*batch)
                batch.clear()
        if batch:
            await asyncio.gather(*batch)

        time_taken = get_readable_time(time.time() - start_time)
        if temp.B_USERS_CANCEL:
            temp.B_USERS_CANCEL = False
            return await dreamxbotz_sts.edit(
                f"<b>❌ <u>ᴜꜱᴇʀꜱ ʙʀᴏᴀᴅᴄᴀꜱᴛ ᴄᴀɴᴄᴇʟʟᴇᴅ!</u></b>\n\n"
                f"⏱️ <b>ᴛɪᴍᴇ ᴛᴀᴋᴇɴ :</b> <code>{time_taken}</code>\n"
                f"📊 <b>ᴄᴏᴍᴘʟᴇᴛᴇᴅ :</b> <code>{done} / {total_users}</code>\n"
                f"✅ <b>ꜱᴜᴄᴄᴇꜱꜱ :</b> <code>{success}</code>\n"
                f"🚫 <b>ʙʟᴏᴄᴋᴇᴅ :</b> <code>{blocked}</code>\n"
                f"🗑️ <b>ᴅᴇʟᴇᴛᴇᴅ :</b> <code>{deleted}</code>\n"
                f"⚠️ <b>ꜰᴀɪʟᴇᴅ :</b> <code>{failed}</code>"
            )

        await dreamxbotz_sts.edit(
            f"<b>✅ <u>ᴜꜱᴇʀꜱ ʙʀᴏᴀᴅᴄᴀꜱᴛ ᴄᴏᴍᴘʟᴇᴛᴇᴅ!</u></b>\n\n"
            f"⏱️ <b>ᴛɪᴍᴇ ᴛᴀᴋᴇɴ :</b> <code>{time_taken}</code>\n"
            f"📊 <b>ᴛᴏᴛᴀʟ ᴜꜱᴇʀꜱ :</b> <code>{total_users}</code>\n"
            f"✅ <b>ꜱᴜᴄᴄᴇꜱꜱ :</b> <code>{success}</code>\n"
            f"🚫 <b>ʙʟᴏᴄᴋᴇᴅ :</b> <code>{blocked}</code>\n"
            f"🗑️ <b>ᴅᴇʟᴇᴛᴇᴅ :</b> <code>{deleted}</code>\n"
            f"⚠️ <b>ꜰᴀɪʟᴇᴅ :</b> <code>{failed}</code>"
        )


@Client.on_message(filters.command("grp_broadcast") & filters.user(ADMINS) & filters.reply)
async def broadcast_group(bot, message):
    if lock.locked():
        return await message.reply('<b>⚠️ Currently another broadcast is processing, please wait for it to complete.</b>')

    p = await message.reply(
        '<b>📌 Do you want to pin this message in groups?</b>',
        reply_markup=ReplyKeyboardMarkup([['Yes', 'No']], one_time_keyboard=True, resize_keyboard=True)
    )
    msg = await bot.listen(chat_id=message.chat.id, user_id=message.from_user.id)
    if msg.text == 'Yes':
        is_pin = True
    elif msg.text == 'No':
        is_pin = False
    else:
        await p.delete()
        return await message.reply_text('❌ Wrong Response! Broadcast cancelled.')
    await p.delete()

    chats = await db.get_all_chats()
    b_msg = message.reply_to_message
    dreamxbotz_sts = await message.reply_text(text='<b>⚡ Initializing fast broadcast to groups...⌛️</b>')
    start_time = time.time()
    total_chats = await db.total_chat_count()

    done = 0
    failed = 0
    success = 0
    last_edit = time.time()
    sem = asyncio.Semaphore(10)  # 10 concurrent group workers

    async def send_group_worker(cid):
        nonlocal done, failed, success, last_edit
        if temp.B_GROUPS_CANCEL:
            return
        async with sem:
            if temp.B_GROUPS_CANCEL:
                return
            try:
                sts = await groups_broadcast(cid, b_msg, is_pin)
                if sts == 'Success':
                    success += 1
                else:
                    failed += 1
            except Exception:
                failed += 1
            done += 1

            now = time.time()
            if now - last_edit >= 4 or done == total_chats:
                last_edit = now
                time_taken = get_readable_time(now - start_time)
                percent = round((done / total_chats) * 100, 1) if total_chats > 0 else 0
                btn = [[InlineKeyboardButton('❌ CANCEL', callback_data='broadcast_cancel#groups')]]
                try:
                    await dreamxbotz_sts.edit(
                        f"<b>⚡ <u>ɢʀᴏᴜᴘ ʙʀᴏᴀᴅᴄᴀꜱᴛ ɪɴ ᴘʀᴏɢʀᴇꜱꜱ</u></b>\n\n"
                        f"📊 <b>ᴘʀᴏɢʀᴇꜱꜱ :</b> <code>{done} / {total_chats}</code> (<b>{percent}%</b>)\n"
                        f"⏱️ <b>ᴛɪᴍᴇ ᴛᴀᴋᴇɴ :</b> <code>{time_taken}</code>\n\n"
                        f"✅ <b>ꜱᴜᴄᴄᴇꜱꜱ :</b> <code>{success}</code>\n"
                        f"⚠️ <b>ꜰᴀɪʟᴇᴅ :</b> <code>{failed}</code>",
                        reply_markup=InlineKeyboardMarkup(btn)
                    )
                except Exception:
                    pass

    async with lock:
        batch = []
        async for chat in chats:
            if temp.B_GROUPS_CANCEL:
                break
            batch.append(asyncio.create_task(send_group_worker(int(chat['id']))))
            if len(batch) >= 100:
                await asyncio.gather(*batch)
                batch.clear()
        if batch:
            await asyncio.gather(*batch)

        time_taken = get_readable_time(time.time() - start_time)
        if temp.B_GROUPS_CANCEL:
            temp.B_GROUPS_CANCEL = False
            return await dreamxbotz_sts.edit(
                f"<b>❌ <u>ɢʀᴏᴜᴘ ʙʀᴏᴀᴅᴄᴀꜱᴛ ᴄᴀɴᴄᴇʟʟᴇᴅ!</u></b>\n\n"
                f"⏱️ <b>ᴛɪᴍᴇ ᴛᴀᴋᴇɴ :</b> <code>{time_taken}</code>\n"
                f"📊 <b>ᴄᴏᴍᴘʟᴇᴛᴇᴅ :</b> <code>{done} / {total_chats}</code>\n"
                f"✅ <b>ꜱᴜᴄᴄᴇꜱꜱ :</b> <code>{success}</code>\n"
                f"⚠️ <b>ꜰᴀɪʟᴇᴅ :</b> <code>{failed}</code>"
            )

        try:
            await dreamxbotz_sts.edit(
                f"<b>✅ <u>ɢʀᴏᴜᴘ ʙʀᴏᴀᴅᴄᴀꜱᴛ ᴄᴏᴍᴘʟᴇᴛᴇᴅ!</u></b>\n\n"
                f"⏱️ <b>ᴛɪᴍᴇ ᴛᴀᴋᴇɴ :</b> <code>{time_taken}</code>\n"
                f"📊 <b>ᴛᴏᴛᴀʟ ɢʀᴏᴜᴘꜱ :</b> <code>{total_chats}</code>\n"
                f"✅ <b>ꜱᴜᴄᴄᴇꜱꜱ :</b> <code>{success}</code>\n"
                f"⚠️ <b>ꜰᴀɪʟᴇᴅ :</b> <code>{failed}</code>"
            )
        except MessageTooLong:
            await message.reply_text(f"Completed in {time_taken}.\nSuccess: {success}, Failed: {failed}")


@Client.on_message(filters.command("clear_junk") & filters.user(ADMINS))
async def remove_junkuser__db(bot, message):
    users = await db.get_all_users()
    b_msg = message
    sts = await message.reply_text('<b>🧹 Cleaning junk users... Please wait</b>')
    start_time = time.time()
    total_users = await db.total_users_count()
    blocked = 0
    deleted = 0
    failed = 0
    done = 0
    last_edit = time.time()
    sem = asyncio.Semaphore(15)

    async def junk_worker(uid):
        nonlocal done, blocked, deleted, failed, last_edit
        async with sem:
            try:
                pti, sh = await clear_junk(uid, b_msg)
                if not pti:
                    if sh == "Blocked":
                        blocked += 1
                    elif sh == "Deleted":
                        deleted += 1
                    elif sh == "Error":
                        failed += 1
            except Exception:
                failed += 1
            done += 1

            now = time.time()
            if now - last_edit >= 5 or done == total_users:
                last_edit = now
                try:
                    await sts.edit(
                        f"<b>🧹 <u>ᴄʟᴇᴀɴ ᴊᴜɴᴋ ɪɴ ᴘʀᴏɢʀᴇꜱꜱ</u></b>\n\n"
                        f"📊 <b>ᴄᴏᴍᴘʟᴇᴛᴇᴅ :</b> <code>{done} / {total_users}</code>\n"
                        f"🚫 <b>ʙʟᴏᴄᴋᴇᴅ :</b> <code>{blocked}</code>\n"
                        f"🗑️ <b>ᴅᴇʟᴇᴛᴇᴅ :</b> <code>{deleted}</code>"
                    )
                except Exception:
                    pass

    batch = []
    async for user in users:
        batch.append(asyncio.create_task(junk_worker(int(user['id']))))
        if len(batch) >= 150:
            await asyncio.gather(*batch)
            batch.clear()
    if batch:
        await asyncio.gather(*batch)

    time_taken = get_readable_time(time.time() - start_time)
    await sts.delete()
    await bot.send_message(
        message.chat.id,
        f"<b>✅ <u>ᴄʟᴇᴀɴ ᴊᴜɴᴋ ᴄᴏᴍᴘʟᴇᴛᴇᴅ!</u></b>\n\n"
        f"⏱️ <b>ᴛɪᴍᴇ ᴛᴀᴋᴇɴ :</b> <code>{time_taken}</code>\n"
        f"📊 <b>ᴛᴏᴛᴀʟ ᴜꜱᴇʀꜱ ᴄʜᴇᴄᴋᴇᴅ :</b> <code>{total_users}</code>\n"
        f"🚫 <b>ʙʟᴏᴄᴋᴇᴅ ʀᴇᴍᴏᴠᴇᴅ :</b> <code>{blocked}</code>\n"
        f"🗑️ <b>ᴅᴇʟᴇᴛᴇᴅ ʀᴇᴍᴏᴠᴇᴅ :</b> <code>{deleted}</code>"
    )


@Client.on_message(filters.command(["junk_group", "clear_junk_group"]) & filters.user(ADMINS))
async def junk_clear_group(bot, message):
    groups = await db.get_all_chats()
    if not groups:
        grp = await message.reply_text("❌ No groups found for clear junk groups.")
        await asyncio.sleep(30)
        await grp.delete()
        return

    b_msg = message
    sts = await message.reply_text(text='<b>🧹 Checking junk groups... Please wait</b>')
    start_time = time.time()
    total_groups = await db.total_chat_count()
    done = 0
    failed = ""
    deleted = 0

    async for group in groups:
        pti, sh, ex = await junk_group(int(group['id']), b_msg)
        if not pti:
            if sh == "deleted":
                deleted += 1
                failed += ex
                try:
                    await bot.leave_chat(int(group['id']))
                except Exception as e:
                    logger.error(f"{e} > {group['id']}")
        done += 1
        if not done % 25:
            try:
                await sts.edit(
                    f"<b>🧹 <u>ᴊᴜɴᴋ ɢʀᴏᴜᴘꜱ ɪɴ ᴘʀᴏɢʀᴇꜱꜱ</u></b>\n\n"
                    f"📊 <b>ᴄᴏᴍᴘʟᴇᴛᴇᴅ :</b> <code>{done} / {total_groups}</code>\n"
                    f"🗑️ <b>ᴅᴇʟᴇᴛᴇᴅ :</b> <code>{deleted}</code>"
                )
            except Exception:
                pass

    time_taken = get_readable_time(time.time() - start_time)
    await sts.delete()
    try:
        await bot.send_message(
            message.chat.id,
            f"<b>✅ <u>ᴊᴜɴᴋ ɢʀᴏᴜᴘꜱ ᴄᴏᴍᴘʟᴇᴛᴇᴅ!</u></b>\n\n"
            f"⏱️ <b>ᴛɪᴍᴇ ᴛᴀᴋᴇɴ :</b> <code>{time_taken}</code>\n"
            f"📊 <b>ᴛᴏᴛᴀʟ ɢʀᴏᴜᴘꜱ :</b> <code>{total_groups}</code>\n"
            f"🗑️ <b>ᴅᴇʟᴇᴛᴇᴅ :</b> <code>{deleted}</code>"
        )
    except MessageTooLong:
        with open('junk.txt', 'w+') as outfile:
            outfile.write(failed)
        await message.reply_document('junk.txt', caption=f"Completed in {time_taken}.\nTotal: {total_groups}, Deleted: {deleted}")
        os.remove("junk.txt")
