"""
Internationalization (i18n) Module
"""

import json
import os
from typing import Dict, Any
from app.core.config import settings


# Global translations storage
_translations: Dict[str, Dict[str, Any]] = {}


def load_translations():
    """Load all translation files"""
    global _translations

    # Get the project root directory (two levels up from this file)
    current_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(os.path.dirname(current_dir))
    locales_dir = os.path.join(project_root, "locales")

    if not os.path.exists(locales_dir):
        print(f"⚠️ Locales directory not found: {locales_dir}")
        return
    
    for lang in settings.SUPPORTED_LANGUAGES:
        locale_file = os.path.join(locales_dir, f"{lang}.json")
        if os.path.exists(locale_file):
            try:
                with open(locale_file, 'r', encoding='utf-8') as f:
                    _translations[lang] = json.load(f)
                print(f"✅ Loaded translations for: {lang}")
            except Exception as e:
                print(f"❌ Error loading translations for {lang}: {e}")
        else:
            print(f"⚠️ Translation file not found: {locale_file}")


def setup_i18n():
    """Setup internationalization"""
    print("🌍 Setting up internationalization...")
    load_translations()
    print("✅ Internationalization setup complete")


def get_translation(key: str, lang: str = None) -> str:
    """
    Get translation for a key in the specified language
    
    Args:
        key: Translation key (supports dot notation for nested keys)
        lang: Language code (defaults to DEFAULT_LANGUAGE)
    
    Returns:
        Translated string or the key itself if translation not found
    """
    if lang is None:
        lang = settings.DEFAULT_LANGUAGE
    
    if lang not in _translations:
        # Fallback to default language
        lang = settings.DEFAULT_LANGUAGE
        if lang not in _translations:
            return key
    
    # Support dot notation for nested keys
    keys = key.split('.')
    value = _translations[lang]
    
    try:
        for k in keys:
            value = value[k]
        return str(value)
    except (KeyError, TypeError):
        # Fallback to English if key not found
        if lang != "en-US" and "en-US" in _translations:
            try:
                value = _translations["en-US"]
                for k in keys:
                    value = value[k]
                return str(value)
            except (KeyError, TypeError):
                pass

        # Return the key itself if no translation found
        return key


def get_available_languages() -> Dict[str, str]:
    """Get available languages with their display names"""
    return {
        "en-US": get_translation("language.english", "en-US"),
        "pt-BR": get_translation("language.portuguese", "pt-BR")
    }


def format_translation(key: str, lang: str = None, **kwargs) -> str:
    """
    Get translation and format it with provided arguments
    
    Args:
        key: Translation key
        lang: Language code
        **kwargs: Format arguments
    
    Returns:
        Formatted translated string
    """
    translation = get_translation(key, lang)
    try:
        return translation.format(**kwargs)
    except (KeyError, ValueError):
        return translation

