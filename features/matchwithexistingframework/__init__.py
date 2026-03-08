"""
Match With Existing Framework Module
-----------------------------------
Validates generated code against existing Playwright framework
and suggests only missing functions and locators.
"""

from .generator import handle_match_with_framework

__all__ = ['handle_match_with_framework']

