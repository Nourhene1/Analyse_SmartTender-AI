# app/services/ai/llm_provider.py
import os
from .groq_service import call_groq


def call_llm_with_fallback(messages: list, temperature: float = 0.0, max_tokens: int = 4000) -> dict:
    """
    Call LLM with automatic fallback:
    1. Try Groq (fast, free)
    2. Fallback to OpenAI if Groq fails
    """
    
    # Try Groq first
    try:
        print("🚀 Using Groq...")
        response = call_groq(messages, temperature=temperature, max_tokens=max_tokens)
        return response
    except Exception as e:
        error_msg = str(e)
        
        # If rate limit or error, try OpenAI
        if "429" in error_msg or "rate" in error_msg.lower():
            print(f"⚠️ Groq rate limited, switching to OpenAI...")
        else:
            print(f"⚠️ Groq error, switching to OpenAI...")
        
        return call_openai(messages, temperature=temperature, max_tokens=max_tokens)


def call_openai(messages: list, temperature: float = 0.0, max_tokens: int = 4000) -> dict:
    """Call OpenAI API as fallback"""
    try:
        import openai
        
        openai_key = os.getenv("OPENAI_API_KEY")
        if not openai_key:
            raise Exception("⚠️ OPENAI_API_KEY not configured. Add to .env file.")
        
        print("🤖 Calling OpenAI GPT-4o-mini...")
        
        client = openai.OpenAI(api_key=openai_key)
        
        response = client.chat.completions.create(
            model="gpt-4o-mini",  # Fast and affordable
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens
        )
        
        print("✅ OpenAI succeeded")
        
        # Convert to Groq-compatible format
        return {
            'choices': [{
                'message': {
                    'content': response.choices[0].message.content
                }
            }]
        }
    except ImportError:
        raise Exception("OpenAI not installed. Run: pip install openai --break-system-packages")
    except Exception as e:
        raise Exception(f"OpenAI API error: {str(e)}")