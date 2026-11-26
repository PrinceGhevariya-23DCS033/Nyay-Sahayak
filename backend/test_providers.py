import os
from dotenv import load_dotenv
load_dotenv('d:/ai-legal-assistant-repaired-working/ai-legal-assistant/backend/.env')
import httpx

key = os.environ.get('OPENROUTER_API_KEY')
hf_token = os.environ.get('HF_API_TOKEN')

# Test OpenRouter free models that actually return content
for model in ['google/gemma-4-31b-it:free', 'qwen/qwen3.8-27b:free', 'nvidia/nemotron-3.5-lightning:free']:
    try:
        resp = httpx.post(
            'https://openrouter.ai/api/v1/chat/completions',
            headers={
                'Authorization': f'Bearer {key}',
                'Content-Type': 'application/json',
                'HTTP-Referer': 'http://localhost:8000',
                'X-Title': 'NyaySahayak'
            },
            json={
                'model': model,
                'messages': [{'role': 'user', 'content': 'Say hi briefly'}],
                'max_tokens': 20
            },
            timeout=15
        )
        d = resp.json()
        if 'error' in d:
            print(f'{model}: API ERROR {d.get("error", {}).get("message", d)}')
        else:
            choices = d.get('choices', [{}])
            content = (choices[0].get('message') or {}).get('content') if choices else None
            print(f'{model}: OK -> {repr(content)}')
    except Exception as e:
        print(f'{model}: EXCEPTION {type(e).__name__}: {e}')

# Test HF new API
print('\n--- HuggingFace InferenceClient (new api_key style) ---')
from huggingface_hub import InferenceClient
for model in ['meta-llama/Llama-3.1-8B-Instruct', 'Qwen/Qwen2.5-7B-Instruct']:
    try:
        client = InferenceClient(api_key=hf_token)
        comp = client.chat.completions.create(
            model=model,
            messages=[{'role': 'user', 'content': 'Say hi briefly'}],
            max_tokens=20
        )
        content = comp.choices[0].message.content
        print(f'{model}: OK -> {repr(content)}')
    except Exception as e:
        print(f'{model}: FAILED {type(e).__name__}: {e}')
