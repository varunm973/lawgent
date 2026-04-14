# Telegram Bot Commands - LawGent CaseGuardian

## Available Commands

### Basic Commands

**`/start`** - Initialize the bot and link your account
- Links your Telegram account with your LawGent account
- Required before using other commands
- Usage: `/start`

**`/help`** - Display all available commands
- Shows a list of all bot commands with descriptions
- Usage: `/help`

---

### Case Management

**`/cases`** - List all your active cases
- Shows a summary of all your cases
- Includes case numbers and titles
- Usage: `/cases`

**`/addcase`** - Add a new case
- Interactive wizard to create a new case
- Prompts for case details (title, case number, parties, etc.)
- Usage: `/addcase`

**`/status <case_id>`** - Get detailed case status
- Shows full information about a specific case
- Includes parties, court, dates, and current status
- Usage: `/status 92f161c6-b71a-4b7e-8659-eb5db109d90e`

---

### Deadline Management

**`/deadlines`** - View all upcoming deadlines
- Shows all deadlines across all your cases
- Sorted by date with urgency indicators
- Usage: `/deadlines`

**`/today`** - View deadlines due today
- Shows only deadlines for the current date
- Includes overdue deadlines if any
- Usage: `/today`

**`/week`** - View this week's deadlines
- Shows deadlines for the next 7 days
- Helps in weekly planning
- Usage: `/week`

**`/adddeadline`** - Add a new deadline
- Interactive wizard to create a deadline
- Prompts for case selection, deadline type, date, and description
- Usage: `/adddeadline`

---

### Notifications

The bot automatically sends notifications for:
- **Urgent Deadlines**: Deadlines expiring within 24 hours
- **Upcoming Hearings**: 3 days before hearing dates
- **Critical Dates**: Important case milestones

Notification messages include:
- ⚠️ Urgency level (1-5 scale)
- 📅 Deadline/hearing date and time
- 📝 Description and type
- 🔗 Direct link to case details

---

## Setup Instructions

### 1. Get Your Chat ID
1. Send any message to the bot `@nothingtraderbot`
2. Visit: `http://localhost:8000/api/v1/caseguardian/telegram/updates`
3. Find your `chat_id` in the response
4. Save it for configuration

### 2. Link Your Account
1. Send `/start` to the bot
2. The bot will guide you through account linking
3. You may need to provide your email or auth token

### 3. Test Notifications
1. Add a deadline with `/adddeadline`
2. Set the date to tomorrow
3. You should receive a notification

---

## API Integration

### Send Custom Notifications

**Endpoint**: `POST /api/v1/caseguardian/send-telegram`

```bash
curl -X POST http://localhost:8000/api/v1/caseguardian/send-telegram \
  -H "Content-Type: application/json" \
  -d '{
    "chat_id": "1565162885",
    "message": "Your custom message here"
  }'
```

### Send Deadline Notifications

**Endpoint**: `POST /api/v1/caseguardian/send-deadline-telegram`

```bash
curl -X POST http://localhost:8000/api/v1/caseguardian/send-deadline-telegram \
  -H "Content-Type: application/json" \
  -d '{
    "chat_id": "1565162885",
    "deadline": {
      "title": "File Reply",
      "deadline_date": "2026-01-10T10:00:00",
      "case_title": "Smith vs Jones",
      "deadline_type": "filing",
      "urgency_level": 4
    }
  }'
```

---

## Configuration

### Environment Variables

Add these to your `.env` file:

```env
# Telegram Bot Configuration
TELEGRAM_BOT_TOKEN=6860075758:AAHqAxuj3Ww4ZezcRfFt2hqpWA6a6b62Y_U
TELEGRAM_BOT_USERNAME=@nothingtraderbot
TELEGRAM_CHAT_ID=1565162885  # Your personal chat ID

# Notification Settings
TELEGRAM_ENABLE_NOTIFICATIONS=true
TELEGRAM_NOTIFY_HOURS_BEFORE=24  # Notify 24 hours before deadlines
```

### Testing Configuration

Test your bot configuration:

```bash
curl http://localhost:8000/api/v1/caseguardian/telegram/bot-info
```

Expected response:
```json
{
  "bot_username": "@nothingtraderbot",
  "bot_id": 6860075758,
  "is_bot": true,
  "first_name": "YourBotName",
  "can_receive_messages": true
}
```

---

## Troubleshooting

### Bot Not Responding
1. Check bot token is correct in `.env`
2. Verify bot is not blocked by Telegram
3. Check server logs for errors
4. Try `/start` command again

### Not Receiving Notifications
1. Ensure chat ID is correct
2. Check if notifications are enabled
3. Verify bot has permission to send messages
4. Test with manual API call

### Commands Not Working
1. Send `/help` to see available commands
2. Restart the bot with `/start`
3. Check for typos in command syntax
4. Verify you're using correct chat with bot

---

## Support

For issues or questions:
- Check server logs: `d:\lawgent\backend\logs\`
- API documentation: `http://localhost:8000/docs`
- Telegram Bot API docs: https://core.telegram.org/bots/api

---

**Bot Details**:
- Bot Token: `6860075758:AAHqAxuj3Ww4ZezcRfFt2hqpWA6a6b62Y_U`
- Username: `@nothingtraderbot`
- Test Chat ID: `1565162885`
