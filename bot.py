import json
import os
import telebot
from telebot import types

# ================= CONFIGURATION =================
API_TOKEN = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
ADMIN_ID = int(os.getenv("ADMIN_ID", "123456789"))  # Replace with your numeric Telegram ID
CHANNEL_ID = os.getenv("CHANNEL_ID", "@your_channel_username")  # Replace with target @channel or -100... ID
SUBSCRIBERS_FILE = "subscribers.json"
# =================================================

bot = telebot.TeleBot(API_TOKEN)

# Pending submissions keyed by admin review message_id
pending_ads = {}


def load_subscribers() -> set:
    if os.path.exists(SUBSCRIBERS_FILE):
        try:
            with open(SUBSCRIBERS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return set(int(x) for x in data)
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


def main_menu_keyboard() -> types.ReplyKeyboardMarkup:
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(
        types.KeyboardButton("📢 Post Game / Casino Ad"),
        types.KeyboardButton("💰 Ad Packages"),
        types.KeyboardButton("📌 Rules"),
        types.KeyboardButton("📞 Support"),
    )
    return markup


def send_main_menu(chat_id: int, user_id: int) -> None:
    subscribers.add(user_id)
    save_subscribers(subscribers)

    welcome_text = (
        "🎰 *Welcome to All GAME Ads Bot!*\n\n"
        "Manage and submit *Game* and *Casino* promotional campaigns for review, "
        "check package options, and get instant approval updates.\n\n"
        "Choose an option below to begin:"
    )
    bot.send_message(chat_id, welcome_text, parse_mode="Markdown", reply_markup=main_menu_keyboard())


@bot.message_handler(commands=["start"])
def handle_start(message):
    send_main_menu(message.chat.id, message.from_user.id)


@bot.message_handler(commands=["pricing"])
@bot.message_handler(func=lambda m: m.text == "💰 Ad Packages")
def handle_pricing(message):
    text = (
        "💎 *All GAME — Game & Casino Ad Packages*\n\n"
        "• *Game Promo Post:* 24h in channel\n"
        "• *Casino Spotlight Post:* Priority slot + 24h pinned\n"
        "• *Bot Subscriber Broadcast:* Direct message to active bot users\n\n"
        "Tap *📢 Post Game / Casino Ad* or run `/postad` to submit your ad for admin approval."
    )
    bot.send_message(message.chat.id, text, parse_mode="Markdown", reply_markup=main_menu_keyboard())


@bot.message_handler(func=lambda m: m.text == "📌 Rules")
def handle_rules(message):
    text = (
        "📌 *Submission Guidelines*\n\n"
        "1. Select whether your ad is for *Game* or *Casino*.\n"
        "2. Send clean text, links, or a photo with caption.\n"
        "3. Every submission is reviewed by admin before going live."
    )
    bot.send_message(message.chat.id, text, parse_mode="Markdown", reply_markup=main_menu_keyboard())


@bot.message_handler(func=lambda m: m.text == "📞 Support")
def handle_support(message):
    bot.send_message(
        message.chat.id,
        "📩 Need help with an ad or campaign? Contact admin directly: `@YourAdminUsername`",
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard(),
    )


@bot.message_handler(commands=["postad"])
@bot.message_handler(func=lambda m: m.text == "📢 Post Game / Casino Ad")
def handle_post_ad(message):
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("🎮 Game Ad", callback_data="cat_Game"),
        types.InlineKeyboardButton("🎰 Casino Ad", callback_data="cat_Casino"),
    )
    bot.send_message(
        message.chat.id,
        "Select the ad option you want to submit:",
        reply_markup=markup,
    )


def receive_ad_creative(message, category: str):
    user = message.from_user
    username_display = f"@{user.username}" if user.username else "No username"

    header = (
        f"🔔 *New {category} Ad Pending Approval*\n"
        f"• *Option:* {category}\n"
        f"• *From:* {username_display} (`{user.id}`)"
    )

    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("✅ Approve", callback_data=f"approve_{user.id}_{message.message_id}_{category}"),
        types.InlineKeyboardButton("❌ Reject", callback_data=f"reject_{user.id}_{message.message_id}_{category}"),
    )

    try:
        bot.send_message(ADMIN_ID, header, parse_mode="Markdown")
        bot.copy_message(ADMIN_ID, message.chat.id, message.message_id, reply_markup=markup)
        bot.send_message(
            message.chat.id,
            f"✅ Your *{category}* ad has been sent for admin approval. We will notify you once reviewed.",
            parse_mode="Markdown",
            reply_markup=main_menu_keyboard(),
        )
    except Exception as e:
        print(f"Error forwarding ad to admin: {e}")
        bot.send_message(
            message.chat.id,
            "⚠️ Could not forward your submission right now. Please try again.",
            reply_markup=main_menu_keyboard(),
        )


@bot.callback_query_handler(func=lambda call: call.data.startswith("cat_"))
def handle_category_choice(call):
    category = call.data.split("_", 1)[1]
    bot.answer_callback_query(call.id, f"Selected: {category}")
    prompt = bot.send_message(
        call.message.chat.id,
        f"✍️ Send your *{category}* ad message or photo + caption now:",
        parse_mode="Markdown",
    )
    bot.register_next_step_handler(prompt, receive_ad_creative, category)


@bot.callback_query_handler(func=lambda call: call.data.startswith(("approve_", "reject_")))
def handle_review_decision(call):
    if call.from_user.id != ADMIN_ID:
        bot.answer_callback_query(call.id, "Admin only.", show_alert=True)
        return

    parts = call.data.split("_")
    action = parts[0]
    target_user_id = int(parts[1])
    source_msg_id = int(parts[2])
    category = parts[3] if len(parts) > 3 else "Ad"

    if action == "approve":
        try:
            bot.copy_message(CHANNEL_ID, target_user_id, source_msg_id)
            bot.send_message(
                target_user_id,
                f"🎉 Your *{category}* ad has been *approved* and published!",
                parse_mode="Markdown",
            )
            bot.answer_callback_query(call.id, "Approved & Posted")
            try:
                bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=None)
            except Exception:
                pass
            bot.send_message(call.message.chat.id, f"✅ Approved and posted *{category}* ad to `{CHANNEL_ID}`.", parse_mode="Markdown")
        except Exception as e:
            bot.answer_callback_query(call.id, "Publish failed", show_alert=True)
            bot.send_message(call.message.chat.id, f"⚠️ Failed to post to channel `{CHANNEL_ID}`: `{e}`", parse_mode="Markdown")

    elif action == "reject":
        try:
            bot.send_message(
                target_user_id,
                f"❌ Your *{category}* ad was *not approved*. Please adjust your creative or contact support and try again.",
                parse_mode="Markdown",
            )
        except Exception:
            pass
        bot.answer_callback_query(call.id, "Rejected")
        try:
            bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=None)
        except Exception:
            pass
        bot.send_message(call.message.chat.id, f"❌ Rejected *{category}* ad from user `{target_user_id}`.", parse_mode="Markdown")


@bot.message_handler(commands=["stats"])
def handle_stats(message):
    if message.from_user.id != ADMIN_ID:
        return
    bot.reply_to(message, f"📊 Active bot subscribers: *{len(subscribers)}*", parse_mode="Markdown")


@bot.message_handler(commands=["broadcast"])
def handle_broadcast(message):
    if message.from_user.id != ADMIN_ID:
        return

    payload = message.text.partition(" ")[2].strip()
    if not payload:
        bot.reply_to(message, "Usage: `/broadcast Your announcement here`", parse_mode="Markdown")
        return

    sent = 0
    for uid in list(subscribers):
        try:
            bot.send_message(uid, payload, parse_mode="Markdown")
            sent += 1
        except Exception:
            pass

    bot.reply_to(message, f"📣 Broadcast delivered to *{sent}* users.", parse_mode="Markdown")


if __name__ == "__main__":
    print("All GAME Ads Bot is starting...")
    bot.infinity_polling(skip_pending=True, timeout=20, long_polling_timeout=20)
