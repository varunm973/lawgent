"""
Comprehensive AI Chat Test Suite - 100+ Scenarios
Tests different question types, misspellings, edge cases, and formats
"""

import asyncio
import httpx
import json
from datetime import datetime

BASE_URL = "http://localhost:8000"

# 100+ test scenarios
TEST_SCENARIOS = [
    # Case Info (10)
    {"query": "brief about this case", "cat": "case_info"},
    {"query": "tell me about the case", "cat": "case_info"},
    {"query": "case details", "cat": "case_info"},
    {"query": "summary of case", "cat": "case_info"},
    {"query": "what is this case about", "cat": "case_info"},
    {"query": "case overview", "cat": "case_info"},
    {"query": "explain the case", "cat": "case_info"},
    {"query": "case information", "cat": "case_info"},
    {"query": "about this case", "cat": "case_info"},
    {"query": "give me case brief", "cat": "case_info"},
    
    # Next Date (10)
    {"query": "when is next date", "cat": "next_date"},
    {"query": "next hearing date", "cat": "next_date"},
    {"query": "when is the next court date", "cat": "next_date"},
    {"query": "next date of hearing", "cat": "next_date"},
    {"query": "what is next hearing", "cat": "next_date"},
    {"query": "when do we go to court next", "cat": "next_date"},
    {"query": "upcoming hearing", "cat": "next_date"},
    {"query": "court date", "cat": "next_date"},
    {"query": "next appearance", "cat": "next_date"},
    {"query": "when is hearing", "cat": "next_date"},
    
    # Last Order (10)
    {"query": "last order date", "cat": "last_order"},
    {"query": "when was last order", "cat": "last_order"},
    {"query": "last order date by high court", "cat": "last_order"},
    {"query": "filing date", "cat": "last_order"},
    {"query": "when was case filed", "cat": "last_order"},
    {"query": "previous order", "cat": "last_order"},
    {"query": "last judgment", "cat": "last_order"},
    {"query": "recent order", "cat": "last_order"},
    {"query": "order date", "cat": "last_order"},
    {"query": "last hearing outcome", "cat": "last_order"},
    
    # Next Steps (10)
    {"query": "what to do next", "cat": "next_steps"},
    {"query": "what should I do next", "cat": "next_steps"},
    {"query": "next steps", "cat": "next_steps"},
    {"query": "what action to take", "cat": "next_steps"},
    {"query": "what is recommended", "cat": "next_steps"},
    {"query": "advice please", "cat": "next_steps"},
    {"query": "updates regarding this case", "cat": "next_steps"},
    {"query": "what now", "cat": "next_steps"},
    {"query": "plan of action", "cat": "next_steps"},
    {"query": "recommendations", "cat": "next_steps"},
    
    # Misspellings (15)
    {"query": "breif about case", "cat": "misspell"},
    {"query": "nxt hearing date", "cat": "misspell"},
    {"query": "wht to do next", "cat": "misspell"},
    {"query": "lst order date", "cat": "misspell"},
    {"query": "summery of case", "cat": "misspell"},
    {"query": "recomendations", "cat": "misspell"},
    {"query": "advise me", "cat": "misspell"},
    {"query": "precidents", "cat": "misspell"},
    {"query": "whn is nxt date", "cat": "misspell"},
    {"query": "breaf about cse", "cat": "misspell"},
    {"query": "hw to procede", "cat": "misspell"},
    {"query": "wat r the dtes", "cat": "misspell"},
    {"query": "tel me abt case", "cat": "misspell"},
    {"query": "nex heering", "cat": "misspell"},
    {"query": "advce pls", "cat": "misspell"},
    
    # Short Queries (10)
    {"query": "next date?", "cat": "short"},
    {"query": "brief", "cat": "short"},
    {"query": "what next", "cat": "short"},
    {"query": "updates", "cat": "short"},
    {"query": "status", "cat": "short"},
    {"query": "help", "cat": "short"},
    {"query": "date", "cat": "short"},
    {"query": "info", "cat": "short"},
    {"query": "details", "cat": "short"},
    {"query": "summary", "cat": "short"},
    
    # Case Variations (10)
    {"query": "WHEN IS NEXT DATE", "cat": "uppercase"},
    {"query": "Brief About This Case", "cat": "titlecase"},
    {"query": "what TO DO next?", "cat": "mixed_case"},
    {"query": "   brief about case   ", "cat": "whitespace"},
    {"query": "next...date???", "cat": "punctuation"},
    {"query": "WHeN iS NeXt DaTe", "cat": "random_case"},
    {"query": "next date!!!", "cat": "exclamation"},
    {"query": "case???", "cat": "multiple_q"},
    {"query": "Brief.....", "cat": "dots"},
    {"query": "NEXT DATE PLEASE", "cat": "caps_polite"},
    
    # Complex Questions (10)
    {"query": "when is next hearing and what documents needed", "cat": "complex"},
    {"query": "brief about case and next steps", "cat": "complex"},
    {"query": "last order date and what was ordered", "cat": "complex"},
    {"query": "case status and upcoming deadlines", "cat": "complex"},
    {"query": "who is judge and when is hearing", "cat": "complex"},
    {"query": "what to file and when", "cat": "complex"},
    {"query": "parties involved and case type", "cat": "complex"},
    {"query": "filing date and current status", "cat": "complex"},
    {"query": "next date and preparation needed", "cat": "complex"},
    {"query": "case summary and recommended actions", "cat": "complex"},
    
    # Informal (10)
    {"query": "hey, when's the next court date?", "cat": "informal"},
    {"query": "yo tell me about this case", "cat": "informal"},
    {"query": "sup, what do I do next", "cat": "informal"},
    {"query": "can you gimme case summary", "cat": "informal"},
    {"query": "bro when is hearing", "cat": "informal"},
    {"query": "dude what's the case about", "cat": "informal"},
    {"query": "man tell me next steps", "cat": "informal"},
    {"query": "yo what's next", "cat": "informal"},
    {"query": "hey quick question - next date?", "cat": "informal"},
    {"query": "wassup with this case", "cat": "informal"},
    
    # Edge Cases (15)
    {"query": "", "cat": "empty"},
    {"query": " ", "cat": "space"},
    {"query": "?", "cat": "question"},
    {"query": "...", "cat": "dots_only"},
    {"query": "brief@#$%", "cat": "special"},
    {"query": "123456", "cat": "numbers"},
    {"query": "aaaaaaa", "cat": "repeated"},
    {"query": "xyz abc def", "cat": "gibberish"},
    {"query": "a", "cat": "single_char"},
    {"query": "brief brief brief brief", "cat": "repeated_word"},
    {"query": "!@#$%^&*()", "cat": "symbols"},
    {"query": "________", "cat": "underscores"},
    {"query": "????????", "cat": "many_q"},
    {"query": "!!!!!!!!", "cat": "many_exclaim"},
    {"query": ",,,,,,,,", "cat": "commas"},
]

async def test_ai_responses():
    """Run comprehensive AI tests."""
    print(f"\n{'='*100}")
    print(f"COMPREHENSIVE AI TEST SUITE - {len(TEST_SCENARIOS)} Scenarios")
    print(f"{'='*100}\n")
    
    # Login
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{BASE_URL}/api/v1/auth/login",
            data={"username": "testuser@lawgent.com", "password": "Test123!"},
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        )
        token = response.json()["access_token"]
        print("[OK] Logged in\n")
        
        # Get case
        response = await client.get(
            f"{BASE_URL}/api/v1/case-chats",
            headers={"Authorization": f"Bearer {token}"}
        )
        cases = response.json()
        case_id = cases[0]["id"]
        print(f"[OK] Testing on case: {cases[0]['title']}\n")
        
    results = []
    passed = 0
    failed = 0
    errors = 0
    
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    
    for i, scenario in enumerate(TEST_SCENARIOS, 1):
        query = scenario["query"]
        cat = scenario["cat"]
        
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"{BASE_URL}/api/v1/case-chats/{case_id}/messages",
                    json={"content": query},
                    headers=headers
                )
                
                if response.status_code == 200:
                    data = response.json()
                    content = data.get("ai_response", {}).get("content", "")
                    
                    # Check if response is valid
                    has_content = len(content.strip()) > 10
                    not_same = content.lower() != query.lower()
                    status = "PASS" if (has_content and not_same) else "FAIL"
                    
                    if status == "PASS":
                        passed += 1
                        icon = "[OK]"
                    else:
                        failed += 1
                        icon = "[FAIL]"
                        
                    results.append({
                        "query": query,
                        "category": cat,
                        "status": status,
                        "response": content[:100]
                    })
                else:
                    errors += 1
                    icon = "[ERR]"
                    results.append({
                        "query": query,
                        "category": cat,
                        "status": "ERROR",
                        "error": f"HTTP {response.status_code}"
                    })
                    
        except Exception as e:
            errors += 1
            icon = "[ERR]"
            results.append({
                "query": query,
                "category": cat,
                "status": "ERROR",
                "error": str(e)
            })
            
        # Print progress
        query_display = query[:50] if query else "(empty)"
        print(f"{icon} [{i:3d}/{len(TEST_SCENARIOS)}] {cat:15s} | {query_display}")
        
        await asyncio.sleep(0.05)
    
    # Summary
    total = len(TEST_SCENARIOS)
    pass_rate = (passed / total * 100) if total > 0 else 0
    
    print(f"\n{'='*100}")
    print(f"RESULTS SUMMARY")
    print(f"{'='*100}")
    print(f"Total:  {total}")
    print(f"Passed: {passed} ({pass_rate:.1f}%)")
    print(f"Failed: {failed}")
    print(f"Errors: {errors}")
    print(f"{'='*100}\n")
    
    # Category breakdown
    cats = {}
    for r in results:
        c = r["category"]
        if c not in cats:
            cats[c] = {"total": 0, "passed": 0}
        cats[c]["total"] += 1
        if r["status"] == "PASS":
            cats[c]["passed"] += 1
            
    print("Category Breakdown:")
    print(f"{'Category':<20} {'Total':>8} {'Passed':>8} {'Rate':>8}")
    print("-" * 50)
    for cat, stats in sorted(cats.items()):
        rate = (stats["passed"] / stats["total"] * 100) if stats["total"] > 0 else 0
        print(f"{cat:<20} {stats['total']:>8} {stats['passed']:>8} {rate:>7.1f}%")
        
    # Save results
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"ai_test_{timestamp}.json"
    with open(filename, "w", encoding="utf-8") as f:
        json.dump({"total": total, "passed": passed, "failed": failed, "errors": errors, "results": results}, f, indent=2, ensure_ascii=False)
    print(f"\n✓ Results saved to {filename}\n")

if __name__ == "__main__":
    asyncio.run(test_ai_responses())
