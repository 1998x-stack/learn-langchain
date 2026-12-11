"""S01: raw JSON request/response, deliberately no ChatModel."""
import argparse
import json
import os
from mini_langchain.models.openai import raw_completion

def fixture_transport(url, headers, payload, timeout):
    return {"choices": [{"message": {"content": "A model maps messages to a response."},
                         "finish_reason": "stop"}]}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    response = raw_completion(
        api_key=os.getenv("DEEPSEEK_API_KEY", "") if args.live else "fixture-key",
        base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        model=os.getenv("DEEPSEEK_MODEL", "deepseek-flash"),
        messages=[{"role": "user", "content": "Explain a chat model in one sentence."}],
        timeout=float(os.getenv("REQUEST_TIMEOUT", "60")),
        **({} if args.live else {"transport": fixture_transport}),
    )
    print("mode:", "live" if args.live else "fixture (not inference)")
    print(json.dumps(response["choices"][0]["message"], ensure_ascii=False))
    if response.get("usage"):
        print("usage:", response["usage"])

if __name__ == "__main__":
    main()
