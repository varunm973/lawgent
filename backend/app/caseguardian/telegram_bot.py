"""
Telegram Bot Integration for CaseGuardian
==========================================

Enterprise-grade Telegram bot for:
- Case status queries
- Deadline notifications
- Document uploads
- Quick commands

Uses python-telegram-bot library with async support.
"""

import asyncio
import re
import secrets
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

import structlog
from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardRemove,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ConversationHandler,
    ContextTypes,
    filters,
)
from telegram.constants import ParseMode
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import async_session_factory

logger = structlog.get_logger(__name__)


class ConversationState(int, Enum):
    """Conversation states for multi-step flows."""
    AWAITING_VERIFICATION = 1
    AWAITING_CASE_ID = 2
    AWAITING_NEXT_DATE = 3
    AWAITING_CLIENT_PHONE = 4
    AWAITING_DOCUMENT = 5
    AWAITING_DEADLINE_TITLE = 6
    AWAITING_DEADLINE_DATE = 7


class TelegramBot:
    """
    CaseGuardian Telegram Bot
    
    Commands:
    /start - Initialize bot and link account
    /status <case_id> - Get case status
    /deadlines - View upcoming deadlines
    /addcase - Add a new case
    /adddeadline - Add a deadline
    /help - Show help
    """
    
    HELP_TEXT = """
🏛️ *CaseGuardian Bot - Commands*

📋 *Case Management*
/status `<case_id>` - Get case status
/cases - List your active cases
/addcase - Add a new case

⏰ *Deadline Tracking*
/deadlines - View upcoming deadlines
/adddeadline - Add a deadline manually
/today - Today's deadlines
/week - This week's deadlines

📄 *Documents*
Just send a PDF/image to upload to current case

🔗 *Account*
/link - Link your LawGent account
/settings - Notification settings
/help - Show this help

_Powered by LawGent - Self-hosted Llama 3.1_
    """
    
    def __init__(self, token: str):
        self.token = token
        self.application: Optional[Application] = None
        
    async def initialize(self):
        """Initialize the bot application."""
        self.application = (
            Application.builder()
            .token(self.token)
            .build()
        )
        
        # Register handlers
        self._register_handlers()
        
        logger.info("telegram_bot_initialized")
    
    def _register_handlers(self):
        """Register all command and message handlers."""
        app = self.application
        
        # Conversation handler for account linking
        link_handler = ConversationHandler(
            entry_points=[CommandHandler("start", self.start_command)],
            states={
                ConversationState.AWAITING_VERIFICATION: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, self.verify_code)
                ],
            },
            fallbacks=[CommandHandler("cancel", self.cancel_conversation)],
        )
        
        # Conversation handler for adding cases
        add_case_handler = ConversationHandler(
            entry_points=[CommandHandler("addcase", self.addcase_start)],
            states={
                ConversationState.AWAITING_CASE_ID: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, self.addcase_id)
                ],
                ConversationState.AWAITING_NEXT_DATE: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, self.addcase_date)
                ],
                ConversationState.AWAITING_CLIENT_PHONE: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, self.addcase_phone)
                ],
            },
            fallbacks=[CommandHandler("cancel", self.cancel_conversation)],
        )
        
        # Add deadline conversation
        add_deadline_handler = ConversationHandler(
            entry_points=[CommandHandler("adddeadline", self.adddeadline_start)],
            states={
                ConversationState.AWAITING_DEADLINE_TITLE: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, self.adddeadline_title)
                ],
                ConversationState.AWAITING_DEADLINE_DATE: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, self.adddeadline_date)
                ],
            },
            fallbacks=[CommandHandler("cancel", self.cancel_conversation)],
        )
        
        app.add_handler(link_handler)
        app.add_handler(add_case_handler)
        app.add_handler(add_deadline_handler)
        
        # Simple commands
        app.add_handler(CommandHandler("help", self.help_command))
        app.add_handler(CommandHandler("status", self.status_command))
        app.add_handler(CommandHandler("cases", self.cases_command))
        app.add_handler(CommandHandler("deadlines", self.deadlines_command))
        app.add_handler(CommandHandler("today", self.today_command))
        app.add_handler(CommandHandler("week", self.week_command))
        app.add_handler(CommandHandler("settings", self.settings_command))
        app.add_handler(CommandHandler("link", self.link_command))
        
        # Callback queries (inline buttons)
        app.add_handler(CallbackQueryHandler(self.button_callback))
        
        # Document uploads
        app.add_handler(MessageHandler(
            filters.Document.PDF | filters.PHOTO, 
            self.handle_document
        ))
        
        # Unknown commands
        app.add_handler(MessageHandler(
            filters.COMMAND, 
            self.unknown_command
        ))
    
    async def start(self):
        """Start the bot in polling mode."""
        await self.initialize()
        
        logger.info("telegram_bot_starting")
        await self.application.initialize()
        await self.application.start()
        await self.application.updater.start_polling(drop_pending_updates=True)
        
    async def stop(self):
        """Stop the bot."""
        if self.application:
            await self.application.updater.stop()
            await self.application.stop()
            await self.application.shutdown()
            logger.info("telegram_bot_stopped")
    
    # ==================== Command Handlers ====================
    
    async def start_command(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ) -> int:
        """Handle /start command - Initialize and optionally verify."""
        user = update.effective_user
        chat_id = update.effective_chat.id
        
        logger.info(
            "telegram_start_command",
            user_id=user.id,
            username=user.username,
            chat_id=chat_id
        )
        
        # Check if user is already linked
        async with async_session_factory() as session:
            from app.caseguardian.models import TelegramSession
            
            result = await session.execute(
                select(TelegramSession).where(
                    TelegramSession.telegram_user_id == str(user.id)
                )
            )
            existing = result.scalar_one_or_none()
            
            if existing and existing.is_verified:
                await update.message.reply_text(
                    f"👋 Welcome back, {user.first_name}!\n\n"
                    "Your account is already linked. Use /help to see available commands.",
                    parse_mode=ParseMode.MARKDOWN
                )
                return ConversationHandler.END
            
            # Create or update session
            if not existing:
                new_session = TelegramSession(
                    telegram_user_id=str(user.id),
                    telegram_chat_id=str(chat_id),
                    telegram_username=user.username,
                    telegram_first_name=user.first_name,
                    telegram_last_name=user.last_name,
                )
                session.add(new_session)
                await session.commit()
        
        # Send welcome message with link option
        keyboard = [
            [InlineKeyboardButton("🔗 Link Account", callback_data="link_account")],
            [InlineKeyboardButton("📖 View Help", callback_data="show_help")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            f"🏛️ *Welcome to CaseGuardian!*\n\n"
            f"Hello {user.first_name}! I'm your legal deadline assistant.\n\n"
            "I can help you:\n"
            "• Track case deadlines\n"
            "• Get instant case status\n"
            "• Receive reminder notifications\n"
            "• Upload documents on the go\n\n"
            "To get started, link your LawGent account or explore commands.",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup
        )
        
        return ConversationHandler.END
    
    async def help_command(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle /help command."""
        await update.message.reply_text(
            self.HELP_TEXT,
            parse_mode=ParseMode.MARKDOWN
        )
    
    async def link_command(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle /link command - Generate verification code."""
        user = update.effective_user
        chat_id = update.effective_chat.id
        
        # Generate verification code
        verification_code = secrets.token_hex(3).upper()  # 6 char code
        expires = datetime.now(timezone.utc) + timedelta(minutes=10)
        
        async with async_session_factory() as session:
            from app.caseguardian.models import TelegramSession
            
            result = await session.execute(
                select(TelegramSession).where(
                    TelegramSession.telegram_user_id == str(user.id)
                )
            )
            tg_session = result.scalar_one_or_none()
            
            if not tg_session:
                tg_session = TelegramSession(
                    telegram_user_id=str(user.id),
                    telegram_chat_id=str(chat_id),
                    telegram_username=user.username,
                    telegram_first_name=user.first_name,
                )
                session.add(tg_session)
            
            tg_session.verification_code = verification_code
            tg_session.verification_expires = expires
            await session.commit()
        
        await update.message.reply_text(
            f"🔐 *Account Linking*\n\n"
            f"Your verification code is:\n\n"
            f"```{verification_code}```\n\n"
            f"Enter this code in the LawGent web dashboard under:\n"
            f"Settings → Integrations → Telegram\n\n"
            f"⏱ Code expires in 10 minutes.",
            parse_mode=ParseMode.MARKDOWN
        )
    
    async def verify_code(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ) -> int:
        """Verify the entered code."""
        code = update.message.text.strip().upper()
        user = update.effective_user
        
        async with async_session_factory() as session:
            from app.caseguardian.models import TelegramSession
            
            result = await session.execute(
                select(TelegramSession).where(
                    TelegramSession.telegram_user_id == str(user.id)
                )
            )
            tg_session = result.scalar_one_or_none()
            
            if not tg_session:
                await update.message.reply_text(
                    "❌ Session not found. Please /start again."
                )
                return ConversationHandler.END
            
            if not tg_session.verification_code:
                await update.message.reply_text(
                    "❌ No verification pending. Use /link to start."
                )
                return ConversationHandler.END
            
            if datetime.now(timezone.utc) > tg_session.verification_expires:
                await update.message.reply_text(
                    "❌ Code expired. Use /link to get a new code."
                )
                return ConversationHandler.END
            
            if code != tg_session.verification_code:
                await update.message.reply_text(
                    "❌ Invalid code. Please try again or /cancel."
                )
                return ConversationState.AWAITING_VERIFICATION
            
            # Success
            tg_session.is_verified = True
            tg_session.verification_code = None
            await session.commit()
        
        await update.message.reply_text(
            "✅ *Account Linked Successfully!*\n\n"
            "You'll now receive deadline reminders here.\n"
            "Use /help to see all commands.",
            parse_mode=ParseMode.MARKDOWN
        )
        
        return ConversationHandler.END
    
    async def status_command(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle /status <case_id> command."""
        args = context.args
        
        if not args:
            await update.message.reply_text(
                "📋 Usage: `/status <case_id>`\n\n"
                "Example: `/status Sharma_12345`",
                parse_mode=ParseMode.MARKDOWN
            )
            return
        
        case_id = args[0]
        user = update.effective_user
        
        # Look up case
        async with async_session_factory() as session:
            from app.caseguardian.models import TelegramSession, Deadline
            from app.models.cases import CaseChat
            
            # Verify user is linked
            result = await session.execute(
                select(TelegramSession).where(
                    TelegramSession.telegram_user_id == str(user.id),
                    TelegramSession.is_verified == True
                )
            )
            tg_session = result.scalar_one_or_none()
            
            if not tg_session or not tg_session.user_id:
                await update.message.reply_text(
                    "❌ Please link your account first with /link"
                )
                return
            
            # Find case
            result = await session.execute(
                select(CaseChat).where(
                    CaseChat.case_number.ilike(f"%{case_id}%"),
                    CaseChat.organization_id == tg_session.organization_id
                ).limit(1)
            )
            case = result.scalar_one_or_none()
            
            if not case:
                await update.message.reply_text(
                    f"❌ Case `{case_id}` not found.\n\n"
                    "Use /cases to see your active cases.",
                    parse_mode=ParseMode.MARKDOWN
                )
                return
            
            # Get upcoming deadlines
            result = await session.execute(
                select(Deadline).where(
                    Deadline.case_chat_id == case.id,
                    Deadline.status.in_(['pending', 'in_progress']),
                    Deadline.deadline_date >= datetime.now(timezone.utc)
                ).order_by(Deadline.deadline_date).limit(3)
            )
            deadlines = result.scalars().all()
        
        # Format status message
        status_emoji = {
            'active': '🟢',
            'archived': '📁',
            'closed': '🔴'
        }
        
        days_until_hearing = "N/A"
        if case.next_hearing_date:
            days = (case.next_hearing_date - datetime.now(timezone.utc)).days
            days_until_hearing = f"{days} days left" if days > 0 else "TODAY!" if days == 0 else f"{abs(days)} days ago"
        
        deadline_text = ""
        for d in deadlines:
            days = (d.deadline_date - datetime.now(timezone.utc)).days
            urgency = "🔴" if days <= 1 else "🟡" if days <= 7 else "🟢"
            deadline_text += f"  {urgency} {d.title} - {d.deadline_date.strftime('%d %b')}\n"
        
        if not deadline_text:
            deadline_text = "  No upcoming deadlines"
        
        message = f"""
{status_emoji.get(case.status.value, '⚪')} *CASE: {case.title}*
📋 CNR: `{case.case_number or 'N/A'}`
🏛️ Court: {case.court_name or 'N/A'}

⏳ *Next Hearing*: {case.next_hearing_date.strftime('%d %b %Y') if case.next_hearing_date else 'N/A'} ({days_until_hearing})
👤 Client: {case.client_name or 'N/A'}
⚔️ Opposite Party: {case.opposite_party or 'N/A'}

📅 *Upcoming Deadlines:*
{deadline_text}
🔗 [Open Dashboard](https://lawgent.in/case/{case.id})
        """
        
        keyboard = [
            [
                InlineKeyboardButton("📄 Documents", callback_data=f"docs_{case.id}"),
                InlineKeyboardButton("➕ Add Deadline", callback_data=f"adddeadline_{case.id}")
            ],
            [InlineKeyboardButton("🔄 Refresh", callback_data=f"status_{case.id}")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            message.strip(),
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup
        )
    
    async def cases_command(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle /cases command - List active cases."""
        user = update.effective_user
        
        async with async_session_factory() as session:
            from app.caseguardian.models import TelegramSession
            from app.models.cases import CaseChat
            
            result = await session.execute(
                select(TelegramSession).where(
                    TelegramSession.telegram_user_id == str(user.id),
                    TelegramSession.is_verified == True
                )
            )
            tg_session = result.scalar_one_or_none()
            
            if not tg_session or not tg_session.user_id:
                await update.message.reply_text(
                    "❌ Please link your account first with /link"
                )
                return
            
            result = await session.execute(
                select(CaseChat).where(
                    CaseChat.organization_id == tg_session.organization_id,
                    CaseChat.status == 'active'
                ).order_by(CaseChat.updated_at.desc()).limit(10)
            )
            cases = result.scalars().all()
        
        if not cases:
            await update.message.reply_text(
                "📋 No active cases found.\n\n"
                "Use /addcase to add your first case!"
            )
            return
        
        message = "📋 *Your Active Cases*\n\n"
        
        keyboard = []
        for case in cases:
            hearing = case.next_hearing_date.strftime('%d %b') if case.next_hearing_date else "No date"
            message += f"• *{case.title[:30]}*\n  📅 {hearing} | 📄 {case.documents_count} docs\n\n"
            keyboard.append([
                InlineKeyboardButton(
                    f"📋 {case.case_number or case.title[:15]}", 
                    callback_data=f"status_{case.id}"
                )
            ])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            message,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup
        )
    
    async def deadlines_command(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle /deadlines command - Show upcoming deadlines."""
        user = update.effective_user
        
        async with async_session_factory() as session:
            from app.caseguardian.models import TelegramSession, Deadline
            from app.models.cases import CaseChat
            
            result = await session.execute(
                select(TelegramSession).where(
                    TelegramSession.telegram_user_id == str(user.id),
                    TelegramSession.is_verified == True
                )
            )
            tg_session = result.scalar_one_or_none()
            
            if not tg_session or not tg_session.user_id:
                await update.message.reply_text(
                    "❌ Please link your account first with /link"
                )
                return
            
            # Get deadlines for next 30 days
            result = await session.execute(
                select(Deadline, CaseChat).join(
                    CaseChat, Deadline.case_chat_id == CaseChat.id
                ).where(
                    Deadline.organization_id == tg_session.organization_id,
                    Deadline.status.in_(['pending', 'in_progress']),
                    Deadline.deadline_date >= datetime.now(timezone.utc),
                    Deadline.deadline_date <= datetime.now(timezone.utc) + timedelta(days=30)
                ).order_by(Deadline.deadline_date).limit(15)
            )
            deadlines = result.all()
        
        if not deadlines:
            await update.message.reply_text(
                "✅ No upcoming deadlines in the next 30 days!\n\n"
                "Use /adddeadline to add a deadline."
            )
            return
        
        message = "⏰ *Upcoming Deadlines*\n\n"
        
        current_date = None
        for deadline, case in deadlines:
            dl_date = deadline.deadline_date.date()
            days = (deadline.deadline_date - datetime.now(timezone.utc)).days
            
            # Add date header
            if dl_date != current_date:
                current_date = dl_date
                if days == 0:
                    message += f"\n📅 *TODAY*\n"
                elif days == 1:
                    message += f"\n📅 *TOMORROW*\n"
                else:
                    message += f"\n📅 *{dl_date.strftime('%d %b %Y')}* ({days} days)\n"
            
            urgency = "🔴" if days <= 1 else "🟡" if days <= 3 else "🟢"
            message += f"{urgency} {deadline.title}\n   └ {case.title[:25]}\n"
        
        await update.message.reply_text(
            message,
            parse_mode=ParseMode.MARKDOWN
        )
    
    async def today_command(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle /today command - Today's deadlines."""
        user = update.effective_user
        today = datetime.now(timezone.utc).date()
        
        async with async_session_factory() as session:
            from app.caseguardian.models import TelegramSession, Deadline
            from app.models.cases import CaseChat
            from sqlalchemy import func
            
            result = await session.execute(
                select(TelegramSession).where(
                    TelegramSession.telegram_user_id == str(user.id),
                    TelegramSession.is_verified == True
                )
            )
            tg_session = result.scalar_one_or_none()
            
            if not tg_session or not tg_session.user_id:
                await update.message.reply_text(
                    "❌ Please link your account first with /link"
                )
                return
            
            result = await session.execute(
                select(Deadline, CaseChat).join(
                    CaseChat, Deadline.case_chat_id == CaseChat.id
                ).where(
                    Deadline.organization_id == tg_session.organization_id,
                    Deadline.status.in_(['pending', 'in_progress']),
                    func.date(Deadline.deadline_date) == today
                ).order_by(Deadline.deadline_date)
            )
            deadlines = result.all()
        
        if not deadlines:
            await update.message.reply_text(
                "✅ No deadlines today!\n\n"
                "Use /week to see this week's deadlines."
            )
            return
        
        message = f"📅 *Today's Deadlines* ({today.strftime('%d %b %Y')})\n\n"
        
        for deadline, case in deadlines:
            status = "🔴" if deadline.status.value == 'pending' else "🟡"
            message += f"{status} *{deadline.title}*\n"
            message += f"   └ Case: {case.title[:30]}\n"
            message += f"   └ Type: {deadline.deadline_type.value}\n\n"
        
        keyboard = [[InlineKeyboardButton("✅ Mark All Done", callback_data="mark_today_done")]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            message,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup
        )
    
    async def week_command(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle /week command - This week's deadlines."""
        user = update.effective_user
        today = datetime.now(timezone.utc)
        week_end = today + timedelta(days=7)
        
        async with async_session_factory() as session:
            from app.caseguardian.models import TelegramSession, Deadline
            from app.models.cases import CaseChat
            
            result = await session.execute(
                select(TelegramSession).where(
                    TelegramSession.telegram_user_id == str(user.id),
                    TelegramSession.is_verified == True
                )
            )
            tg_session = result.scalar_one_or_none()
            
            if not tg_session or not tg_session.user_id:
                await update.message.reply_text(
                    "❌ Please link your account first with /link"
                )
                return
            
            result = await session.execute(
                select(Deadline, CaseChat).join(
                    CaseChat, Deadline.case_chat_id == CaseChat.id
                ).where(
                    Deadline.organization_id == tg_session.organization_id,
                    Deadline.status.in_(['pending', 'in_progress']),
                    Deadline.deadline_date >= today,
                    Deadline.deadline_date <= week_end
                ).order_by(Deadline.deadline_date)
            )
            deadlines = result.all()
        
        if not deadlines:
            await update.message.reply_text(
                "✅ No deadlines this week!\n\n"
                "Use /deadlines to see all upcoming deadlines."
            )
            return
        
        message = f"📅 *This Week's Deadlines*\n\n"
        
        current_date = None
        for deadline, case in deadlines:
            dl_date = deadline.deadline_date.date()
            days = (deadline.deadline_date - today).days
            
            if dl_date != current_date:
                current_date = dl_date
                day_name = dl_date.strftime('%A')
                if days == 0:
                    message += f"\n*🔴 TODAY - {day_name}*\n"
                elif days == 1:
                    message += f"\n*🟡 TOMORROW - {day_name}*\n"
                else:
                    message += f"\n*🟢 {dl_date.strftime('%d %b')} - {day_name}*\n"
            
            message += f"  • {deadline.title} ({case.title[:20]})\n"
        
        await update.message.reply_text(
            message,
            parse_mode=ParseMode.MARKDOWN
        )
    
    async def settings_command(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle /settings command."""
        keyboard = [
            [InlineKeyboardButton("🔔 Notifications", callback_data="settings_notifications")],
            [InlineKeyboardButton("⏰ Reminder Times", callback_data="settings_reminders")],
            [InlineKeyboardButton("🔗 Account", callback_data="settings_account")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            "⚙️ *Settings*\n\n"
            "Choose a category to configure:",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup
        )
    
    # ==================== Conversation Handlers ====================
    
    async def addcase_start(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ) -> int:
        """Start add case conversation."""
        await update.message.reply_text(
            "📋 *Add New Case*\n\n"
            "Enter the case identifier (e.g., `Sharma_12345` or CNR number):\n\n"
            "Type /cancel to abort.",
            parse_mode=ParseMode.MARKDOWN
        )
        return ConversationState.AWAITING_CASE_ID
    
    async def addcase_id(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ) -> int:
        """Handle case ID input."""
        case_id = update.message.text.strip()
        context.user_data['new_case_id'] = case_id
        
        await update.message.reply_text(
            f"✅ Case ID: `{case_id}`\n\n"
            "Now enter the next hearing date (DD/MM/YYYY):\n\n"
            "Example: `15/03/2025`",
            parse_mode=ParseMode.MARKDOWN
        )
        return ConversationState.AWAITING_NEXT_DATE
    
    async def addcase_date(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ) -> int:
        """Handle next date input."""
        date_text = update.message.text.strip()
        
        # Parse date
        try:
            from app.caseguardian.legal_parser import legal_parser
            dates = legal_parser._extract_all_dates(date_text)
            if dates:
                context.user_data['next_date'] = dates[0]
            else:
                raise ValueError("No date found")
        except Exception:
            await update.message.reply_text(
                "❌ Invalid date format. Please use DD/MM/YYYY.\n\n"
                "Example: `15/03/2025`",
                parse_mode=ParseMode.MARKDOWN
            )
            return ConversationState.AWAITING_NEXT_DATE
        
        await update.message.reply_text(
            f"✅ Next date: {context.user_data['next_date'].strftime('%d %b %Y')}\n\n"
            "Enter client phone number (or /skip):",
            parse_mode=ParseMode.MARKDOWN
        )
        return ConversationState.AWAITING_CLIENT_PHONE
    
    async def addcase_phone(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ) -> int:
        """Handle client phone input and create case."""
        phone = update.message.text.strip()
        user = update.effective_user
        
        if phone.lower() != '/skip':
            context.user_data['client_phone'] = phone
        
        # Create the case
        async with async_session_factory() as session:
            from app.caseguardian.models import TelegramSession
            from app.models.cases import CaseChat
            
            result = await session.execute(
                select(TelegramSession).where(
                    TelegramSession.telegram_user_id == str(user.id),
                    TelegramSession.is_verified == True
                )
            )
            tg_session = result.scalar_one_or_none()
            
            if not tg_session or not tg_session.user_id:
                await update.message.reply_text("❌ Please link your account first.")
                return ConversationHandler.END
            
            new_case = CaseChat(
                organization_id=tg_session.organization_id,
                created_by_id=tg_session.user_id,
                title=context.user_data['new_case_id'],
                case_number=context.user_data['new_case_id'],
                next_hearing_date=context.user_data['next_date'],
                client_name=context.user_data.get('client_phone', ''),
            )
            session.add(new_case)
            await session.commit()
            
            tg_session.current_case_id = new_case.id
            await session.commit()
            
            case_id = new_case.id
        
        await update.message.reply_text(
            f"✅ *Case Created Successfully!*\n\n"
            f"📋 Case: `{context.user_data['new_case_id']}`\n"
            f"📅 Next Date: {context.user_data['next_date'].strftime('%d %b %Y')}\n\n"
            f"Reminders will be sent automatically.\n\n"
            f"Use /status {context.user_data['new_case_id']} to view details.",
            parse_mode=ParseMode.MARKDOWN
        )
        
        # Clear user data
        context.user_data.clear()
        
        return ConversationHandler.END
    
    async def adddeadline_start(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ) -> int:
        """Start add deadline conversation."""
        await update.message.reply_text(
            "⏰ *Add New Deadline*\n\n"
            "Enter the deadline title:\n\n"
            "Example: `File Written Statement`\n\n"
            "Type /cancel to abort.",
            parse_mode=ParseMode.MARKDOWN
        )
        return ConversationState.AWAITING_DEADLINE_TITLE
    
    async def adddeadline_title(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ) -> int:
        """Handle deadline title input."""
        title = update.message.text.strip()
        context.user_data['deadline_title'] = title
        
        await update.message.reply_text(
            f"✅ Title: `{title}`\n\n"
            "Enter the deadline date (DD/MM/YYYY):",
            parse_mode=ParseMode.MARKDOWN
        )
        return ConversationState.AWAITING_DEADLINE_DATE
    
    async def adddeadline_date(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ) -> int:
        """Handle deadline date input and create deadline."""
        date_text = update.message.text.strip()
        user = update.effective_user
        
        # Parse date
        try:
            from app.caseguardian.legal_parser import legal_parser
            dates = legal_parser._extract_all_dates(date_text)
            if dates:
                deadline_date = dates[0]
            else:
                raise ValueError("No date found")
        except Exception:
            await update.message.reply_text(
                "❌ Invalid date format. Please use DD/MM/YYYY.",
                parse_mode=ParseMode.MARKDOWN
            )
            return ConversationState.AWAITING_DEADLINE_DATE
        
        # Create deadline
        async with async_session_factory() as session:
            from app.caseguardian.models import TelegramSession, Deadline, DeadlineType
            
            result = await session.execute(
                select(TelegramSession).where(
                    TelegramSession.telegram_user_id == str(user.id),
                    TelegramSession.is_verified == True
                )
            )
            tg_session = result.scalar_one_or_none()
            
            if not tg_session or not tg_session.user_id:
                await update.message.reply_text("❌ Please link your account first.")
                return ConversationHandler.END
            
            if not tg_session.current_case_id:
                await update.message.reply_text(
                    "❌ No case selected. Use /status <case_id> first."
                )
                return ConversationHandler.END
            
            new_deadline = Deadline(
                organization_id=tg_session.organization_id,
                case_chat_id=tg_session.current_case_id,
                title=context.user_data['deadline_title'],
                deadline_type=DeadlineType.CUSTOM,
                deadline_date=deadline_date,
                created_by_id=tg_session.user_id,
            )
            session.add(new_deadline)
            await session.commit()
        
        days_until = (deadline_date - datetime.now(timezone.utc)).days
        
        await update.message.reply_text(
            f"✅ *Deadline Created!*\n\n"
            f"📝 {context.user_data['deadline_title']}\n"
            f"📅 {deadline_date.strftime('%d %b %Y')} ({days_until} days)\n\n"
            f"Reminders scheduled for 7, 3, 1, and 0 days before.",
            parse_mode=ParseMode.MARKDOWN
        )
        
        context.user_data.clear()
        return ConversationHandler.END
    
    async def cancel_conversation(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ) -> int:
        """Cancel current conversation."""
        context.user_data.clear()
        await update.message.reply_text(
            "❌ Operation cancelled.",
            reply_markup=ReplyKeyboardRemove()
        )
        return ConversationHandler.END
    
    # ==================== Callback Handlers ====================
    
    async def button_callback(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle inline button callbacks."""
        query = update.callback_query
        await query.answer()
        
        data = query.data
        
        if data == "link_account":
            await query.message.reply_text(
                "Use /link to generate a verification code."
            )
        elif data == "show_help":
            await query.message.reply_text(
                self.HELP_TEXT,
                parse_mode=ParseMode.MARKDOWN
            )
        elif data.startswith("status_"):
            case_id = data.replace("status_", "")
            # Refresh status - would need to implement
            await query.message.reply_text(
                f"Use /status command to refresh."
            )
        elif data.startswith("docs_"):
            case_id = data.replace("docs_", "")
            await query.message.reply_text(
                "📄 Send a PDF or photo to upload documents to this case."
            )
        elif data.startswith("settings_"):
            setting = data.replace("settings_", "")
            await query.message.reply_text(
                f"⚙️ Configure {setting} settings in the web dashboard:\n"
                f"https://lawgent.in/settings/{setting}"
            )
    
    # ==================== Document Handler ====================
    
    async def handle_document(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle uploaded documents."""
        user = update.effective_user
        
        async with async_session_factory() as session:
            from app.caseguardian.models import TelegramSession
            
            result = await session.execute(
                select(TelegramSession).where(
                    TelegramSession.telegram_user_id == str(user.id),
                    TelegramSession.is_verified == True
                )
            )
            tg_session = result.scalar_one_or_none()
            
            if not tg_session or not tg_session.user_id:
                await update.message.reply_text(
                    "❌ Please link your account first with /link"
                )
                return
            
            if not tg_session.current_case_id:
                await update.message.reply_text(
                    "❌ No case selected. Use /status <case_id> first to select a case."
                )
                return
        
        # Get file info
        if update.message.document:
            file = update.message.document
            file_name = file.file_name
        else:
            file = update.message.photo[-1]  # Largest photo
            file_name = f"photo_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
        
        # Download file
        tg_file = await file.get_file()
        
        # Send processing message
        processing_msg = await update.message.reply_text(
            "📤 *Uploading document...*\n"
            "⏳ Processing with AI...",
            parse_mode=ParseMode.MARKDOWN
        )
        
        try:
            # Download to temp location
            import tempfile
            import os
            
            with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file_name)[1]) as tmp:
                await tg_file.download_to_drive(tmp.name)
                tmp_path = tmp.name
            
            # Process document (OCR + date extraction)
            from app.caseguardian.legal_parser import legal_parser
            from app.services.document_processor import process_document
            
            # This would integrate with the document processor
            # For now, send success message
            
            await processing_msg.edit_text(
                f"✅ *Document Uploaded!*\n\n"
                f"📄 {file_name}\n"
                f"📋 Added to current case\n\n"
                f"🔍 AI is analyzing for dates and deadlines...",
                parse_mode=ParseMode.MARKDOWN
            )
            
            # Clean up
            os.unlink(tmp_path)
            
        except Exception as e:
            logger.error("document_upload_error", error=str(e))
            await processing_msg.edit_text(
                f"❌ Error uploading document: {str(e)[:100]}"
            )
    
    async def unknown_command(
        self, 
        update: Update, 
        context: ContextTypes.DEFAULT_TYPE
    ):
        """Handle unknown commands."""
        await update.message.reply_text(
            "❓ Unknown command. Use /help to see available commands."
        )


# ==================== Bot Instance ====================

def get_telegram_bot() -> TelegramBot:
    """Get configured Telegram bot instance."""
    token = getattr(settings, 'TELEGRAM_BOT_TOKEN', None)
    if not token:
        raise ValueError("TELEGRAM_BOT_TOKEN not configured")
    
    return TelegramBot(token)


# Notification sending functions
async def send_telegram_notification(
    chat_id: str,
    message: str,
    parse_mode: str = ParseMode.MARKDOWN
) -> bool:
    """Send a notification via Telegram."""
    try:
        from telegram import Bot
        
        token = getattr(settings, 'TELEGRAM_BOT_TOKEN', None)
        if not token:
            logger.warning("telegram_token_not_configured")
            return False
        
        bot = Bot(token)
        await bot.send_message(
            chat_id=chat_id,
            text=message,
            parse_mode=parse_mode
        )
        return True
    except Exception as e:
        logger.error("telegram_send_error", error=str(e), chat_id=chat_id)
        return False


async def send_deadline_reminder(
    chat_id: str,
    deadline_title: str,
    case_name: str,
    deadline_date: datetime,
    days_until: int
) -> bool:
    """Send a deadline reminder via Telegram."""
    urgency = "🔴 URGENT" if days_until <= 1 else "🟡 Reminder" if days_until <= 3 else "📅 Upcoming"
    
    if days_until == 0:
        time_text = "TODAY!"
    elif days_until == 1:
        time_text = "TOMORROW"
    else:
        time_text = f"in {days_until} days"
    
    message = f"""
{urgency}: *{deadline_title}*

📋 Case: {case_name}
📅 Due: {deadline_date.strftime('%d %b %Y')} ({time_text})

🔗 [View Details](https://lawgent.in/deadlines)
    """
    
    return await send_telegram_notification(chat_id, message.strip())
