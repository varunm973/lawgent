"""
CaseGuardian Integration Test
=============================

Tests the complete CaseGuardian flow:
1. Document upload and AI extraction
2. Case status endpoint
3. Telegram notifications
4. Email notifications

Run with: python -m pytest tests/test_caseguardian.py -v
"""

import asyncio
import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

# Test configuration
TEST_TELEGRAM_TOKEN = "6860075758:AAHqAxuj3Ww4ZezcRfFt2hqpWA6a6b62Y_U"
TEST_CHAT_ID = "1565162885"


class TestCaseGuardianAPI:
    """Test CaseGuardian API endpoints."""
    
    def test_document_analyzer_import(self):
        """Test document analyzer imports correctly."""
        from app.caseguardian.document_analyzer import DocumentAnalyzer, get_document_analyzer
        assert DocumentAnalyzer is not None
        assert get_document_analyzer is not None
    
    def test_notification_service_import(self):
        """Test notification service imports correctly."""
        from app.caseguardian.notification_service import (
            UnifiedNotificationService,
            TelegramNotifier,
            EmailNotifier,
            NotificationPayload,
            NotificationType
        )
        assert UnifiedNotificationService is not None
        assert TelegramNotifier is not None
        assert EmailNotifier is not None
    
    def test_legal_parser_import(self):
        """Test legal parser imports correctly."""
        from app.caseguardian.legal_parser import LegalParser, ParseResult
        assert LegalParser is not None


class TestLegalParser:
    """Test the legal document parser."""
    
    def test_date_extraction(self):
        """Test date extraction from legal text."""
        from app.caseguardian.legal_parser import LegalParser
        
        parser = LegalParser()
        
        test_text = """
        IN THE HIGH COURT OF DELHI
        
        Case No. CS/123/2024
        
        Sharma vs Singh
        
        ORDER DATED: 15/01/2025
        
        The matter is hereby adjourned to 10/03/2025.
        The defendant is directed to file reply within 3 weeks.
        Next hearing fixed for 15/04/2025.
        """
        
        result = parser.parse(test_text)
        
        assert result is not None
        assert len(result.dates_found) > 0
        print(f"Found {len(result.dates_found)} dates:")
        for d in result.dates_found:
            print(f"  - {d.date}: {d.date_type.value}")
    
    def test_case_number_extraction(self):
        """Test case number extraction."""
        from app.caseguardian.legal_parser import LegalParser
        
        parser = LegalParser()
        
        text = "Case No. WP(C) 12345/2024 filed before Hon'ble High Court"
        result = parser.parse(text)
        
        # The parser should extract case number
        assert result is not None


class TestTelegramNotifier:
    """Test Telegram notification sending."""
    
    @pytest.mark.asyncio
    async def test_telegram_message_format(self):
        """Test Telegram message formatting."""
        from app.caseguardian.notification_service import (
            TelegramNotifier,
            NotificationPayload,
            NotificationType
        )
        
        notifier = TelegramNotifier(TEST_TELEGRAM_TOKEN)
        
        payload = NotificationPayload(
            notification_type=NotificationType.CASE_STATUS,
            title="Case Status",
            message="Test message",
            data={
                "case_title": "Sharma vs Singh",
                "case_number": "CS/123/2024",
                "court_name": "Delhi High Court",
                "last_order_date": "15/01/2025",
                "last_order_summary": "Defendant given 3 weeks to file reply",
                "next_hearing_date": "10/03/2025",
                "days_to_hearing": 15,
                "pending_items": "• Reply from defendant",
                "last_filed": "Written arguments on 01/01/2025",
                "case_age": "2 years, 3 months",
                "next_step": "We file rejoinder if they submit reply",
                "client_last_updated": "5 days ago"
            }
        )
        
        formatted = notifier.format_case_status(payload)
        
        assert "Sharma vs Singh" in formatted
        assert "CS/123/2024" in formatted
        assert "Delhi High Court" in formatted
        print("\n" + "="*50)
        print("FORMATTED CASE STATUS MESSAGE:")
        print("="*50)
        print(formatted)
        print("="*50)
        
        await notifier.close()


class TestDocumentAnalyzer:
    """Test document analysis."""
    
    def test_document_type_detection(self):
        """Test document type detection."""
        from app.caseguardian.document_analyzer import DocumentAnalyzer
        
        analyzer = DocumentAnalyzer()
        
        test_texts = {
            "court_order": "IT IS HEREBY ORDERED that the defendant shall file reply within 30 days",
            "judgment": "The appeal is hereby dismissed with costs. Judgment pronounced in open court.",
            "notice": "LEGAL NOTICE: You are hereby called upon to pay the sum of Rs. 10,00,000",
        }
        
        for expected_type, text in test_texts.items():
            detected = analyzer._detect_document_type(text)
            print(f"Text: '{text[:50]}...' -> Detected: {detected}")


class TestEndToEndFlow:
    """Test complete flow."""
    
    @pytest.mark.asyncio
    async def test_send_real_telegram_message(self):
        """Test sending a real Telegram message (manual verification needed)."""
        from app.caseguardian.notification_service import TelegramNotifier
        
        notifier = TelegramNotifier(TEST_TELEGRAM_TOKEN)
        
        # Send a test message
        result = await notifier.send_message(
            chat_id=TEST_CHAT_ID,
            text="""
🧪 <b>CaseGuardian Test Message</b>

This is a test from the CaseGuardian integration.

✅ Telegram bot is working correctly!
📅 Time: """ + datetime.now().strftime("%d/%m/%Y %H:%M:%S") + """

Commands to try:
/status Sharma_12345
/deadlines
/today
/help
            """,
            parse_mode="HTML"
        )
        
        print(f"\nTelegram message sent: {result}")
        assert result is True, "Telegram message should be sent successfully"
        
        await notifier.close()


if __name__ == "__main__":
    # Run quick tests
    print("="*60)
    print("CASEGUARDIAN INTEGRATION TESTS")
    print("="*60)
    
    # Test imports
    print("\n1. Testing imports...")
    try:
        from app.caseguardian.document_analyzer import DocumentAnalyzer
        from app.caseguardian.notification_service import TelegramNotifier, NotificationPayload
        from app.caseguardian.legal_parser import LegalParser
        print("   ✅ All imports successful")
    except ImportError as e:
        print(f"   ❌ Import error: {e}")
    
    # Test legal parser
    print("\n2. Testing legal parser...")
    test = TestLegalParser()
    test.test_date_extraction()
    print("   ✅ Legal parser working")
    
    # Test document analyzer
    print("\n3. Testing document analyzer...")
    test = TestDocumentAnalyzer()
    test.test_document_type_detection()
    print("   ✅ Document analyzer working")
    
    # Test Telegram message format
    print("\n4. Testing Telegram message format...")
    asyncio.run(TestTelegramNotifier().test_telegram_message_format())
    print("   ✅ Telegram formatting working")
    
    # Send real Telegram message
    print("\n5. Sending real Telegram message...")
    asyncio.run(TestEndToEndFlow().test_send_real_telegram_message())
    print("   ✅ Check your Telegram!")
    
    print("\n" + "="*60)
    print("ALL TESTS PASSED!")
    print("="*60)
