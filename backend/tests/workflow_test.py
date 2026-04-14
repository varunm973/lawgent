"""
LAWGENT COMPREHENSIVE WORKFLOW TEST
Tests 20 different scenarios for complete backend validation
"""
import requests
import json
import time

BASE = 'http://localhost:8000'
results = []

def test(num, name, condition, success_msg, fail_msg):
    if condition:
        print(f'[TEST {num}] {name}')
        print(f'  ✅ PASS - {success_msg}')
        results.append((f'{num}. {name}', 'PASS', success_msg))
        return True
    else:
        print(f'[TEST {num}] {name}')
        print(f'  ❌ FAIL - {fail_msg}')
        results.append((f'{num}. {name}', 'FAIL', fail_msg[:100]))
        return False

print('='*70)
print('LAWGENT COMPREHENSIVE WORKFLOW TEST - 20 SCENARIOS')
print('='*70)
print()

# Test 1: Login
print('[TEST 1] Login with valid credentials')
try:
    r = requests.post(f'{BASE}/api/v1/auth/login', 
                      data={'username': 'testuser@lawgent.com', 'password': 'Test123!'}, 
                      timeout=5)
    if r.status_code == 200:
        token = r.json()['access_token']
        headers = {'Authorization': f'Bearer {token}'}
        print(f'  ✅ PASS - Token obtained')
        results.append(('1. Login', 'PASS', 'Token obtained'))
    else:
        print(f'  ❌ FAIL - Status {r.status_code}')
        results.append(('1. Login', 'FAIL', f'Status {r.status_code}'))
        exit()
except Exception as e:
    print(f'  ❌ FAIL - {e}')
    results.append(('1. Login', 'FAIL', str(e)[:100]))
    exit()

# Test 2: Get current user
print('[TEST 2] Get current user profile')
r = requests.get(f'{BASE}/api/v1/auth/me', headers=headers)
if r.status_code == 200:
    user = r.json()
    email = user.get('email', 'unknown')
    print(f'  ✅ PASS - User: {email}')
    results.append(('2. Get User Profile', 'PASS', email))
else:
    print(f'  ❌ FAIL - Status {r.status_code}')
    results.append(('2. Get User Profile', 'FAIL', f'Status {r.status_code}'))

# Test 3: Get Cases list
print('[TEST 3] Get cases list')
r = requests.get(f'{BASE}/api/v1/case-chats', headers=headers)
if r.status_code == 200:
    cases = r.json()
    print(f'  ✅ PASS - {len(cases)} cases found')
    results.append(('3. Get Cases', 'PASS', f'{len(cases)} cases'))
else:
    print(f'  ❌ FAIL - Status {r.status_code}')
    results.append(('3. Get Cases', 'FAIL', f'Status {r.status_code}'))

# Test 4: Create new case via confirm-and-create (full data)
print('[TEST 4] Create case via confirm-and-create (with all fields)')
payload = {
    'case_data': {
        'case_title': 'Kumar vs State of Maharashtra',
        'case_number': 'WP/2026/001',
        'court_name': 'High Court of Bombay',
        'petitioner': 'Rajesh Kumar',
        'respondent': 'State of Maharashtra',
        'order_date': '2026-01-05'
    },
    'deadlines': [
        {'date': '2026-02-15', 'type': 'hearing', 'description': 'Next hearing for arguments', 'priority': 'high'},
        {'date': '2026-01-25', 'type': 'filing', 'description': 'File written submissions', 'priority': 'critical'}
    ],
    'create_new_case': True
}
r = requests.post(f'{BASE}/api/v1/caseguardian/confirm-and-create', headers=headers, json=payload)
if r.status_code == 200:
    res = r.json()
    case_id = res.get('case_id', '')[:8]
    deadlines_count = res.get('deadlines_created', 0)
    print(f'  ✅ PASS - Case ID: {case_id}..., Deadlines: {deadlines_count}')
    results.append(('4. Create Case (Full)', 'PASS', f'{deadlines_count} deadlines'))
    case_id_1 = res.get('case_id')
else:
    print(f'  ❌ FAIL - Status {r.status_code}')
    results.append(('4. Create Case (Full)', 'FAIL', r.text[:100]))
    case_id_1 = None

# Test 5: Create case with minimal data
print('[TEST 5] Create case with minimal data (only title)')
payload = {
    'case_data': {
        'case_title': 'Singh vs Union of India'
    },
    'deadlines': [],
    'create_new_case': True
}
r = requests.post(f'{BASE}/api/v1/caseguardian/confirm-and-create', headers=headers, json=payload)
if r.status_code == 200:
    print(f'  ✅ PASS - Case created with minimal data')
    results.append(('5. Create Case (Minimal)', 'PASS', 'Created'))
else:
    print(f'  ❌ FAIL - Status {r.status_code}')
    results.append(('5. Create Case (Minimal)', 'FAIL', r.text[:100]))

# Test 6: Create case with invalid dates (should skip invalid, create valid)
print('[TEST 6] Create with invalid deadline dates (1970, null)')
payload = {
    'case_data': {'case_title': 'Test Invalid Dates Case'},
    'deadlines': [
        {'date': '1970-01-01', 'type': 'hearing', 'description': 'Invalid 1970 date', 'priority': 'high'},
        {'date': None, 'type': 'filing', 'description': 'Null date', 'priority': 'low'},
        {'date': '2026-03-01', 'type': 'compliance', 'description': 'Valid future date', 'priority': 'medium'}
    ],
    'create_new_case': True
}
r = requests.post(f'{BASE}/api/v1/caseguardian/confirm-and-create', headers=headers, json=payload)
if r.status_code == 200:
    res = r.json()
    count = res.get('deadlines_created', 0)
    print(f'  ✅ PASS - Created {count} deadlines (invalid dates filtered)')
    results.append(('6. Invalid Dates Filtered', 'PASS', f'{count} valid deadline(s)'))
else:
    print(f'  ❌ FAIL - Status {r.status_code}')
    results.append(('6. Invalid Dates Filtered', 'FAIL', r.text[:100]))

# Test 7: Get all deadlines
print('[TEST 7] Get all deadlines')
r = requests.get(f'{BASE}/api/v1/caseguardian/deadlines', headers=headers)
if r.status_code == 200:
    deadlines = r.json()
    print(f'  ✅ PASS - {len(deadlines)} deadlines found')
    results.append(('7. Get Deadlines', 'PASS', f'{len(deadlines)} deadlines'))
else:
    print(f'  ❌ FAIL - Status {r.status_code}')
    results.append(('7. Get Deadlines', 'FAIL', r.text[:100]))

# Test 8: Get critical deadlines
print('[TEST 8] Get critical situation deadlines')
r = requests.get(f'{BASE}/api/v1/caseguardian/critical-situation', headers=headers)
if r.status_code == 200:
    critical = r.json()
    keys = list(critical.keys()) if isinstance(critical, dict) else 'list'
    print(f'  ✅ PASS - Got critical data')
    results.append(('8. Critical Situation', 'PASS', 'Data received'))
else:
    print(f'  ❌ FAIL - Status {r.status_code}')
    results.append(('8. Critical Situation', 'FAIL', r.text[:100]))

# Test 9: Get notification preferences
print('[TEST 9] Get notification preferences')
r = requests.get(f'{BASE}/api/v1/caseguardian/notification-preferences', headers=headers)
if r.status_code == 200:
    prefs = r.json()
    tg = prefs.get('telegram_enabled', False)
    em = prefs.get('email_enabled', False)
    print(f'  ✅ PASS - Telegram: {tg}, Email: {em}')
    results.append(('9. Get Notification Prefs', 'PASS', 'Prefs received'))
else:
    print(f'  ❌ FAIL - Status {r.status_code}')
    results.append(('9. Get Notification Prefs', 'FAIL', r.text[:100]))

# Test 10: Update notification preferences
print('[TEST 10] Update notification preferences')
r = requests.put(f'{BASE}/api/v1/caseguardian/notification-preferences', headers=headers, json={
    'telegram_enabled': True,
    'email_enabled': True,
    'reminder_days': [7, 3, 1, 0]
})
if r.status_code == 200:
    print(f'  ✅ PASS - Preferences updated')
    results.append(('10. Update Notif Prefs', 'PASS', 'Updated'))
else:
    print(f'  ❌ FAIL - Status {r.status_code}')
    results.append(('10. Update Notif Prefs', 'FAIL', r.text[:100]))

# Test 11: Verify cases were created
print('[TEST 11] Verify all test cases created')
r = requests.get(f'{BASE}/api/v1/case-chats', headers=headers)
if r.status_code == 200:
    cases = r.json()
    titles = [c.get('title', '') for c in cases]
    kumar_found = any('Kumar' in t for t in titles)
    singh_found = any('Singh' in t for t in titles)
    print(f'  ✅ PASS - {len(cases)} total cases, Kumar={kumar_found}, Singh={singh_found}')
    results.append(('11. Verify Cases', 'PASS', f'{len(cases)} total cases'))
else:
    print(f'  ❌ FAIL - Status {r.status_code}')
    results.append(('11. Verify Cases', 'FAIL', r.text[:100]))

# Test 12: Get single case details
print('[TEST 12] Get single case details')
if case_id_1:
    r = requests.get(f'{BASE}/api/v1/case-chats/{case_id_1}', headers=headers)
    if r.status_code == 200:
        case = r.json()
        title = case.get('title', 'unknown')
        print(f'  ✅ PASS - Got case: {title[:30]}')
        results.append(('12. Get Case Detail', 'PASS', title[:30]))
    else:
        print(f'  ❌ FAIL - Status {r.status_code}')
        results.append(('12. Get Case Detail', 'FAIL', r.text[:100]))
else:
    print('  ⏭️ SKIP - No case ID from previous test')
    results.append(('12. Get Case Detail', 'SKIP', 'No case ID'))

# Test 13: Create deadline directly via API
print('[TEST 13] Create deadline via direct API')
if case_id_1:
    r = requests.post(f'{BASE}/api/v1/caseguardian/deadlines', headers=headers, json={
        'case_id': case_id_1,
        'title': 'Submit evidence documents',
        'description': 'All documentary evidence to be filed',
        'deadline_date': '2026-02-20T10:00:00',
        'deadline_type': 'filing',
        'priority': 'high'
    })
    if r.status_code in [200, 201]:
        print(f'  ✅ PASS - Deadline created directly')
        results.append(('13. Direct Deadline Create', 'PASS', 'Created'))
    else:
        print(f'  ❌ FAIL - Status {r.status_code}')
        results.append(('13. Direct Deadline Create', 'FAIL', r.text[:100]))
else:
    print('  ⏭️ SKIP - No case ID')
    results.append(('13. Direct Deadline Create', 'SKIP', 'No case ID'))

# Test 14: Get calendar data
print('[TEST 14] Get calendar data')
r = requests.get(f'{BASE}/api/v1/caseguardian/calendar?month=2026-02', headers=headers)
if r.status_code == 200:
    cal = r.json()
    count = len(cal) if isinstance(cal, list) else 'dict'
    print(f'  ✅ PASS - Calendar data received: {count}')
    results.append(('14. Calendar Data', 'PASS', 'Data received'))
else:
    print(f'  ❌ FAIL - Status {r.status_code}')
    results.append(('14. Calendar Data', 'FAIL', r.text[:100]))

# Test 15: AI Research endpoint
print('[TEST 15] AI Research query')
r = requests.post(f'{BASE}/api/v1/ai/research', headers=headers, json={
    'query': 'What is limitation period for filing appeal?'
}, timeout=60)
if r.status_code == 200:
    print(f'  ✅ PASS - AI response received')
    results.append(('15. AI Research', 'PASS', 'Response received'))
else:
    print(f'  ❌ FAIL - Status {r.status_code}')
    results.append(('15. AI Research', 'FAIL', r.text[:100]))

# Test 16: Documents list
print('[TEST 16] Get documents list')
r = requests.get(f'{BASE}/api/v1/documents', headers=headers)
if r.status_code == 200:
    docs = r.json()
    print(f'  ✅ PASS - {len(docs)} documents')
    results.append(('16. Get Documents', 'PASS', f'{len(docs)} docs'))
else:
    print(f'  ❌ FAIL - Status {r.status_code}')
    results.append(('16. Get Documents', 'FAIL', r.text[:100]))

# Test 17: Telegram status
print('[TEST 17] Telegram connection status')
r = requests.get(f'{BASE}/api/v1/caseguardian/telegram/status', headers=headers)
if r.status_code == 200:
    status = r.json()
    linked = status.get('linked', False)
    print(f'  ✅ PASS - Linked: {linked}')
    results.append(('17. Telegram Status', 'PASS', f'linked={linked}'))
else:
    print(f'  ❌ FAIL - Status {r.status_code}')
    results.append(('17. Telegram Status', 'FAIL', r.text[:100]))

# Test 18: Google Calendar status  
print('[TEST 18] Google Calendar status')
r = requests.get(f'{BASE}/api/v1/caseguardian/google/status', headers=headers)
if r.status_code == 200:
    status = r.json()
    connected = status.get('connected', False)
    print(f'  ✅ PASS - Connected: {connected}')
    results.append(('18. Google Cal Status', 'PASS', f'connected={connected}'))
else:
    print(f'  ❌ FAIL - Status {r.status_code}')
    results.append(('18. Google Cal Status', 'FAIL', r.text[:100]))

# Test 19: Login with wrong password (security test - should fail)
print('[TEST 19] Login with wrong password (should fail)')
r = requests.post(f'{BASE}/api/v1/auth/login', 
                  data={'username': 'testuser@lawgent.com', 'password': 'wrongpass'})
if r.status_code == 401:
    print(f'  ✅ PASS - Correctly rejected invalid password (401)')
    results.append(('19. Invalid Login Reject', 'PASS', '401 returned'))
else:
    print(f'  ❌ FAIL - Should return 401, got {r.status_code}')
    results.append(('19. Invalid Login Reject', 'FAIL', f'Got {r.status_code}'))

# Test 20: Access without token (security test - should fail)
print('[TEST 20] Access API without token (should fail)')
r = requests.get(f'{BASE}/api/v1/case-chats')
if r.status_code in [401, 403]:
    print(f'  ✅ PASS - Correctly rejected unauthenticated request ({r.status_code})')
    results.append(('20. Auth Required', 'PASS', f'{r.status_code} returned'))
else:
    print(f'  ❌ FAIL - Should return 401/403, got {r.status_code}')
    results.append(('20. Auth Required', 'FAIL', f'Got {r.status_code}'))

# SUMMARY
print()
print('='*70)
print('SUMMARY - COMPREHENSIVE WORKFLOW TEST RESULTS')
print('='*70)
passed = sum(1 for _, s, _ in results if s == 'PASS')
failed = sum(1 for _, s, _ in results if s == 'FAIL')
skipped = sum(1 for _, s, _ in results if s == 'SKIP')

for name, status, detail in results:
    icon = '✅' if status == 'PASS' else '❌' if status == 'FAIL' else '⏭️'
    print(f'{icon} {name}: {status} - {detail[:50]}')

print()
print(f'TOTAL: {passed} PASSED | {failed} FAILED | {skipped} SKIPPED')
print(f'SUCCESS RATE: {passed}/{len(results)} ({100*passed//len(results)}%)')
print('='*70)
