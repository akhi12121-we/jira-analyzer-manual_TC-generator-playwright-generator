"""
Framework Matching Generator
----------------------------
Orchestrates the framework matching process.
"""

import os
import json
from typing import Dict, Optional
from crewai import Crew, Process

from .agent import create_framework_matcher_agent
from .task import create_match_with_framework_task


def scan_framework_directory(framework_path: str, portal_name: str = None) -> Dict[str, str]:
    """
    Scan the framework directory for page class files.
    
    Structure: {framework_path}/pantheon-regression-playwright/page-objects/{portal_name}/*.js
    
    Args:
        framework_path: Root path (can be up to AutomationRepo or include pantheon-regression-playwright)
        portal_name: Portal name (optional, will search all portals if not provided)
        
    Returns:
        Dict mapping file paths to their content
    """
    # Normalize path for both Mac and Windows
    framework_path = os.path.normpath(framework_path)
    
    # Auto-detect pantheon-regression-playwright path
    # If path ends with pantheon-regression-playwright, use it directly
    if framework_path.endswith("pantheon-regression-playwright"):
        base_path = framework_path
    elif "pantheon-regression-playwright" in framework_path:
        # Extract up to pantheon-regression-playwright
        parts = framework_path.split(os.sep)
        if "pantheon-regression-playwright" in parts:
            idx = parts.index("pantheon-regression-playwright")
            base_path = os.sep.join(parts[:idx+1])
        else:
            base_path = framework_path
    else:
        # Try to append pantheon-regression-playwright
        if framework_path.endswith(os.sep) or framework_path.endswith("/"):
            base_path = os.path.join(framework_path.rstrip(os.sep).rstrip("/"), "pantheon-regression-playwright")
        else:
            base_path = os.path.join(framework_path, "pantheon-regression-playwright")
    
    # Get page-objects path
    page_objects_path = os.path.join(base_path, "page-objects")
    
    import sys
    from datetime import datetime
    def log_scan(message):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{timestamp}] [SCAN] {message}", flush=True)
        sys.stdout.flush()
    
    log_scan(f"Scanning directory: {page_objects_path}")
    
    if not os.path.exists(page_objects_path):
        log_scan(f"❌ Path does not exist: {page_objects_path}")
        return {}
    
    files_content = {}
    file_count = 0
    
    # If specific portal is provided, scan only that portal
    if portal_name:
        portal_dir = os.path.join(page_objects_path, portal_name)
        log_scan(f"Scanning specific portal: {portal_name}")
        if os.path.isdir(portal_dir):
            # Scan all .js files in the portal directory
            try:
                files = [f for f in os.listdir(portal_dir) if f.endswith('.js')]
                log_scan(f"Found {len(files)} JS files in {portal_name}")
                for file in files:
                    js_file = os.path.join(portal_dir, file)
                    try:
                        log_scan(f"Reading file {file_count + 1}/{len(files)}: {file}")
                        with open(js_file, 'r', encoding='utf-8') as f:
                            content = f.read()
                            files_content[js_file] = content
                            file_count += 1
                            log_scan(f"✅ Read {file} ({len(content)} chars)")
                    except Exception as e:
                        log_scan(f"❌ Error reading {js_file}: {e}")
            except Exception as e:
                log_scan(f"❌ Error scanning portal {portal_name}: {e}")
    else:
        # Scan all portals in page-objects folder
        # Pattern: page-objects/{portal_name}/*.js (all JS files in portal folder)
        if os.path.isdir(page_objects_path):
            try:
                items = os.listdir(page_objects_path)
                portals = [item for item in items if os.path.isdir(os.path.join(page_objects_path, item))]
                log_scan(f"Found {len(portals)} portals to scan")
                for portal_idx, item in enumerate(portals, 1):
                    portal_dir = os.path.join(page_objects_path, item)
                    log_scan(f"Scanning portal {portal_idx}/{len(portals)}: {item}")
                    # Check if it's a directory (portal folder)
                    if os.path.isdir(portal_dir):
                        # Scan all .js files in this portal directory
                        try:
                            files = [f for f in os.listdir(portal_dir) if f.endswith('.js')]
                            log_scan(f"  Found {len(files)} JS files in {item}")
                            for file_idx, file in enumerate(files, 1):
                                js_file = os.path.join(portal_dir, file)
                                try:
                                    log_scan(f"  Reading {file_idx}/{len(files)}: {file}")
                                    with open(js_file, 'r', encoding='utf-8') as f:
                                        content = f.read()
                                        files_content[js_file] = content
                                        file_count += 1
                                        log_scan(f"  ✅ Read {file} ({len(content)} chars)")
                                except Exception as e:
                                    log_scan(f"  ❌ Error reading {js_file}: {e}")
                        except Exception as e:
                            log_scan(f"  ❌ Error scanning portal {item}: {e}")
            except PermissionError:
                log_scan(f"❌ Permission denied accessing: {page_objects_path}")
            except Exception as e:
                log_scan(f"❌ Error scanning directory: {e}")
    
    log_scan(f"✅ Scan complete. Total files read: {file_count}")
    return files_content


def _load_js_from_cached_file(test_case_id: Optional[str], ticket_id: Optional[str] = None) -> Optional[str]:
    """
    Attempt to load JavaScript code for a test case from cached JSON files in codeGenerated/.
    Looks for files like *<test_case_id>*code.json or any JSON containing formatted JavaScript code.
    """
    import sys
    from datetime import datetime
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] [CACHE] Loading from cache (test_case_id={test_case_id}, ticket_id={ticket_id})", flush=True)
    sys.stdout.flush()
    
    code_dir = "codeGenerated"
    if not os.path.isdir(code_dir):
        print(f"[{timestamp}] [CACHE] ❌ Cache directory does not exist: {code_dir}", flush=True)
        sys.stdout.flush()
        return None

    patterns = []
    if ticket_id:
        patterns.append(f"*{ticket_id}*code*.json")
        patterns.append(f"*{ticket_id}*.json")
    if test_case_id:
        patterns.append(f"*{test_case_id}*code*.json")
        patterns.append(f"*{test_case_id}*.json")
    # Broad fallback
    patterns.append("*.json")
    
    print(f"[{timestamp}] [CACHE] Searching with {len(patterns)} patterns", flush=True)
    sys.stdout.flush()

    def _combine_js_from_json(data: Dict) -> Optional[str]:
        """Extract JavaScript code directly from JSON without recursion."""
        code_parts = []
        
        # Try both 'code' and 'formatted' structures, and also direct structure
        # Check formatted first (what's in session state)
        if isinstance(data.get("formatted"), dict):
            formatted = data["formatted"]
            if formatted.get("locators_javascript"):
                code_parts.append("// Locators:")
                code_parts.append(formatted["locators_javascript"])
            if formatted.get("reusable_functions_javascript"):
                code_parts.append("\n// Reusable Functions:")
                code_parts.append(formatted["reusable_functions_javascript"])
            if formatted.get("test_functions_javascript"):
                code_parts.append("\n// Test Functions:")
                code_parts.append(formatted["test_functions_javascript"])
        
        # Check 'code' structure (from cached files)
        if not code_parts and isinstance(data.get("code"), dict):
            code = data["code"]
            if isinstance(code.get("locators"), dict):
                js_locators = code["locators"].get("javascript", "")
                if js_locators:
                    code_parts.append("// Locators:")
                    code_parts.append(js_locators)
            if isinstance(code.get("reusable_functions"), dict):
                js_functions = code["reusable_functions"].get("javascript", "")
                if js_functions:
                    code_parts.append("\n// Reusable Functions:")
                    code_parts.append(js_functions)
            if isinstance(code.get("test_functions"), dict):
                js_test_functions = code["test_functions"].get("javascript", "")
                if js_test_functions:
                    code_parts.append("\n// Test Functions:")
                    code_parts.append(js_test_functions)
        
        # Check direct structure (if code/formatted don't exist)
        if not code_parts:
            if isinstance(data.get("locators"), dict):
                js_locators = data["locators"].get("javascript", "")
                if js_locators:
                    code_parts.append("// Locators:")
                    code_parts.append(js_locators)
            if isinstance(data.get("reusable_functions"), dict):
                js_functions = data["reusable_functions"].get("javascript", "")
                if js_functions:
                    code_parts.append("\n// Reusable Functions:")
                    code_parts.append(js_functions)
            if isinstance(data.get("test_functions"), dict):
                js_test_functions = data["test_functions"].get("javascript", "")
                if js_test_functions:
                    code_parts.append("\n// Test Functions:")
                    code_parts.append(js_test_functions)
        
        combined = "\n".join(code_parts).strip()
        return combined if combined else None

    import glob
    file_count = 0
    
    for pattern_idx, pattern in enumerate(patterns, 1):
        print(f"[{timestamp}] [CACHE] Trying pattern {pattern_idx}/{len(patterns)}: {pattern}", flush=True)
        sys.stdout.flush()
        matches = glob.glob(os.path.join(code_dir, pattern))
        print(f"[{timestamp}] [CACHE]   Found {len(matches)} files matching pattern", flush=True)
        sys.stdout.flush()
        
        for path in matches:
            file_count += 1
            try:
                print(f"[{timestamp}] [CACHE]   Reading file {file_count}: {os.path.basename(path)}", flush=True)
                sys.stdout.flush()
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                js = _combine_js_from_json(data)
                if js:
                    print(f"[{timestamp}] [CACHE] ✅ Found valid code in {os.path.basename(path)}", flush=True)
                    sys.stdout.flush()
                    return js
            except Exception as e:
                print(f"[{timestamp}] [CACHE]   ⚠️ Error reading {os.path.basename(path)}: {e}", flush=True)
                sys.stdout.flush()
                continue
    
    print(f"[{timestamp}] [CACHE] ❌ No valid cached code found after checking {file_count} files", flush=True)
    sys.stdout.flush()
    return None


def extract_generated_code_for_comparison(
    generated_code_json: Dict,
    allow_empty: bool = True,
    test_case_id: Optional[str] = None,
    ticket_id: Optional[str] = None
) -> str:
    """
    Extract JavaScript code from generated code JSON for comparison.
    
    Args:
        generated_code_json: Generated code dictionary
        allow_empty: If False, will try cache fallback when empty
        test_case_id: Optional test case id to locate cached file
        
    Returns:
        Combined JavaScript code string
    """
    import sys
    from datetime import datetime
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] [EXTRACT] Starting code extraction (allow_empty={allow_empty})", flush=True)
    sys.stdout.flush()
    
    code_parts = []
    
    # Check formatted structure first (what's stored in session state)
    if isinstance(generated_code_json.get("formatted"), dict):
        formatted = generated_code_json["formatted"]
        if formatted.get("locators_javascript"):
            code_parts.append("// Locators:")
            code_parts.append(formatted["locators_javascript"])
        if formatted.get("reusable_functions_javascript"):
            code_parts.append("\n// Reusable Functions:")
            code_parts.append(formatted["reusable_functions_javascript"])
        if formatted.get("test_functions_javascript"):
            code_parts.append("\n// Test Functions:")
            code_parts.append(formatted["test_functions_javascript"])
    
    # Check 'code' structure (from cached files)
    if not code_parts and isinstance(generated_code_json.get("code"), dict):
        code = generated_code_json["code"]
        if isinstance(code.get("locators"), dict):
            js_locators = code["locators"].get("javascript", "")
            if js_locators:
                code_parts.append("// Locators:")
                code_parts.append(js_locators)
        if isinstance(code.get("reusable_functions"), dict):
            js_functions = code["reusable_functions"].get("javascript", "")
            if js_functions:
                code_parts.append("\n// Reusable Functions:")
                code_parts.append(js_functions)
        if isinstance(code.get("test_functions"), dict):
            js_test_functions = code["test_functions"].get("javascript", "")
            if js_test_functions:
                code_parts.append("\n// Test Functions:")
                code_parts.append(js_test_functions)
    
    # Check direct structure (fallback)
    if not code_parts:
        if isinstance(generated_code_json.get("locators"), dict):
            js_locators = generated_code_json["locators"].get("javascript", "")
            if js_locators:
                code_parts.append("// Locators:")
                code_parts.append(js_locators)
        if isinstance(generated_code_json.get("reusable_functions"), dict):
            js_functions = generated_code_json["reusable_functions"].get("javascript", "")
            if js_functions:
                code_parts.append("\n// Reusable Functions:")
                code_parts.append(js_functions)
        if isinstance(generated_code_json.get("test_functions"), dict):
            js_test_functions = generated_code_json["test_functions"].get("javascript", "")
            if js_test_functions:
                code_parts.append("\n// Test Functions:")
                code_parts.append(js_test_functions)
    
    combined = "\n".join(code_parts).strip()
    timestamp2 = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp2}] [EXTRACT] Extracted {len(combined)} chars from JSON", flush=True)
    sys.stdout.flush()

    # If still empty and allowed, try cache
    if not combined and not allow_empty:
        print(f"[{timestamp2}] [EXTRACT] Code empty, trying cache fallback...", flush=True)
        sys.stdout.flush()
        cached = _load_js_from_cached_file(test_case_id, ticket_id)
        if cached:
            print(f"[{timestamp2}] [EXTRACT] ✅ Found cached code: {len(cached)} chars", flush=True)
            sys.stdout.flush()
            return cached
        else:
            print(f"[{timestamp2}] [EXTRACT] ❌ No cached code found", flush=True)
            sys.stdout.flush()

    print(f"[{timestamp2}] [EXTRACT] ✅ Extraction complete: {len(combined)} chars", flush=True)
    sys.stdout.flush()
    return combined


def handle_match_with_framework(
    framework_path: str,
    generated_code_json: Dict,
    portal_name: str = None,
    test_case_id: str = None,
    ticket_id: str = None,
    provider: str = "OpenAI",
    model: str = "gpt-4o-mini"
) -> Dict:
    """
    Match generated code with existing framework and suggest missing parts.
    
    Structure: {framework_path}/page-objects/{portal_name}/pageClass.js
    
    Args:
        framework_path: Path to framework root directory (Mac or Windows)
        generated_code_json: Generated code dictionary from code generator
        portal_name: Portal name (optional, scans all portals if not provided)
        provider: LLM provider name
        model: LLM model identifier (e.g., "gpt-4o-mini", "anthropic/claude-3-5-sonnet-latest")
        
    Returns:
        Dictionary with matching results and suggestions
    """
    import sys
    from datetime import datetime
    
    def log(message):
        """Log message with timestamp and flush immediately"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{timestamp}] {message}", flush=True)
        sys.stdout.flush()
    
    try:
        log("=" * 80)
        log("handle_match_with_framework() CALLED")
        log(f"Framework path: {framework_path}")
        log(f"Portal name: {portal_name}")
        log(f"Provider: {provider}, Model: {model}")
        log("=" * 80)
        
        # Normalize path for cross-platform compatibility
        framework_path = os.path.normpath(framework_path)
        log(f"Normalized framework path: {framework_path}")
        
        # Scan framework directory
        log("Starting framework directory scan...")
        framework_files = scan_framework_directory(framework_path, portal_name)
        log(f"Scan completed. Found {len(framework_files)} files")
        
        if not framework_files:
            log("❌ No framework files found")
            return {
                "success": False,
                "error": f"No pageClass.js files found in the framework. Expected structure: page-objects/{{portal_name}}/pageClass.js\n\nScanned path: {os.path.join(framework_path, 'page-objects')}"
            }
        
        # Combine all framework code
        log("Combining framework code from files...")
        existing_code = "\n\n".join([
            f"// File: {path}\n{content}"
            for path, content in framework_files.items()
        ])
        log(f"Combined framework code: {len(existing_code)} characters")
        
        # Extract generated code for comparison (with cache fallback)
        log("Extracting generated code for comparison...")
        generated_code = extract_generated_code_for_comparison(
            generated_code_json,
            allow_empty=False,
            test_case_id=test_case_id,
            ticket_id=ticket_id
        )
        log(f"Extracted generated code: {len(generated_code) if generated_code else 0} characters")
        
        if not generated_code:
            return {
                "success": False,
                "error": "No JavaScript code found in generated code"
            }
        
        # Truncate code if too large (LLM context limits)
        # Most models have ~100k-200k token limits, so we'll limit to ~50k chars per code block
        MAX_CODE_LENGTH = 50000
        if len(existing_code) > MAX_CODE_LENGTH:
            print(f"Warning: Framework code is {len(existing_code)} chars, truncating to {MAX_CODE_LENGTH}")
            existing_code = existing_code[:MAX_CODE_LENGTH] + "\n\n// ... (code truncated due to size) ..."
        
        if len(generated_code) > MAX_CODE_LENGTH:
            print(f"Warning: Generated code is {len(generated_code)} chars, truncating to {MAX_CODE_LENGTH}")
            generated_code = generated_code[:MAX_CODE_LENGTH] + "\n\n// ... (code truncated due to size) ..."
        
        log(f"=== STARTING FRAMEWORK MATCHING ===")
        log(f"Framework code: {len(existing_code)} chars")
        log(f"Generated code: {len(generated_code)} chars")
        log(f"Model: {model}, Provider: {provider}")
        
        # Create agent and task (pass model and provider)
        try:
            log("Creating framework matcher agent...")
            agent = create_framework_matcher_agent(model, provider)
            log("✅ Agent created successfully")
        except Exception as e:
            log(f"❌ Failed to create agent: {str(e)}")
            import traceback
            log(traceback.format_exc())
            return {
                "success": False,
                "error": f"Failed to create agent: {str(e)}"
            }
        
        try:
            log("Creating match with framework task...")
            task = create_match_with_framework_task(
                agent,
                framework_path,
                existing_code,
                generated_code
            )
            log("✅ Task created successfully")
        except Exception as e:
            log(f"❌ Failed to create task: {str(e)}")
            import traceback
            log(traceback.format_exc())
            return {
                "success": False,
                "error": f"Failed to create task: {str(e)}"
            }
        
        # Create crew and execute
        try:
            log("Creating Crew with agent and task...")
            
            # Configure logging to ensure CrewAI verbose output is visible
            import logging
            logging.basicConfig(
                level=logging.INFO,
                format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                force=True  # Override any existing configuration
            )
            # Set CrewAI and LangChain loggers to INFO level
            logging.getLogger('crewai').setLevel(logging.INFO)
            logging.getLogger('langchain').setLevel(logging.INFO)
            
            crew = Crew(
                agents=[agent],
                tasks=[task],
                process=Process.sequential,
                verbose=True  # This should show thinking messages
            )
            log("✅ Crew created successfully")
            log("=" * 60)
            log("🚀 STARTING CREW KICKOFF - You should see agent thinking messages below...")
            log("=" * 60)
            sys.stdout.flush()
            
            # This is where CrewAI will show verbose output
            result = crew.kickoff()
            
            log("=" * 60)
            log("✅ KICKOFF COMPLETED")
            log("=" * 60)
            sys.stdout.flush()
        except Exception as e:
            log(f"❌ Failed to execute crew: {str(e)}")
            import traceback
            log(traceback.format_exc())
            sys.stdout.flush()
            return {
                "success": False,
                "error": f"Failed to execute crew: {str(e)}"
            }
        
        # Parse result
        result_str = str(result)
        
        # Try to extract JSON from result
        try:
            # Look for JSON in the result
            import re
            json_match = re.search(r'\{.*\}', result_str, re.DOTALL)
            if json_match:
                result_data = json.loads(json_match.group())
            else:
                # Try parsing the whole result
                result_data = json.loads(result_str)
        except json.JSONDecodeError:
            # If JSON parsing fails, return raw result
            result_data = {
                "status": "error",
                "raw_result": result_str,
                "notes": "Could not parse LLM output as JSON"
            }
        
        # Save suggestions to file
        output_file = os.path.join("codeGenerated", "suggested_final_code_AfterverifyingExistingFramework.json")
        os.makedirs("codeGenerated", exist_ok=True)
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(result_data, f, indent=2, ensure_ascii=False)
        
        return {
            "success": True,
            "result": result_data,
            "output_file": output_file,
            "framework_files_scanned": list(framework_files.keys())
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

