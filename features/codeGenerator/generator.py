"""
Code Generation Logic
---------------------
Orchestrates Playwright JavaScript code generation:
  1. Scans the target JS framework (page-objects/, tests/, fixtures/, config-data/).
  2. Analyzes conventions via LLM (selector patterns, class structure, imports).
  3. Generates spec + page-object JS code that fits seamlessly into the framework.
  4. Optionally saves files directly into the local repository.

No recording dependency.  JavaScript only.  DRY / POM / AAA enforced.
Works from both CLI/backend and Streamlit web UI.
"""
import json
import os
import re
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
CODE_CACHE_DIR = "codeGenerated"

# Expected subdirectories inside the JS Playwright framework
_PAGE_OBJ_DIR = "page-objects"
_TESTS_DIR = "tests"
_FIXTURES_DIR = "fixtures"
_CONFIG_DIR = "config-data"

# Max chars sent to LLM per code block
_MAX_CODE_CHARS = 50_000


# ============================================================================
# Cache helpers  (public API consumed by app.py — unchanged signatures)
# ============================================================================

def ensure_code_cache_dir():
    if not os.path.exists(CODE_CACHE_DIR):
        os.makedirs(CODE_CACHE_DIR, exist_ok=True)


def get_code_cache_file_path(test_case_id: str, ticket_id: str = None) -> str:
    ensure_code_cache_dir()
    safe_tc = test_case_id.replace("/", "_").replace("\\", "_").replace(" ", "_")
    if ticket_id:
        safe_tk = ticket_id.replace("/", "_").replace("\\", "_")
        return os.path.join(CODE_CACHE_DIR, f"{safe_tk}_{safe_tc}_code.json")
    return os.path.join(CODE_CACHE_DIR, f"{safe_tc}_code.json")


def load_cached_code(test_case_id: str, ticket_id: str = None) -> Optional[Dict]:
    path = get_code_cache_file_path(test_case_id, ticket_id)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:
            return None
    return None


def save_code_to_cache(
    test_case_id: str,
    test_case_title: str,
    ticket_id: str,
    code_data: Dict,
    formatted_code: Dict,
):
    try:
        ensure_code_cache_dir()
        path = get_code_cache_file_path(test_case_id, ticket_id)
        payload = {
            "test_case_id": test_case_id,
            "test_case_title": test_case_title,
            "ticket_id": ticket_id,
            "generated_date": datetime.now().isoformat(),
            "code": code_data,
            "formatted": formatted_code,
        }
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)
    except Exception as exc:
        print(f"Warning: Could not save code to cache: {exc}")


def get_all_cached_codes() -> List[Dict]:
    ensure_code_cache_dir()
    codes: List[Dict] = []
    try:
        for fname in os.listdir(CODE_CACHE_DIR):
            if fname.endswith("_code.json"):
                fpath = os.path.join(CODE_CACHE_DIR, fname)
                try:
                    with open(fpath, "r", encoding="utf-8") as fh:
                        codes.append(json.load(fh))
                except Exception:
                    continue
    except Exception:
        pass
    codes.sort(key=lambda x: x.get("generated_date", ""), reverse=True)
    return codes


def get_code_history_table_data(codes: List[Dict]) -> List[Dict]:
    table = []
    for c in codes:
        gd = c.get("generated_date", "")
        try:
            gd = datetime.fromisoformat(gd).strftime("%Y-%m-%d %H:%M")
        except Exception:
            gd = gd or "N/A"
        table.append({
            "Test Case ID": c.get("test_case_id", "N/A"),
            "Title": c.get("test_case_title", "N/A"),
            "Ticket ID": c.get("ticket_id", "N/A"),
            "Generated Date": gd,
        })
    return table


# ============================================================================
# Framework scanning  (JS-specific: .js files, page-objects/, tests/, etc.)
# ============================================================================

def _read_js_files(directory: str, max_files: int = 20, recursive: bool = False) -> Dict[str, str]:
    """Read .js files from *directory*.  If *recursive* walks subdirectories."""
    result: Dict[str, str] = {}
    if not directory or not os.path.isdir(directory):
        return result
    count = 0

    if recursive:
        for dirpath, _, filenames in os.walk(directory):
            for fname in sorted(filenames):
                if not fname.endswith(".js"):
                    continue
                fpath = os.path.join(dirpath, fname)
                try:
                    with open(fpath, "r", encoding="utf-8") as fh:
                        result[fpath] = fh.read()
                except Exception:
                    continue
                count += 1
                if count >= max_files:
                    return result
    else:
        for fname in sorted(os.listdir(directory)):
            if not fname.endswith(".js"):
                continue
            fpath = os.path.join(directory, fname)
            if not os.path.isfile(fpath):
                continue
            try:
                with open(fpath, "r", encoding="utf-8") as fh:
                    result[fpath] = fh.read()
            except Exception:
                continue
            count += 1
            if count >= max_files:
                break
    return result


def scan_framework(framework_path: str) -> Dict[str, Any]:
    """
    Scan a pantheon-regression-playwright style JS framework.

    Returns dict with keys:
      page_objects, tests, helpers, config, structure,
      page_objects_dir, tests_dir, portal_names
    """
    framework_path = os.path.normpath(framework_path)
    if not os.path.isdir(framework_path):
        raise FileNotFoundError(f"Framework path does not exist: {framework_path}")

    po_dir = os.path.join(framework_path, _PAGE_OBJ_DIR)
    tests_dir = os.path.join(framework_path, _TESTS_DIR)
    fixtures_dir = os.path.join(framework_path, _FIXTURES_DIR)
    config_dir = os.path.join(framework_path, _CONFIG_DIR)

    # Page objects: read from every portal subdirectory
    page_files: Dict[str, str] = {}
    portal_names: List[str] = []
    if os.path.isdir(po_dir):
        for item in sorted(os.listdir(po_dir)):
            sub = os.path.join(po_dir, item)
            if os.path.isdir(sub):
                portal_names.append(item)
                page_files.update(_read_js_files(sub, max_files=10))

    # Tests: read recursively (portal/module/spec.js)
    test_files = _read_js_files(tests_dir, max_files=15, recursive=True) if os.path.isdir(tests_dir) else {}

    # Helpers
    helper_files: Dict[str, str] = {}
    helpers_sub = os.path.join(fixtures_dir, "helpers") if os.path.isdir(fixtures_dir) else None
    if helpers_sub and os.path.isdir(helpers_sub):
        helper_files = _read_js_files(helpers_sub, max_files=5)

    # Config
    config_files = _read_js_files(config_dir, max_files=5) if os.path.isdir(config_dir) else {}

    # Lightweight directory tree (3 levels)
    tree_lines: List[str] = []
    for item in sorted(os.listdir(framework_path)):
        item_path = os.path.join(framework_path, item)
        if item.startswith(".") or item == "node_modules":
            continue
        tree_lines.append(f"  {item}/")
        if os.path.isdir(item_path):
            try:
                for sub in sorted(os.listdir(item_path))[:25]:
                    if sub.startswith("."):
                        continue
                    sub_path = os.path.join(item_path, sub)
                    tree_lines.append(f"    {sub}/")
                    if os.path.isdir(sub_path):
                        try:
                            for sub2 in sorted(os.listdir(sub_path))[:15]:
                                tree_lines.append(f"      {sub2}")
                        except PermissionError:
                            pass
            except PermissionError:
                pass

    return {
        "page_objects": page_files,
        "tests": test_files,
        "helpers": helper_files,
        "config": config_files,
        "structure": "\n".join(tree_lines),
        "page_objects_dir": po_dir if os.path.isdir(po_dir) else None,
        "tests_dir": tests_dir if os.path.isdir(tests_dir) else None,
        "portal_names": portal_names,
    }


def _combine_code(files: Dict[str, str], label: str = "File") -> str:
    parts = [f"// {label}: {p}\n{c}" for p, c in files.items()]
    combined = "\n\n".join(parts)
    if len(combined) > _MAX_CODE_CHARS:
        combined = combined[:_MAX_CODE_CHARS] + "\n\n// ... truncated ..."
    return combined


# ============================================================================
# Target path resolution  +  interactive fallback
# ============================================================================

def resolve_target_paths(
    framework_path: str,
    test_case_id: str,
    test_case_title: str,
    portal_names: List[str],
    page_objects_dir: Optional[str],
    tests_dir: Optional[str],
    prompt_fn: Optional[Callable] = None,
) -> Tuple[str, str]:
    """
    Determine where to save the page object and test spec file.

    *prompt_fn*: ``fn(question: str, options: list[str]) -> str``
    Used when the system can't auto-detect the correct portal/module.
    In Streamlit → st.selectbox callback.  In CLI → input() wrapper.
    When None the system picks the best guess silently.

    Returns (page_object_path, test_spec_path).
    """
    # --- pick portal ---
    portal = _pick_portal(test_case_title, portal_names, prompt_fn)

    # --- pick page object file ---
    portal_po_dir = os.path.join(page_objects_dir, portal) if page_objects_dir else None
    if portal_po_dir and os.path.isdir(portal_po_dir):
        existing_pages = [f for f in os.listdir(portal_po_dir) if f.endswith(".js")]
        best = _best_page_match(test_case_title, existing_pages)
        if best:
            page_path = os.path.join(portal_po_dir, best)
        elif prompt_fn and existing_pages:
            options = existing_pages + ["[Create new page object]"]
            choice = prompt_fn(
                f"Which page object should test '{test_case_title}' use?",
                options,
            )
            if choice == "[Create new page object]":
                slug = _title_to_camel(test_case_title)
                page_path = os.path.join(portal_po_dir, f"{slug}Page.js")
            else:
                page_path = os.path.join(portal_po_dir, choice)
        else:
            slug = _title_to_camel(test_case_title)
            page_path = os.path.join(portal_po_dir, f"{slug}Page.js")
    else:
        slug = _title_to_camel(test_case_title)
        page_path = os.path.join(
            framework_path, _PAGE_OBJ_DIR, portal, f"{slug}Page.js"
        )

    # --- pick test module folder ---
    portal_test_dir = os.path.join(tests_dir, portal) if tests_dir else None
    module_dir = portal_test_dir  # default: directly under portal

    if portal_test_dir and os.path.isdir(portal_test_dir):
        subdirs = [
            d for d in os.listdir(portal_test_dir)
            if os.path.isdir(os.path.join(portal_test_dir, d)) and not d.startswith(".")
        ]
        if subdirs:
            best_mod = _best_module_match(test_case_title, subdirs)
            if best_mod:
                module_dir = os.path.join(portal_test_dir, best_mod)
            elif prompt_fn:
                options = subdirs + ["[Create new module folder]"]
                choice = prompt_fn(
                    f"Which module folder should test '{test_case_title}' go into?",
                    options,
                )
                if choice == "[Create new module folder]":
                    mod_slug = _title_to_kebab_module(test_case_title)
                    module_dir = os.path.join(portal_test_dir, mod_slug)
                else:
                    module_dir = os.path.join(portal_test_dir, choice)
            else:
                module_dir = portal_test_dir
    else:
        module_dir = os.path.join(framework_path, _TESTS_DIR, portal)

    tc_id = test_case_id.replace("-", "").replace(" ", "")
    spec_slug = _title_to_kebab(test_case_title)
    test_path = os.path.join(module_dir, f"{tc_id}-{spec_slug}.spec.js")

    return page_path, test_path


def _pick_portal(
    title: str,
    portal_names: List[str],
    prompt_fn: Optional[Callable],
) -> str:
    """Pick the portal (e.g. work-portal, relay, client-portal) from title keywords."""
    title_lower = title.lower()
    keyword_map = {
        "work": "work-portal",
        "task": "work-portal",
        "offer": "work-portal",
        "relay": "relay",
        "client": "client-portal",
        "talent": "talent-portal",
        "legal": "legal-studio",
    }
    for kw, portal_prefix in keyword_map.items():
        if kw in title_lower:
            for pn in portal_names:
                if pn.startswith(portal_prefix) or portal_prefix in pn:
                    return pn

    # Fuzzy match on portal names
    best = _best_page_match(title, portal_names)
    if best:
        return best

    # Interactive fallback
    if prompt_fn and portal_names:
        return prompt_fn(
            f"Which portal does test '{title}' belong to?",
            portal_names,
        )

    # Default to first portal or generic
    return portal_names[0] if portal_names else "work-portal"


def _title_to_camel(title: str) -> str:
    """Convert title to camelCase slug for page object filenames."""
    words = re.findall(r"[a-zA-Z]+", title)
    if not words:
        return "newPage"
    result = words[0].lower() + "".join(w.capitalize() for w in words[1:])
    if len(result) > 40:
        result = result[:40]
    return result


def _title_to_kebab(title: str) -> str:
    """Convert title to kebab-case slug for spec filenames."""
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", title).strip("-").lower()
    slug = re.sub(r"-+", "-", slug)
    if len(slug) > 60:
        slug = slug[:60].rstrip("-")
    return slug


def _title_to_kebab_module(title: str) -> str:
    """Extract a short kebab-case module name from a title."""
    words = re.findall(r"[a-zA-Z]+", title.lower())
    # Skip common portal words to get the module-relevant words
    skip = {"work", "portal", "relay", "client", "talent", "legal", "studio", "test"}
    relevant = [w for w in words if w not in skip][:3]
    return "-".join(relevant) if relevant else "misc"


def _best_page_match(title: str, candidates: List[str]) -> Optional[str]:
    title_words = set(re.findall(r"[a-zA-Z]+", title.lower()))
    best, best_score = None, 0
    for name in candidates:
        name_words = set(re.findall(r"[a-zA-Z]+", name.lower().replace(".js", "")))
        score = len(title_words & name_words)
        if score > best_score:
            best_score = score
            best = name
    return best if best_score >= 2 else None


def _best_module_match(title: str, modules: List[str]) -> Optional[str]:
    title_words = set(re.findall(r"[a-zA-Z]+", title.lower()))
    best, best_score = None, 0
    for mod in modules:
        mod_words = set(re.findall(r"[a-zA-Z]+", mod.lower()))
        score = len(title_words & mod_words)
        if score > best_score:
            best_score = score
            best = mod
    return best if best_score >= 1 else None


# ============================================================================
# Core generation pipeline
# ============================================================================

def analyze_framework_with_llm(
    framework_path: str,
    model: str,
    provider: str = None,
) -> Dict:
    """
    Use the framework_analyzer agent to produce a structured analysis
    of the target JS framework.  Returns parsed JSON analysis dict.
    """
    from crewai import Crew, Process
    from .agent import create_framework_analyzer_agent
    from .task import create_analyze_framework_task

    scan = scan_framework(framework_path)

    agent = create_framework_analyzer_agent(model, provider)
    task = create_analyze_framework_task(
        agent=agent,
        framework_path=framework_path,
        page_object_code=_combine_code(scan["page_objects"], "PageObject"),
        test_file_code=_combine_code(scan["tests"], "TestSpec"),
        helper_code=_combine_code(scan["helpers"], "Helper"),
        config_code=_combine_code(scan["config"], "Config"),
    )

    crew = Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False)
    result = crew.kickoff()
    raw = str(result)

    parsed = _extract_json(raw)
    if parsed is None:
        return {"raw": raw, "error": "Could not parse framework analysis JSON"}
    return parsed


def generate_playwright_code(
    test_case_id: str,
    test_case_title: str,
    test_steps: List[str],
    expected_results: List[str],
    model: str,
    provider: str = None,
    framework_path: str = None,
    framework_analysis: str = None,
    target_page_path: str = "",
    target_test_path: str = "",
    preconditions: str = "",
    test_data: str = "",
    prompt_fn: Optional[Callable] = None,
) -> Dict:
    """
    Generate Playwright JS code for a test case.

    If *framework_path* is provided, scans it for conventions and existing code.
    If *framework_analysis* is already available it is reused (skips scan).

    Returns dict: success, code, raw, target_page_path, target_test_path.
    """
    try:
        from crewai import Crew, Process
        from .agent import create_code_generator_agent
        from .task import create_generate_playwright_code_task

        existing_page_code = ""
        if framework_path and os.path.isdir(framework_path):
            scan = scan_framework(framework_path)

            # Resolve target paths with interactive fallback
            if not target_page_path or not target_test_path:
                target_page_path, target_test_path = resolve_target_paths(
                    framework_path,
                    test_case_id,
                    test_case_title,
                    scan.get("portal_names", []),
                    scan.get("page_objects_dir"),
                    scan.get("tests_dir"),
                    prompt_fn=prompt_fn,
                )

            # Load existing page object for DRY checks
            if os.path.isfile(target_page_path):
                try:
                    with open(target_page_path, "r", encoding="utf-8") as fh:
                        existing_page_code = fh.read()
                except Exception:
                    pass

            # Analyze framework conventions if not already done
            if not framework_analysis:
                analysis = analyze_framework_with_llm(framework_path, model, provider)
                framework_analysis = json.dumps(analysis, indent=2)
        else:
            if not framework_analysis:
                framework_analysis = (
                    "No framework provided. Use standard Playwright JS conventions: "
                    "ES6 classes, const selectors object, test() from @playwright/test."
                )

        agent = create_code_generator_agent(model, provider)
        task = create_generate_playwright_code_task(
            agent=agent,
            test_case_id=test_case_id,
            test_case_title=test_case_title,
            test_steps=test_steps,
            expected_results=expected_results,
            framework_analysis=framework_analysis,
            existing_page_code=existing_page_code or "No existing page object.",
            target_page_path=target_page_path,
            target_test_path=target_test_path,
            preconditions=preconditions,
            test_data=test_data,
        )

        crew = Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False)
        result = crew.kickoff()
        raw_output = str(result)

        generated = _extract_json(raw_output)
        if not generated:
            return {
                "success": False,
                "error": "Failed to parse generated code JSON. Try again.",
                "raw": raw_output,
            }

        return {
            "success": True,
            "code": generated,
            "raw": raw_output,
            "target_page_path": target_page_path,
            "target_test_path": target_test_path,
        }

    except Exception as exc:
        return {"success": False, "error": f"Error generating code: {exc}", "raw": ""}


# ============================================================================
# File saving — writes into the actual framework repo
# ============================================================================

def save_generated_files(code_data: Dict, dry_run: bool = False) -> Dict[str, str]:
    """
    Write generated code to the target framework repository.
    Returns dict mapping logical name -> file path written.
    """
    written: Dict[str, str] = {}

    page_obj = code_data.get("page_object", {})
    test_file = code_data.get("test_file", {})

    # --- page object ---
    page_path = page_obj.get("file_path", "")
    if page_path:
        is_new = page_obj.get("is_new_file", False)
        new_selectors = page_obj.get("new_selectors", "").strip()
        new_methods = page_obj.get("new_methods", "").strip()

        if not dry_run and (new_selectors or new_methods or is_new):
            os.makedirs(os.path.dirname(page_path), exist_ok=True)

            if is_new or not os.path.isfile(page_path):
                content = _build_new_page_file(
                    page_obj.get("class_name", "NewPage"),
                    new_selectors,
                    new_methods,
                    page_path,
                )
                with open(page_path, "w", encoding="utf-8") as fh:
                    fh.write(content)
            else:
                _append_to_page_file(page_path, new_selectors, new_methods)

            written["page_object"] = page_path

    # --- test spec ---
    test_path = test_file.get("file_path", "")
    test_code = test_file.get("code", "").strip()
    if test_path and test_code and not dry_run:
        os.makedirs(os.path.dirname(test_path), exist_ok=True)
        with open(test_path, "w", encoding="utf-8") as fh:
            fh.write(test_code)
        written["test_file"] = test_path

    return written


def _build_new_page_file(
    class_name: str,
    selectors: str,
    methods: str,
    file_path: str,
) -> str:
    """Scaffold a new JS page object file matching the framework pattern."""
    # Derive selector object name from class_name  (WorkTaskPage -> workTaskPageSelectors)
    sel_name = class_name[0].lower() + class_name[1:] + "Selectors"

    lines = [
        '"use strict";',
        "",
        'import { expect } from "@playwright/test";',
        'import { dataConfig } from "../../config-data/data-config.js";',
        'import BasePage from "../base-page/basePage.js";',
        "",
        f"const {sel_name} = {{",
    ]
    if selectors:
        for line in selectors.splitlines():
            stripped = line.strip()
            if stripped:
                lines.append(f"    {stripped}")
    lines.append("};")
    lines.append("")
    lines.append(f"export default class {class_name} {{")
    lines.append("    constructor(page) {")
    lines.append("        this.page = page;")
    lines.append("    }")
    lines.append("")
    if methods:
        for line in methods.splitlines():
            lines.append(f"    {line}" if line.strip() else "")
    lines.append("}")
    lines.append("")
    return "\n".join(lines)


def _append_to_page_file(file_path: str, new_selectors: str, new_methods: str):
    """Append new selectors and methods to an existing page object .js file."""
    try:
        with open(file_path, "r", encoding="utf-8") as fh:
            content = fh.read()
    except Exception:
        return

    modified = False

    # Insert new selectors before the closing }; of the selectors object
    if new_selectors:
        # Find the selectors object closing — the pattern "};  (before export default class)"
        # We look for the FIRST  "};" that comes before "export default class"
        class_match = re.search(r"export\s+default\s+class", content)
        if class_match:
            # Find the last "};" before the class declaration
            before_class = content[: class_match.start()]
            last_closing = before_class.rfind("};")
            if last_closing != -1:
                insert_lines = []
                for line in new_selectors.splitlines():
                    stripped = line.strip()
                    if stripped:
                        insert_lines.append(f"    // --- auto-generated ---\n    {stripped}")
                insert_block = "\n".join(insert_lines) + "\n"
                content = content[:last_closing] + insert_block + content[last_closing:]
                modified = True

    # Insert new methods before the final closing } of the class
    if new_methods:
        last_brace = content.rfind("}")
        if last_brace != -1:
            insert_lines = ["\n    // --- auto-generated methods ---"]
            for line in new_methods.splitlines():
                insert_lines.append(f"    {line}" if line.strip() else "")
            insert_block = "\n".join(insert_lines) + "\n"
            content = content[:last_brace] + insert_block + content[last_brace:]
            modified = True

    if modified:
        with open(file_path, "w", encoding="utf-8") as fh:
            fh.write(content)


# ============================================================================
# JSON extraction from LLM output
# ============================================================================

def _extract_json(raw: str) -> Optional[Dict]:
    for marker in ("```json", "```"):
        if marker in raw:
            start = raw.find(marker) + len(marker)
            end = raw.find("```", start)
            if end > start:
                candidate = raw[start:end].strip()
                if candidate.startswith("json"):
                    candidate = candidate[4:].strip()
                parsed = _try_parse(candidate)
                if parsed is not None:
                    return parsed

    start = raw.find("{")
    end = raw.rfind("}") + 1
    if start >= 0 and end > start:
        parsed = _try_parse(raw[start:end])
        if parsed is not None:
            return parsed
    return None


def _try_parse(text: str) -> Optional[Dict]:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        try:
            cleaned = re.sub(r",\s*([}\]])", r"\1", text)
            return json.loads(cleaned)
        except Exception:
            return None


# ============================================================================
# Display formatting  (consumed by app.py)
# ============================================================================

def format_code_for_display(code_dict: Dict) -> Dict[str, str]:
    """
    Format generated code for display in the Streamlit UI.
    Supports new structure (page_object/test_file) and legacy fallback.
    """
    page_obj = code_dict.get("page_object", {})
    test_file = code_dict.get("test_file", {})

    if page_obj or test_file:
        return {
            "page_object_path": page_obj.get("file_path", ""),
            "page_class_name": page_obj.get("class_name", ""),
            "new_selectors": page_obj.get("new_selectors", ""),
            "new_methods": page_obj.get("new_methods", ""),
            "is_new_file": page_obj.get("is_new_file", False),
            "test_file_path": test_file.get("file_path", ""),
            "test_code": test_file.get("code", ""),
            "reused_selectors": code_dict.get("summary", {}).get("reused_selectors", []),
            "reused_methods": code_dict.get("summary", {}).get("reused_methods", []),
            "new_selector_names": code_dict.get("summary", {}).get("new_selectors", []),
            "new_method_names": code_dict.get("summary", {}).get("new_methods", []),
        }

    # Legacy fallback for old cached data
    return {
        "locators_javascript": code_dict.get("locators", {}).get("javascript", ""),
        "reusable_functions_javascript": code_dict.get("reusable_functions", {}).get("javascript", ""),
        "test_functions_javascript": code_dict.get("test_functions", {}).get("javascript", ""),
        "cursor_prompt": code_dict.get("cursor_prompt", ""),
    }


# ============================================================================
# High-level entry point  (called by app.py and CLI)
# ============================================================================

def handle_generate_code(
    test_case_id: str,
    test_case_title: str,
    test_steps: List[str],
    expected_results: List[str],
    provider: str,
    model: str,
    first_name: str = "",
    last_name: str = "",
    ticket_id: str = None,
    framework_path: str = None,
    framework_analysis: str = None,
    target_page_path: str = "",
    target_test_path: str = "",
    preconditions: str = "",
    test_data: str = "",
    prompt_fn: Optional[Callable] = None,
    auto_save: bool = False,
    # Legacy param — ignored, kept for backwards compat
    recorded_flow_json: str = None,
) -> Dict:
    """
    Handle a code generation request end-to-end.

    New vs old API additions:
      framework_path   – local path to pantheon-regression-playwright repo
      framework_analysis – pre-computed analysis JSON string (optional)
      target_page_path / target_test_path – explicit paths (optional, auto-resolved)
      preconditions / test_data – extra context from the test case
      prompt_fn – interactive callback for ambiguous portal/module mapping
      auto_save – if True, write files to the framework repo immediately
    """
    if not test_case_id or not test_case_title:
        return {"success": False, "error": "Test case ID and title are required."}
    if not test_steps:
        return {"success": False, "error": "Test steps are required to generate code."}

    # Cache check
    cached = load_cached_code(test_case_id, ticket_id)
    if cached:
        return {
            "success": True,
            "code": cached.get("code", {}),
            "formatted": cached.get("formatted", {}),
            "cached": True,
        }

    result = generate_playwright_code(
        test_case_id=test_case_id,
        test_case_title=test_case_title,
        test_steps=test_steps,
        expected_results=expected_results,
        model=model,
        provider=provider,
        framework_path=framework_path,
        framework_analysis=framework_analysis,
        target_page_path=target_page_path,
        target_test_path=target_test_path,
        preconditions=preconditions,
        test_data=test_data,
        prompt_fn=prompt_fn,
    )

    if result["success"]:
        formatted = format_code_for_display(result["code"])
        result["formatted"] = formatted

        if ticket_id:
            save_code_to_cache(
                test_case_id=test_case_id,
                test_case_title=test_case_title,
                ticket_id=ticket_id,
                code_data=result["code"],
                formatted_code=formatted,
            )

        if auto_save and result.get("code"):
            try:
                written = save_generated_files(result["code"])
                result["written_files"] = written
            except Exception as exc:
                result["save_error"] = str(exc)

    return result
