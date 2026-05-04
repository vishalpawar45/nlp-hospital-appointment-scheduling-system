"""
Multilingual RAG Service using MarianMT + GROQ
Translate -> Process -> Translate loop
"""
import os
import torch
from transformers import MarianMTModel, MarianTokenizer
from functools import lru_cache

# Cache loaded models to avoid reloading every request
_translation_cache = {}

def get_translator(model_name: str):
    if model_name not in _translation_cache:
        print(f"Loading translation model: {model_name}")
        try:
            tokenizer = MarianTokenizer.from_pretrained(model_name)
            model = MarianMTModel.from_pretrained(model_name)
            _translation_cache[model_name] = (tokenizer, model)
            print(f"Loaded: {model_name}")
        except Exception as e:
            print(f"Failed to load {model_name}: {e}")
            _translation_cache[model_name] = None
    return _translation_cache[model_name]

def translate_text(text: str, model_name: str) -> str:
    """Translate text using MarianMT model"""
    result = get_translator(model_name)
    if result is None:
        return text  # fallback: return original
    tokenizer, model = result
    try:
        inputs = tokenizer(text, return_tensors="pt", padding=True, truncation=True, max_length=512)
        with torch.no_grad():
            translated = model.generate(**inputs)
        return tokenizer.decode(translated[0], skip_special_tokens=True)
    except Exception as e:
        print(f"Translation error: {e}")
        return text

TRANSLATION_MODELS = {
    "HI": {
        "to_en": "Helsinki-NLP/opus-mt-hi-en",
        "from_en": "Helsinki-NLP/opus-mt-en-hi"
    },
    "MR": {
        "to_en": "Helsinki-NLP/opus-mt-mul-en",
        "from_en": "Helsinki-NLP/opus-mt-en-mul"
    }
}

def to_english(text: str, language: str) -> str:
    """Translate any language to English"""
    if language == "EN":
        return text
    models = TRANSLATION_MODELS.get(language)
    if not models:
        return text
    return translate_text(text, models["to_en"])

def from_english(text: str, language: str) -> str:
    """Translate English response back to user language"""
    if language == "EN":
        return text
    models = TRANSLATION_MODELS.get(language)
    if not models:
        return text
    return translate_text(text, models["from_en"])

def get_groq_response(prompt: str, system: str) -> str:
    """Get response from GROQ"""
    from backend.services.llm import get_llm_model
    from langchain_core.messages import HumanMessage, SystemMessage
    try:
        model = get_llm_model().get_model()
        messages = [
            SystemMessage(content=system),
            HumanMessage(content=prompt)
        ]
        response = model.invoke(messages)
        return response.content
    except Exception as e:
        print(f"GROQ error: {e}")
        return "I'm having trouble responding right now. Please try again."

def multilingual_chat(
    user_message: str,
    language: str,
    system_prompt: str
) -> str:
    """
    Full translate -> process -> translate loop
    1. Translate user message to English
    2. Get GROQ response in English
    3. Translate response back to user language
    """
    # Step 1: Translate input to English
    english_input = to_english(user_message, language)
    print(f"[{language}] User: {user_message}")
    print(f"[{'EN'}] Translated: {english_input}")

    # Step 2: Get GROQ response in English
    english_response = get_groq_response(english_input, system_prompt)
    print(f"[{'EN'}] Response: {english_response[:100]}...")

    # Step 3: Translate response back to user language
    final_response = from_english(english_response, language)
    print(f"[{language}] Final: {final_response[:100]}...")

    return final_response
