import asyncio
import logging
from pyrogram import Client, filters, enums
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, Message
from info import ADMINS, SUPPORT_CHAT, OWNER_LNK, MAINTENANCE_IMAGE, MAINTENANCE_REASON
from Script import script
from database.users_chats_db import db
from utils import temp

logger = logging.getLogger(__name__)

def is_admin_user(user_id) -> bool:
    if not user_id:
        return False
    return (user_id in ADMINS) or (str(user_id) in [str(x) for x in ADMINS])

def get_status_markup():
    status_emoji = "🔴" if temp.MAINTENANCE_MODE else "🟢"
    toggle_text = "🟢 ᴛᴜʀɴ ᴏғғ ᴍᴀɪɴᴛᴇɴᴀɴᴄᴇ" if temp.MAINTENANCE_MODE else "🔴 ᴛᴜʀɴ ᴏɴ ᴍᴀɪɴᴛᴇɴᴀɴᴄᴇ"
    toggle_data = "maint_toggle_off" if temp.MAINTENANCE_MODE else "maint_toggle_on"

    buttons = [
        [InlineKeyboardButton(toggle_text, callback_data=toggle_data)],
        [
            InlineKeyboardButton("✏️ ᴄʜᴀɴɢᴇ ʀᴇᴀꜱᴏɴ", callback_data="maint_set_reason"),
            InlineKeyboardButton("🔄 ʀᴇғʀᴇꜱʜ", callback_data="maint_refresh")
        ],
        [InlineKeyboardButton("❌ ᴄʟᴏꜱᴇ", callback_data="maint_close")]
    ]
    return InlineKeyboardMarkup(buttons)


# ==========================================
# Group -1: Intercept Updates During Maintenance
# ==========================================

@Client.on_message(group=-1)
async def maintenance_message_interceptor(bot: Client, message: Message):
    if not temp.MAINTENANCE_MODE:
        return

    # Check if user is an admin
    user_id = message.from_user.id if message.from_user else (message.sender_chat.id if message.sender_chat else None)
    if is_admin_user(user_id):
        return  # Allow admin to pass through to normal handlers

    reason = temp.MAINTENANCE_REASON or MAINTENANCE_REASON

    # Private Chat handling
    if message.chat.type == enums.ChatType.PRIVATE:
        user_name = message.from_user.mention if message.from_user else "User"
        buttons = []
        if SUPPORT_CHAT:
            buttons.append([InlineKeyboardButton("💬 ꜱᴜᴘᴘᴏʀᴛ ɢʀᴏᴜᴘ", url=SUPPORT_CHAT)])
        if OWNER_LNK:
            buttons.append([InlineKeyboardButton("👨‍💻 ᴄᴏɴᴛᴀᴄᴛ ᴏᴡɴᴇʀ", url=OWNER_LNK)])
        reply_markup = InlineKeyboardMarkup(buttons) if buttons else None

        try:
            if MAINTENANCE_IMAGE:
                await message.reply_photo(
                    photo=MAINTENANCE_IMAGE,
                    caption=script.MAINTENANCE_TXT.format(user_name, reason),
                    reply_markup=reply_markup
                )
            else:
                await message.reply_text(
                    text=script.MAINTENANCE_TXT.format(user_name, reason),
                    reply_markup=reply_markup
                )
        except Exception as e:
            logger.error(f"Error in maintenance notice: {e}")
            await message.reply_text(
                f"<b>⚠️ ʙᴏᴛ ɪꜱ ᴄᴜʀʀᴇɴᴛʟʏ ᴜɴᴅᴇʀ ᴍᴀɪɴᴛᴇɴᴀɴᴄᴇ!</b>\n\n<blockquote><code>{reason}</code></blockquote>\n<i>ᴘʟᴇᴀꜱᴇ ᴛʀʏ ᴀɢᴀɪɴ ʟᴀᴛᴇʀ.</i>"
            )

        message.stop_propagation()
        return

    # Group Chat handling
    if message.chat.type in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
        # Only notify if it's a command to prevent spamming regular chats
        if message.text and message.text.startswith("/"):
            try:
                alert = await message.reply_text(
                    f"<b>⚠️ ʙᴏᴛ ɪꜱ ᴄᴜʀʀᴇɴᴛʟʏ ᴜɴᴅᴇʀ ᴍᴀɪɴᴛᴇɴᴀɴᴄᴇ!</b>\n\n"
                    f"<blockquote><code>{reason}</code></blockquote>\n"
                    f"<i>ᴘʟᴇᴀꜱᴇ ᴛʀʏ ᴀɢᴀɪɴ ʟᴀᴛᴇʀ.</i>"
                )
                await asyncio.sleep(20)
                await alert.delete()
            except Exception:
                pass
        # Stop propagation so auto-filter / queries don't run in DB
        message.stop_propagation()


@Client.on_callback_query(group=-1)
async def maintenance_callback_interceptor(bot: Client, query: CallbackQuery):
    # Allow maintenance panel callbacks to pass
    if query.data and query.data.startswith("maint_"):
        return

    if not temp.MAINTENANCE_MODE:
        return

    user_id = query.from_user.id if query.from_user else None
    if is_admin_user(user_id):
        return  # Allow admin to use buttons

    reason = temp.MAINTENANCE_REASON or MAINTENANCE_REASON
    await query.answer(f"⚠️ Bot is under maintenance!\n\nReason: {reason}", show_alert=True)
    query.stop_propagation()


# ==========================================
# Admin Maintenance Commands & Controls
# ==========================================

@Client.on_message(filters.command(["maintenance", "maint"]))
async def maintenance_command(bot: Client, message: Message):
    user_id = message.from_user.id if message.from_user else None
    if not is_admin_user(user_id):
        return

    bot_id = bot.me.id if bot.me else (temp.ME or (await bot.get_me()).id)
    cmd_parts = message.text.split(maxsplit=2)

    if len(cmd_parts) > 1:
        action = cmd_parts[1].lower()

        if action in ["on", "enable", "true", "1"]:
            reason = cmd_parts[2].strip() if len(cmd_parts) > 2 else (temp.MAINTENANCE_REASON or MAINTENANCE_REASON)
            temp.MAINTENANCE_MODE = True
            temp.MAINTENANCE_REASON = reason
            await db.update_maintenance_mode(bot_id, True, reason)
            return await message.reply_text(
                f"<b>🔴 <u>ᴍᴀɪɴᴛᴇɴᴀɴᴄᴇ ᴍᴏᴅᴇ ᴇɴᴀʙʟᴇᴅ</u></b>\n\n"
                f"<b>📝 ʀᴇᴀꜱᴏɴ :</b> <code>{reason}</code>\n\n"
                f"<i>ɴᴏʀᴍᴀʟ ᴜꜱᴇʀꜱ ᴡɪʟʟ ɴᴏᴡ ʙᴇ ʙʟᴏᴄᴋᴇᴅ ᴡɪᴛʜ ᴛʜᴇ ᴍᴀɪɴᴛᴇɴᴀɴᴄᴇ ɴᴏᴛɪᴄᴇ. ᴀᴅᴍɪɴꜱ ᴄᴀɴ ꜱᴛɪʟʟ ᴜꜱᴇ ᴛʜᴇ ʙᴏᴛ ɴᴏʀᴍᴀʟʟʏ.</i>",
                reply_markup=get_status_markup()
            )

        elif action in ["off", "disable", "false", "0"]:
            temp.MAINTENANCE_MODE = False
            await db.update_maintenance_mode(bot_id, False)
            return await message.reply_text(
                "<b>🟢 <u>ᴍᴀɪɴᴛᴇɴᴀɴᴄᴇ ᴍᴏᴅᴇ ᴅɪꜱᴀʙʟᴇᴅ</u></b>\n\n"
                "<i>ʙᴏᴛ ɪꜱ ɴᴏᴡ ʟɪᴠᴇ ᴀɴᴅ ᴀᴄᴄᴇꜱꜱɪʙʟᴇ ᴛᴏ ᴀʟʟ ᴜꜱᴇʀꜱ! 🎉</i>",
                reply_markup=get_status_markup()
            )

        elif action == "setmsg":
            if len(cmd_parts) < 3:
                return await message.reply_text("<b>⚠️ ᴜꜱᴀɢᴇ :</b> <code>/maintenance setmsg [your custom reason]</code>")
            new_reason = cmd_parts[2].strip()
            temp.MAINTENANCE_REASON = new_reason
            await db.update_maintenance_mode(bot_id, temp.MAINTENANCE_MODE, new_reason)
            return await message.reply_text(
                f"<b>✅ <u>ᴍᴀɪɴᴛᴇɴᴀɴᴄᴇ ʀᴇᴀꜱᴏɴ ᴜᴘᴅᴀᴛᴇᴅ</u></b>\n\n"
                f"<b>📝 ɴᴇᴡ ʀᴇᴀꜱᴏɴ :</b> <code>{new_reason}</code>",
                reply_markup=get_status_markup()
            )

        elif action != "status":
            return await message.reply_text(
                "<b>⚠️ ɪɴᴠᴀʟɪᴅ ᴏᴘᴛɪᴏɴ!</b>\n\n"
                "<b>ᴜꜱᴀɢᴇ :</b>\n"
                "• <code>/maintenance on [optional reason]</code>\n"
                "• <code>/maintenance off</code>\n"
                "• <code>/maintenance setmsg [reason]</code>\n"
                "• <code>/maintenance status</code>"
            )

    # Show dashboard panel
    status_text = "🔴 <b>ᴇɴᴀʙʟᴇᴅ (ᴜɴᴅᴇʀ ᴍᴀɪɴᴛᴇɴᴀɴᴄᴇ)</b>" if temp.MAINTENANCE_MODE else "🟢 <b>ᴅɪꜱᴀʙʟᴇᴅ (ʟɪᴠᴇ)</b>"
    reason = temp.MAINTENANCE_REASON or MAINTENANCE_REASON

    await message.reply_text(
        text=script.MAINTENANCE_ADMIN_TXT.format(status_text, reason),
        reply_markup=get_status_markup()
    )


@Client.on_callback_query(filters.regex(r"^maint_"))
async def maintenance_callback_handler(bot: Client, query: CallbackQuery):
    user_id = query.from_user.id if query.from_user else None
    if not is_admin_user(user_id):
        return await query.answer("❌ You are not authorized to use this command!", show_alert=True)

    bot_id = bot.me.id if bot.me else (temp.ME or (await bot.get_me()).id)
    data = query.data

    if data == "maint_toggle_on":
        temp.MAINTENANCE_MODE = True
        await db.update_maintenance_mode(bot_id, True, temp.MAINTENANCE_REASON)
        await query.answer("🔴 Maintenance Mode Turned ON!", show_alert=True)

    elif data == "maint_toggle_off":
        temp.MAINTENANCE_MODE = False
        await db.update_maintenance_mode(bot_id, False)
        await query.answer("🟢 Maintenance Mode Turned OFF! Bot is Live.", show_alert=True)

    elif data == "maint_refresh":
        await query.answer("🔄 Refreshed!")

    elif data == "maint_close":
        await query.message.delete()
        return

    elif data == "maint_set_reason":
        await query.answer()
        prompt_msg = await query.message.reply_text(
            "<b>✏️ ᴘʟᴇᴀꜱᴇ ꜱᴇɴᴅ ᴛʜᴇ ɴᴇᴡ ᴍᴀɪɴᴛᴇɴᴀɴᴄᴇ ʀᴇᴀꜱᴏɴ :</b>\n\n"
            "<i>(ꜱᴇɴᴅ <code>/cancel</code> ᴛᴏ ᴀʙᴏʀᴛ)</i>"
        )
        try:
            user_msg = await bot.listen(chat_id=query.message.chat.id, user_id=user_id, timeout=120)
            if user_msg.text:
                if user_msg.text.strip().lower() == "/cancel":
                    await user_msg.delete()
                    await prompt_msg.delete()
                    return await query.message.reply_text("❌ <i>Reason update cancelled.</i>")

                new_reason = user_msg.text.strip()
                temp.MAINTENANCE_REASON = new_reason
                await db.update_maintenance_mode(bot_id, temp.MAINTENANCE_MODE, new_reason)
                await prompt_msg.delete()
                await query.message.reply_text(
                    f"<b>✅ <u>ᴍᴀɪɴᴛᴇɴᴀɴᴄᴇ ʀᴇᴀꜱᴏɴ ᴜᴘᴅᴀᴛᴇᴅ</u></b>\n\n"
                    f"<b>📝 ɴᴇᴡ ʀᴇᴀꜱᴏɴ :</b> <code>{new_reason}</code>"
                )
        except asyncio.TimeoutError:
            await prompt_msg.delete()
            return await query.message.reply_text("⏳ <i>Timed out waiting for new reason.</i>")
        except Exception as e:
            logger.error(f"Error updating maintenance reason via listen: {e}")
            await prompt_msg.delete()
            return await query.message.reply_text(f"⚠️ Error: {e}")

    # Re-render status panel
    status_text = "🔴 <b>ᴇɴᴀʙʟᴇᴅ (ᴜɴᴅᴇʀ ᴍᴀɪɴᴛᴇɴᴀɴᴄᴇ)</b>" if temp.MAINTENANCE_MODE else "🟢 <b>ᴅɪꜱᴀʙʟᴇᴅ (ʟɪᴠᴇ)</b>"
    reason = temp.MAINTENANCE_REASON or MAINTENANCE_REASON

    try:
        await query.message.edit_text(
            text=script.MAINTENANCE_ADMIN_TXT.format(status_text, reason),
            reply_markup=get_status_markup()
        )
    except Exception:
        pass
