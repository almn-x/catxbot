import asyncio
from telethon.errors import FloodWaitError
from userbot import catub
from ..core.managers import edit_delete

plugin_category = "fun"


@catub.cat_cmd(
    pattern=r"t(d)?(\d+)(?:\s|$)([\s\S]*)",
    command=("t", plugin_category),
    info={
        "header": "Repeat or flash messages a specific number of times.",
        "description": (
            "Sends a message or replied media/text multiple times. "
            "Use 'td' to send and immediately delete each message."
        ),
        "usage": [
            "{tr}t<count> <text> (or reply to a message)",
            "{tr}td<count> <text> (or reply to a message)",
        ],
        "examples": [
            "{tr}t10 Hello",
            "{tr}td5 Heyy",
        ],
    },
)
async def repeat_and_delete(event):
    "Repeat or send-and-delete messages."
    delete_mode = bool(event.pattern_match.group(1))
    count = int(event.pattern_match.group(2))
    text = event.pattern_match.group(3).strip()
    reply_msg = await event.get_reply_message()

    if count <= 0:
        return await edit_delete(event, "`Count must be greater than 0.`")

    if not text and not reply_msg:
        return await edit_delete(
            event, "`Provide some text or reply to a message!`"
        )

    # Delete the original command message
    await event.delete()

    for _ in range(count):
        try:
            if text:
                sent_msg = await event.client.send_message(event.chat_id, text)
            elif reply_msg:
                sent_msg = await event.client.send_message(
                    event.chat_id, reply_msg
                )

            if delete_mode:
                await asyncio.sleep(0.3)
                await sent_msg.delete()
            else:
                await asyncio.sleep(0.2)

        except FloodWaitError as e:
            await asyncio.sleep(e.seconds)
        except Exception:
            break
