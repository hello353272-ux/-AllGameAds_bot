import json
import os
import telebot
from telebot import types

# ================= CONFIGURATION =================
API_TOKEN = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
ADMIN_ID = int(os.getenv("ADMIN_ID", "123456789"))
CHANNEL_ID = os.getenv("CHANNEL_ID", "@your_channel_username")
SUBSCRIBERS_FILE = "subscribers.json"
# =================================================

bot = telebot.TeleBot(API_TOKEN)


def load_subscribers() -> set:
    if os.path.exists(SUBSCRIBERS_FILE):
        try:
            with open(SUBSCRIBERS_FILE, "r", encoding="utf-8") as f:
                return set(int(x) for x in json.load(f))
        except Exception:
            return set()
    return set()


def save_subscribers(subs: set) -> None:
    try:
        with open(SUBSCRIBERS_FILE, "w", encoding="utf-8") as f:
            json.dump(sorted(list(subs)), f)
    except Exception as e:
        print(f"Failed to save subscribers: {e}")


subscribers = load_subscribers()


def main_menu() -> types.ReplyKeyboardMarkup:
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(
        types.KeyboardButton("📢 Submit Ad"),
        types.KeyboardButton("📦 Ad Packages"),
        types.KeyboardButton("📋 Guidelines"),
        types.KeyboardButton("💬 Support"),
    )
    return markup


def send_home(chat_id: int, user_id: int) -> None:
    subscribers.add(user_id)
    save_subscribers(subscribers)

    text = (
        "All GAME Ad Manager\n\n"
        "Use this bot to browse ad packages, review guidelines, "
        "and submit promotional posts for admin approval.\n\n"
        "Select an option below:"
    )
    bot.send_message(chat_id, text, reply_markup=main_menu())


@bot.message_handler(commands=["start"])
def on_start(message):
    send_home(message.chat.id, message.from_user.id)


@bot.message_handler(commands=["packages"])
@bot.message_handler(func=lambda m: m.text == "📦 Ad Packages")
def on_packages(message):
    text = (
        "All GAME Ad Packages\n\n"
        "- Standard Channel Post: 24-hour placement\n"
        "- Featured Placement: Priority slot + 24-hour pin\n"
        "- Subscriber Update: Direct message to active bot users\n\n"
        "Tap Submit Ad or send /submit to send your post for review."
    )
    bot.send_message(message.chat.id, text, reply_markup=main_menu())


@bot.message_handler(func=lambda m: m.text == "📋 Guidelines")
def on_guidelines(message):
    text = (
        "Submission Guidelines\n\n"
        "1. Send clear text, a valid link, or a photo with caption.\n"
        "2. All submissions are reviewed by an admin before publishing.\n"
        "3. You will receive a direct status update after review."
    )
    bot.send_message(message.chat.id, text, reply_markup=main_menu())


@bot.message_handler(func=lambda m: m.text == "💬 Support")
def on_support(message):
    bot.send_message(
        message.chat.id,
        "For ad questions or package details, message @YourAdminUsername.",
        reply_markup=main_menu(),
    )


@bot.message_handler(commands=["submit"])
@bot.message_handler(func=lambda m: m.text == "📢 Submit Ad")
def on_submit_prompt(message):
    prompt = bot.send_message(
        message.chat.id,
        "Send your promotional text or a photo with caption now:",
        reply_markup=main_menu(),
    )
    bot.register_next_step_handler(prompt, process_submission)


def process_submission(message):
    user = message.from_user
    handle = f"@{user.username}" if user.username else "No username"

    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("Approve", callback_data=f"approve_{user.id}_{message.message_id}"),
        types.InlineKeyboardButton("Reject", callback_data=f"reject_{user.id}_{message.message_id}"),
    )

    try:
        bot.send_message(ADMIN_ID, f"New ad submission from {handle} (ID: {user.id})")
        bot.copy_message(ADMIN_ID, message.chat.id, message.message_id, reply_markup=markup)
        bot.send_message(
            message.chat.id,
            "Your submission has been sent for admin review. You will be notified once a decision is made.",
            reply_markup=main_menu(),
        )
    except Exception as e:
        print(f"Admin forward error: {e}")
        bot.send_message(
            message.chat.id,
            "Unable to submit right now. Please try again in a moment.",
            reply_markup=main_menu(),
        )


@bot.callback_query_handler(func=lambda call: call.data.startswith(("approve_", "reject_")))
def on_admin_callback(call):
    if call.from_user.id != ADMIN_ID:
        bot.answer_callback_query(call.id, "Admin only.", show_alert=True)
        return

    parts = call.data.split("_")
    action = parts[0]
    target_user_id = int(parts[1])
    msg_id = int(parts[2])

    if action == "approve":
        try:
            bot.copy_message(CHANNEL_ID, target_user_id, msg_id)
            bot.send_message(target_user_id, "Your ad submission was approved and published.")
            bot.answer_callback_query(call.id, "Approved")
            try:
                bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=None)
            except Exception:
                pass
            bot.send_message(call.message.chat.id, "Approved and posted to channel.")
        except Exception as e:
            bot.answer_callback_query(call.id, "Error posting", show_alert=True)
            bot.send_message(call.message.chat.id, f"Channel post failed: {e}")

    elif action == "reject":
        try:
            bot.send_message(target_user_id, "Your ad submission was not approved. Please review the guidelines and try again.")
        except Exception:
            pass
        bot.answer_callback_query(call.id, "Rejected")
        try:
            bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=None)
        except Exception:
            pass
        bot.send_message(call.message.chat.id, "Rejected submission.")


@bot.message_handler(commands=["stats"])
def on_stats(message):
    if message.from_user.id != ADMIN_ID:
        return
    bot.reply_to(message, f"Active bot users: {len(subscribers)}")


@bot.message_handler(commands=["broadcast"])
def on_broadcast(message):
    if message.from_user.id != ADMIN_ID:
        return

    content = message.text.partition(" ")[2].strip()
    if not content:
        bot.reply_to(message, "Usage: /broadcast Your message here")
        return

    delivered = 0
    for uid in list(subscribers):
        try:
            bot.send_message(uid, content)
            delivered += 1
        except Exception:
            pass

    bot.reply_to(message, f"Sent to {delivered} users.")


if __name__ == "__main__":
    print("All GAME bot running...")
    bot.infinity_polling(skip_pending=True, timeout=20, long_polling_timeout=20)
