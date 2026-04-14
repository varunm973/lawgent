"""Test that all AI features use REAL Ollama responses, not hardcoded data."""

import requests
import time

API = 'http://localhost:8000'

def test_all_ai_features():
    print("=" * 60)
    print("TESTING ALL AI FEATURES - VERIFYING REAL AI RESPONSES")
    print("=" * 60)
    
    # Login
    print("\n1. LOGGING IN...")
    login = requests.post(f'{API}/api/v1/auth/login', data={
        'username': 'testuser@lawgent.com',
        'password': 'Test123!'
    })
    if login.status_code != 200:
        print(f"   ❌ Login failed: {login.text}")
        return
    
    token = login.json().get('access_token')
    headers = {'Authorization': f'Bearer {token}'}
    print("   ✅ Login successful")
    
    # Get or create case
    print("\n2. GETTING CASE...")
    cases = requests.get(f'{API}/api/v1/case-chats', headers=headers).json()
    
    if not cases:
        print("   Creating new case...")
        create = requests.post(f'{API}/api/v1/case-chats', headers=headers, json={
            'title': 'Property Dispute - Sharma vs Gupta',
            'case_type': 'civil',
            'case_number': 'CS/123/2024',
            'court_type': 'district',
            'court_name': 'District Court Delhi',
            'client_name': 'Rajesh Sharma',
            'opposite_party': 'Vikram Gupta'
        })
        cases = [create.json()]
    
    case_id = cases[0]['id']
    print(f"   ✅ Using case: {cases[0].get('title', 'Unknown')}")
    
    # TEST 1: Regular Chat
    print("\n" + "=" * 60)
    print("TEST 1: REGULAR CHAT MESSAGE")
    print("=" * 60)
    print("Question: What are key legal issues in property disputes?")
    
    start = time.time()
    chat_resp = requests.post(
        f'{API}/api/v1/case-chats/{case_id}/messages',
        headers=headers,
        json={'content': 'What are the key legal issues in property disputes under Indian law?'},
        timeout=120
    )
    elapsed = time.time() - start
    
    print(f"\nStatus: {chat_resp.status_code} (took {elapsed:.1f}s)")
    if chat_resp.status_code == 200:
        content = chat_resp.json().get('ai_response', {}).get('content', '')
        print(f"\n--- AI RESPONSE ---")
        print(content[:1000])
        if len(content) > 1000:
            print(f"\n... (truncated, total {len(content)} chars)")
        
        # Check for hardcoded patterns
        hardcoded_patterns = [
            "Legal Analysis for",
            "This civil matter involves",
            "75%",
            "Strong documentary evidence",
        ]
        for pattern in hardcoded_patterns:
            if pattern in content:
                print(f"\n⚠️  WARNING: Found potential hardcoded pattern: '{pattern}'")
    else:
        print(f"❌ Error: {chat_resp.text}")
    
    # TEST 2: Generate Strategy
    print("\n" + "=" * 60)
    print("TEST 2: GENERATE STRATEGY")
    print("=" * 60)
    
    start = time.time()
    strat_resp = requests.post(
        f'{API}/api/v1/case-chats/{case_id}/strategy',
        headers=headers,
        timeout=180
    )
    elapsed = time.time() - start
    
    print(f"\nStatus: {strat_resp.status_code} (took {elapsed:.1f}s)")
    if strat_resp.status_code == 200:
        strat = strat_resp.json()
        content = strat.get('strategy', '')
        print(f"\n--- STRATEGY RESPONSE ---")
        print(content[:1500])
        if len(content) > 1500:
            print(f"\n... (truncated, total {len(content)} chars)")
        
        # Check for fake patterns
        fake_patterns = [
            "75%",
            "Legal precedents in our favor",
            "Strong documentary evidence supporting our position",
            "Witness testimonies align",
        ]
        is_fake = False
        for pattern in fake_patterns:
            if pattern in content:
                print(f"\n❌ FAKE DATA DETECTED: '{pattern}'")
                is_fake = True
        
        if not is_fake:
            print("\n✅ Strategy appears to be REAL AI response (no fake patterns detected)")
    else:
        print(f"❌ Error: {strat_resp.text}")
    
    # TEST 3: Critical Situation
    print("\n" + "=" * 60)
    print("TEST 3: CRITICAL SITUATION HANDLER")
    print("=" * 60)
    
    start = time.time()
    crit_resp = requests.post(
        f'{API}/api/v1/case-chats/{case_id}/critical-situation',
        headers=headers,
        json={'situation': 'The limitation period for filing appeal is expiring in 5 days'},
        timeout=180
    )
    elapsed = time.time() - start
    
    print(f"\nStatus: {crit_resp.status_code} (took {elapsed:.1f}s)")
    if crit_resp.status_code == 200:
        crit = crit_resp.json()
        content = crit.get('response', '')
        print(f"\n--- CRITICAL SITUATION RESPONSE ---")
        print(content[:1500])
        if len(content) > 1500:
            print(f"\n... (truncated, total {len(content)} chars)")
        
        # Check for fake patterns
        fake_patterns = [
            "IMMEDIATE ACTIONS REQUIRED",
            "Prepare necessary documents",
            "Contact court registry",
            "Prepare an application for condonation",
        ]
        is_fake = all(pattern in content for pattern in fake_patterns[:2])
        
        if is_fake:
            print(f"\n❌ FAKE DATA DETECTED: Response matches hardcoded template")
        else:
            print("\n✅ Critical situation appears to be REAL AI response")
    else:
        print(f"❌ Error: {crit_resp.text}")
    
    # TEST 4: Analyze Strengths (via chat)
    print("\n" + "=" * 60)
    print("TEST 4: ANALYZE STRENGTHS (via Chat)")
    print("=" * 60)
    
    start = time.time()
    strength_resp = requests.post(
        f'{API}/api/v1/case-chats/{case_id}/messages',
        headers=headers,
        json={'content': 'Analyze the strengths and weaknesses of this case based on all available information.'},
        timeout=120
    )
    elapsed = time.time() - start
    
    print(f"\nStatus: {strength_resp.status_code} (took {elapsed:.1f}s)")
    if strength_resp.status_code == 200:
        content = strength_resp.json().get('ai_response', {}).get('content', '')
        print(f"\n--- STRENGTH ANALYSIS ---")
        print(content[:1200])
        if len(content) > 1200:
            print(f"\n... (truncated, total {len(content)} chars)")
    else:
        print(f"❌ Error: {strength_resp.text}")
    
    print("\n" + "=" * 60)
    print("ALL TESTS COMPLETED")
    print("=" * 60)
    print("\nIf all responses look unique and specific to the case,")
    print("the REAL AI integration is working!")

if __name__ == "__main__":
    test_all_ai_features()
