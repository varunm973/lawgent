"""
Google OAuth Setup Script for LawGent

This script helps you obtain the refresh token needed for Gmail API access.
Run this script once to authorize the application and store the credentials.

Usage:
    python -m scripts.google_oauth_setup
    
Prerequisites:
    1. Create a Google Cloud Project
    2. Enable Gmail API
    3. Create OAuth 2.0 credentials (Desktop app type)
    4. Download credentials JSON or have client_id and client_secret ready
"""

import os
import sys
import webbrowser
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
except ImportError:
    print("Error: Required packages not installed.")
    print("Please run: pip install google-auth-oauthlib google-auth google-api-python-client")
    sys.exit(1)

# Gmail API scope for sending emails
SCOPES = ['https://www.googleapis.com/auth/gmail.send']

def get_credentials_from_env():
    """Get OAuth credentials from environment variables."""
    client_id = os.getenv('GOOGLE_CLIENT_ID')
    client_secret = os.getenv('GOOGLE_CLIENT_SECRET')
    
    if not client_id or not client_secret:
        return None
    
    return {
        "installed": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
            "redirect_uris": ["http://localhost"]
        }
    }

def get_credentials_from_file():
    """Look for credentials.json file."""
    possible_paths = [
        Path(__file__).parent / 'credentials.json',
        Path(__file__).parent.parent / 'credentials.json',
        Path.cwd() / 'credentials.json',
    ]
    
    for path in possible_paths:
        if path.exists():
            return str(path)
    return None

def main():
    """Run the OAuth flow and display the refresh token."""
    print("=" * 60)
    print("  LawGent - Google OAuth Setup")
    print("=" * 60)
    print()
    
    # Check for existing credentials
    creds = None
    token_path = Path(__file__).parent / 'token.json'
    
    if token_path.exists():
        print(f"Found existing token at: {token_path}")
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    
    # If credentials are valid, show them
    if creds and creds.valid:
        print("\n✅ Existing credentials are still valid!")
        print("\nRefresh Token:")
        print("-" * 40)
        print(creds.refresh_token)
        print("-" * 40)
        return
    
    # If credentials expired but we have refresh token, refresh them
    if creds and creds.expired and creds.refresh_token:
        print("Refreshing expired credentials...")
        try:
            creds.refresh(Request())
            print("\n✅ Credentials refreshed successfully!")
            print("\nRefresh Token:")
            print("-" * 40)
            print(creds.refresh_token)
            print("-" * 40)
            
            # Save updated credentials
            with open(token_path, 'w') as token:
                token.write(creds.to_json())
            return
        except Exception as e:
            print(f"Error refreshing credentials: {e}")
            print("Will run new OAuth flow...")
    
    # Need to run OAuth flow
    print("Starting OAuth authorization flow...")
    print()
    
    # Try to get credentials from environment or file
    client_config = get_credentials_from_env()
    creds_file = get_credentials_from_file()
    
    if client_config:
        print("Using credentials from environment variables...")
        flow = InstalledAppFlow.from_client_config(client_config, SCOPES)
    elif creds_file:
        print(f"Using credentials from file: {creds_file}")
        flow = InstalledAppFlow.from_client_secrets_file(creds_file, SCOPES)
    else:
        print("❌ No credentials found!")
        print()
        print("Please provide credentials in one of these ways:")
        print()
        print("Option 1: Set environment variables")
        print("  GOOGLE_CLIENT_ID=your-client-id")
        print("  GOOGLE_CLIENT_SECRET=your-client-secret")
        print()
        print("Option 2: Place credentials.json in one of these locations:")
        print(f"  - {Path(__file__).parent / 'credentials.json'}")
        print(f"  - {Path(__file__).parent.parent / 'credentials.json'}")
        print(f"  - {Path.cwd() / 'credentials.json'}")
        print()
        print("To get credentials:")
        print("1. Go to https://console.cloud.google.com/")
        print("2. Create or select a project")
        print("3. Enable the Gmail API")
        print("4. Go to Credentials > Create Credentials > OAuth 2.0 Client ID")
        print("5. Select 'Desktop app' as application type")
        print("6. Download the credentials JSON")
        return
    
    # Run the OAuth flow
    print()
    print("A browser window will open for Google authorization.")
    print("Please log in with the Google account you want to send emails from.")
    print()
    
    try:
        # Use local server for callback
        creds = flow.run_local_server(
            port=8085,
            prompt='consent',
            access_type='offline'
        )
    except Exception as e:
        print(f"Error during OAuth flow: {e}")
        print()
        print("If you're running in a headless environment, use:")
        print("  flow.run_console()")
        
        # Try console flow as fallback
        try:
            creds = flow.run_console()
        except Exception as e2:
            print(f"Console flow also failed: {e2}")
            return
    
    # Save credentials
    with open(token_path, 'w') as token:
        token.write(creds.to_json())
    
    print()
    print("=" * 60)
    print("  ✅ Authorization Successful!")
    print("=" * 60)
    print()
    print("Add the following to your .env file:")
    print()
    print("-" * 60)
    print(f"GOOGLE_REFRESH_TOKEN={creds.refresh_token}")
    print("-" * 60)
    print()
    print(f"Token also saved to: {token_path}")
    print()
    print("You can now send emails using the Google OAuth email service!")

def test_email():
    """Test sending an email with the stored credentials."""
    print("Testing email functionality...")
    
    token_path = Path(__file__).parent / 'token.json'
    if not token_path.exists():
        print("No token found. Please run the setup first.")
        return
    
    try:
        from googleapiclient.discovery import build
        import base64
        from email.mime.text import MIMEText
        
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
        
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
        
        service = build('gmail', 'v1', credentials=creds)
        
        # Get user's email address
        profile = service.users().getProfile(userId='me').execute()
        email_address = profile['emailAddress']
        
        print(f"\n✅ Successfully connected to Gmail!")
        print(f"   Email: {email_address}")
        print(f"   Messages: {profile['messagesTotal']}")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Google OAuth Setup for LawGent')
    parser.add_argument('--test', action='store_true', help='Test the email connection')
    args = parser.parse_args()
    
    if args.test:
        test_email()
    else:
        main()
