"""
app/services/ai/__init__.py
AI services module.
Provides AI-powered features using Groq or Claude.
"""

from app.services.ai.client import AIClient

__all__ = ["AIClient"]