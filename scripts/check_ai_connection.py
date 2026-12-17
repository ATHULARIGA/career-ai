import os
import sys

# Ensure the app root is in PYTHONPATH
sys.path.append(os.getcwd())

from services.resume.scoring import SYSTEM_PROMPT, build_evaluation_prompt, call_ai_with_fallback, get_ai_providers


def check_ai_health():
    print("🤖 ResuMate AI Connection Health Check")
    print("======================================")
    
    # 1. Validate environment
    if not get_ai_providers():
        print("❌ Error: No review provider is configured.")
        print("   Please check your .env file and ensure it is populated.")
        sys.exit(1)
        
    print("✅ API Key found in environment.")
    
    # 2. Test Live Connection
    print("\nTesting the configured review providers...")
    sample = "Worked on improving database performance."
    user_prompt = build_evaluation_prompt(sample, "SQL", "Data Analyst", "Mid-Level", "US")
    
    try:
        # call_ai_with_fallback will try multiple models
        res = call_ai_with_fallback(SYSTEM_PROMPT, user_prompt)
        if not any(item["snippet"] == sample for item in res["evidence"]):
            raise ValueError("Provider returned no grounded coaching.")
        print("\n✅ AI Connection Succeeded!")
        print(f"Sample response keys found: {list(res.keys())}")
        print("\n🎉 Health Check Passed!")
        
    except Exception as e:
        print(f"\n❌ Connection Failed: {type(e).__name__}")
        print("\nTroubleshooting Tips:")
        print("- Verify your key starts with `sk-or-` if using OpenRouter.")
        print("- Check if you are behind a corporate firewall/VPN.")
        print("- Verify network access to your provider from this terminal.")
        sys.exit(1)

if __name__ == "__main__":
    check_ai_health()
