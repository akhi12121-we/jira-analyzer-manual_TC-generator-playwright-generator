"""
Code Generation Feature
-----------------------
Agent and task for generating Playwright JavaScript code from test cases.
Framework-aware: scans target JS repo for POM conventions, enforces DRY/AAA.
"""
from .agent import (
    create_code_generator_agent,
    create_framework_analyzer_agent,
)
from .task import (
    create_generate_playwright_code_task,
    create_analyze_framework_task,
)
from .generator import (
    generate_playwright_code,
    handle_generate_code,
    format_code_for_display,
    save_code_to_cache,
    load_cached_code,
    get_all_cached_codes,
    get_code_history_table_data,
    scan_framework,
    analyze_framework_with_llm,
    save_generated_files,
    resolve_target_paths,
)

__all__ = [
    "create_code_generator_agent",
    "create_framework_analyzer_agent",
    "create_generate_playwright_code_task",
    "create_analyze_framework_task",
    "generate_playwright_code",
    "handle_generate_code",
    "format_code_for_display",
    "save_code_to_cache",
    "load_cached_code",
    "get_all_cached_codes",
    "get_code_history_table_data",
    "scan_framework",
    "analyze_framework_with_llm",
    "save_generated_files",
    "resolve_target_paths",
]
