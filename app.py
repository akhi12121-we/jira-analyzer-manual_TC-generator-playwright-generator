# ============================================================================
# IMPORTS
# ============================================================================
# Standard library imports
import os
import json
import time
from datetime import datetime

# Third-party imports
import pandas as pd
import streamlit as st

# Local imports
from utils import (
    validate_openai_key,
    validate_anthropic_key,
    validate_openrouter_key,
    validate_jira_credentials,
    validate_testrail_credentials,
)
from auth_store import (
    save_user_credentials,
    load_user_credentials,
    user_exists
)

# NOTE: CrewAI imports are done inside functions (lazy loading) to avoid
# Python 3.14 compatibility issues with Pydantic v1. Do not move these to top.

# ============================================================================
# CONFIGURATION
# ============================================================================
# Page configuration
st.set_page_config(page_title="QA Assist", layout="wide")

# ============================================================================
# CONSTANTS
# ============================================================================
PROVIDERS = {
    "OpenAI": {"env_var": "OPENAI_API_KEY", "models": ["gpt-5", "gpt-5-mini", "gpt-4o", "gpt-4o-mini", "gpt-4-turbo"]},
    "Anthropic": {"env_var": "ANTHROPIC_API_KEY", "models": ["anthropic/claude-3-5-sonnet-latest"]},
    "OpenRouter": {"env_var": "OPENROUTER_API_KEY", "models": ["openrouter/openai/gpt-4o", "openrouter/openai/gpt-4o-mini"]},
}

# ============================================================================
# HELPER FUNCTIONS - USER AUTHENTICATION
# ============================================================================

def initialize_user_session():
    """Initialize user session - ask for nickname (returning user) or register (new user)"""
    from auth_store import get_user_by_nickname, nickname_exists, user_exists, save_user_credentials
    
    if "user_identified" not in st.session_state:
        st.session_state.user_identified = False
        st.session_state.first_name = ""
        st.session_state.last_name = ""
        st.session_state.user_email = ""
        st.session_state.registration_mode = None  # None, "login", or "register"
    
    if not st.session_state.user_identified:
        # Check if we're in registration mode
        if st.session_state.get("registration_mode") == "register":
            # Registration form for new users
            st.info("👤 Register as a new user")
            col1, col2 = st.columns(2)
            with col1:
                first_name = st.text_input("First Name", key="reg_first_name", placeholder="John")
            with col2:
                last_name = st.text_input("Last Name", key="reg_last_name", placeholder="Doe")
            
            nickname = st.text_input(
                "Nickname (3 characters)", 
                key="reg_nickname", 
                placeholder="ABC",
                max_chars=3,
                help="Choose a unique 3-character nickname for quick login"
            )
            
            if nickname:
                nickname = nickname.upper()[:3]  # Normalize to uppercase
                if len(nickname) < 3:
                    st.warning("⚠️ Nickname must be exactly 3 characters")
                elif nickname_exists(nickname):
                    st.error(f"❌ Nickname '{nickname}' is already taken. Please choose another.")
                else:
                    if first_name and last_name and len(nickname) == 3:
                        if st.button("Register & Continue", type="primary"):
                            # Save user with nickname
                            save_user_credentials(
                                first_name.strip(),
                                last_name.strip(),
                                {},  # Empty credentials for new user
                                nickname=nickname
                            )
                            
                            st.session_state.first_name = first_name.strip()
                            st.session_state.last_name = last_name.strip()
                            st.session_state.user_email = f"{first_name.lower()}.{last_name.lower()}@welocalize.com"
                            st.session_state.user_identified = True
                            st.session_state.registration_mode = None
                            
                            # Initialize empty credentials
                            st.session_state.openai_key = ""
                            st.session_state.anthropic_key = ""
                            st.session_state.openrouter_key = ""
                            st.session_state.jira_email = st.session_state.user_email
                            st.session_state.jira_token = ""
                            st.session_state.jira_url = "https://welocalizedev.atlassian.net/"
                            st.session_state.testrail_url = "https://welocalize.testrail.io/"
                            st.session_state.testrail_email = ""
                            st.session_state.testrail_token = ""

                            st.success(f"✅ Registered successfully! Your nickname is: {nickname}")
                            st.rerun()
            
            if st.button("← Back to Login"):
                st.session_state.registration_mode = None
                st.rerun()
            
            return False
        else:
            # Redesigned Login UI
            # Top row: Logo and Title
            st.markdown("""
                <div style="text-align: center; margin-bottom: 30px;">
                    <h3>🔧 QA Agentic Framework Test Case Generator and Playwright Code Generator</h3>
                </div>
            """, unsafe_allow_html=True)
            
            # Initialize saved nickname from session state (set by JavaScript on page load)
            saved_nickname = st.session_state.get("saved_nickname_from_browser", "")
            
            # Second row: Nickname field, Remember me checkbox, Login button (smaller)
            col1, col2, col3 = st.columns([3, 2, 2])
            
            with col1:
                nickname = st.text_input(
                    "Nickname", 
                    key="login_nickname", 
                    placeholder="ABC",
                    value=saved_nickname,
                    max_chars=3,
                    help="Enter your 3-character nickname",
                    label_visibility="visible"
                )
            
            with col2:
                st.markdown("<br>", unsafe_allow_html=True)  # Align checkbox with input
                remember_me = st.checkbox("Remember me", key="remember_me", value=bool(saved_nickname))
            
            with col3:
                st.markdown("<br>", unsafe_allow_html=True)  # Align button with input
                # Smaller login button
                login_clicked = st.button("Login", type="primary", use_container_width=False)
            
            # Third row: Register link on the right (small)
            col_left, col_right = st.columns([4, 1])
            with col_right:
                st.markdown("<p style='margin-top: 5px; margin-bottom: 0;'>", unsafe_allow_html=True)
                if st.button("New User? Register", type="secondary", use_container_width=False, key="register_small"):
                    st.session_state.registration_mode = "register"
                    st.rerun()
                st.markdown("</p>", unsafe_allow_html=True)
            
            # Handle login logic
            if login_clicked and nickname:
                nickname = nickname.upper()[:3]  # Normalize to uppercase
                if len(nickname) == 3:
                    first_name, last_name = get_user_by_nickname(nickname)
                    
                    if first_name and last_name:
                        # Save nickname to browser localStorage if "Remember me" is checked
                        if remember_me:
                            st.session_state.saved_nickname_from_browser = nickname
                            # Use JavaScript to save to localStorage
                            st.markdown(
                                f"""
                                <script>
                                    if (typeof(Storage) !== "undefined") {{
                                        localStorage.setItem('qa_assist_nickname', '{nickname}');
                                    }}
                                </script>
                                """,
                                unsafe_allow_html=True
                            )
                        else:
                            # Clear saved nickname
                            if "saved_nickname_from_browser" in st.session_state:
                                del st.session_state.saved_nickname_from_browser
                            st.markdown(
                                """
                                <script>
                                    if (typeof(Storage) !== "undefined") {
                                        localStorage.removeItem('qa_assist_nickname');
                                    }
                                </script>
                                """,
                                unsafe_allow_html=True
                            )
                        
                        st.session_state.first_name = first_name
                        st.session_state.last_name = last_name
                        st.session_state.user_email = f"{first_name.lower()}.{last_name.lower()}@welocalize.com"
                        st.session_state.user_identified = True
                        
                        # Load existing credentials
                        existing_creds = load_user_credentials(first_name, last_name)
                        if existing_creds:
                            st.session_state.openai_key = existing_creds.get("openai_key", "")
                            st.session_state.anthropic_key = existing_creds.get("anthropic_key", "")
                            st.session_state.openrouter_key = existing_creds.get("openrouter_key", "")
                            st.session_state.jira_email = existing_creds.get("jira_email", st.session_state.user_email)
                            st.session_state.jira_token = existing_creds.get("jira_token", "")
                            st.session_state.jira_url = existing_creds.get("jira_url", "https://welocalizedev.atlassian.net/")
                            st.session_state.testrail_url = existing_creds.get("testrail_url", "https://welocalize.testrail.io/")
                            st.session_state.testrail_email = existing_creds.get("testrail_email", "")
                            st.session_state.testrail_token = existing_creds.get("testrail_token", "")
                        else:
                            # Initialize empty credentials
                            st.session_state.openai_key = ""
                            st.session_state.anthropic_key = ""
                            st.session_state.openrouter_key = ""
                            st.session_state.jira_email = st.session_state.user_email
                            st.session_state.jira_token = ""
                            st.session_state.jira_url = "https://welocalizedev.atlassian.net/"
                            st.session_state.testrail_url = "https://welocalize.testrail.io/"
                            st.session_state.testrail_email = ""
                            st.session_state.testrail_token = ""
                        
                        st.rerun()
                    else:
                        st.warning(f"⚠️ Nickname '{nickname}' not found")
                else:
                    st.warning("⚠️ Nickname must be exactly 3 characters")
            
            # Load saved nickname from localStorage on page load using JavaScript
            # This script runs once to populate the input field
            st.markdown(
                """
                <script>
                    (function() {
                        if (typeof(Storage) !== "undefined") {
                            const savedNickname = localStorage.getItem('qa_assist_nickname');
                            if (savedNickname) {
                                // Wait for Streamlit to render, then set the input value
                                setTimeout(function() {
                                    const frame = window.parent.document.querySelector('iframe[title*="streamlit"]');
                                    if (frame && frame.contentWindow) {
                                        const inputs = frame.contentWindow.document.querySelectorAll('input[placeholder="ABC"]');
                                        if (inputs.length > 0) {
                                            inputs[0].value = savedNickname;
                                            inputs[0].dispatchEvent(new Event('input', { bubbles: true }));
                                            inputs[0].dispatchEvent(new Event('change', { bubbles: true }));
                                        }
                                    }
                                    // Also try direct parent document
                                    const directInputs = window.parent.document.querySelectorAll('input[placeholder="ABC"]');
                                    if (directInputs.length > 0) {
                                        directInputs[0].value = savedNickname;
                                        directInputs[0].dispatchEvent(new Event('input', { bubbles: true }));
                                        directInputs[0].dispatchEvent(new Event('change', { bubbles: true }));
                                    }
                                }, 500);
                            }
                        }
                    })();
                </script>
                """,
                unsafe_allow_html=True
            )
            
            return False
    
    return True

# ============================================================================
# USER IDENTIFICATION
# ============================================================================
# Initialize user session - must be done before any other UI
if not initialize_user_session():
    st.stop()  # Stop execution if user not identified

# ============================================================================
# IMPORTS - TEST CASE GENERATION
# ============================================================================
# Import test case generator functions (all logic separated)
from features.testCaseGeneration import (
    handle_generate_test_cases,
    handle_regenerate_test_cases,
    export_test_cases_to_csv,
    export_test_cases_to_excel,
    save_ticket_to_history,
    get_ticket_history_entry,
    update_ticket_in_history,
    clear_ticket_history,
    get_ticket_history_table_data
)

# ============================================================================
# IMPORTS - CODE GENERATION
# ============================================================================
# Import code generator functions
from features.codeGenerator import (
    handle_generate_code,
    get_all_cached_codes,
    get_code_history_table_data,
    load_cached_code,
    scan_framework,
    save_generated_files,
)

# ============================================================================
# NOTE: Recording module removed — code generation is now direct (no recording)
# ============================================================================

# Import framework matching functions
from features.matchwithexistingframework import handle_match_with_framework

# ============================================================================
# USER INTERFACE
# ============================================================================

# Sidebar configuration
with st.sidebar:
    st.header("⚙️ Settings")
    
    # Show user info
    if st.session_state.get("user_identified", False):
        st.caption(f"👤 {st.session_state.first_name} {st.session_state.last_name}")
        st.caption(f"📧 {st.session_state.user_email}")
        st.divider()
    
    # Provider selection
    provider = st.selectbox("Provider", list(PROVIDERS.keys()))
    
    # Get API key from session state
    if provider == "OpenAI":
        existing_key = st.session_state.get("openai_key", "")
    elif provider == "Anthropic":
        existing_key = st.session_state.get("anthropic_key", "")
    elif provider == "OpenRouter":
        existing_key = st.session_state.get("openrouter_key", "")
    else:
        existing_key = ""
    
    if existing_key:
        st.success(f"✅ {provider} API Key saved")
        show_key_input = st.checkbox("Update API Key", value=False)
    else:
        show_key_input = True
    
    # API Key input
    if show_key_input:
        typed_key = st.text_input("API Key", type="password", value="")
        st.markdown("📺 [How to generate API Key?](#)", unsafe_allow_html=True)
    else:
        typed_key = existing_key
    
    # Model selection
    model = st.selectbox("Model", PROVIDERS[provider]["models"])
    
    # Test and Save button
    if show_key_input and typed_key:
        if st.button("Test & Save API Key", key="test_api", type="primary"):
            # Validate using utility function
            with st.spinner(f"Validating {provider} API key..."):
                if provider == "OpenAI":
                    is_valid = validate_openai_key(typed_key)
                    key_name = "openai_key"
                elif provider == "Anthropic":
                    is_valid = validate_anthropic_key(typed_key)
                    key_name = "anthropic_key"
                elif provider == "OpenRouter":
                    is_valid = validate_openrouter_key(typed_key)
                    key_name = "openrouter_key"
                else:
                    is_valid = False
                    key_name = None
                
            if is_valid and key_name:
                # Save to session state
                st.session_state[key_name] = typed_key
                os.environ[PROVIDERS[provider]["env_var"]] = typed_key
                
                # Save to encrypted storage (include TestRail so existing creds preserved)
                credentials = {
                    "openai_key": st.session_state.get("openai_key", ""),
                    "anthropic_key": st.session_state.get("anthropic_key", ""),
                    "openrouter_key": st.session_state.get("openrouter_key", ""),
                    "jira_email": st.session_state.get("jira_email", ""),
                    "jira_token": st.session_state.get("jira_token", ""),
                    "jira_url": st.session_state.get("jira_url", ""),
                    "testrail_url": st.session_state.get("testrail_url", ""),
                    "testrail_email": st.session_state.get("testrail_email", ""),
                    "testrail_token": st.session_state.get("testrail_token", ""),
                }
                save_user_credentials(
                    st.session_state.first_name,
                    st.session_state.last_name,
                    credentials
                )
                
                st.success("✅ API Key is valid and saved!")
                time.sleep(1)
                st.rerun()
            else:
                st.error("❌ API Key validation failed. Please check your key.")
                st.info(f"Make sure you have a valid {provider} API key with sufficient credits.")
    
    st.divider()
    
    # Jira configuration
    st.subheader("Jira Configuration")
    
    # Get Jira credentials from session state
    existing_jira_email = st.session_state.get("jira_email", "")
    existing_jira_token = st.session_state.get("jira_token", "")
    existing_jira_url = st.session_state.get("jira_url", "https://welocalizedev.atlassian.net/")
    
    if existing_jira_email and existing_jira_token:
        st.success("✅ Jira credentials saved")
        show_jira_input = st.checkbox("Update Jira Credentials", value=False)
    else:
        show_jira_input = True
    
    # Jira inputs
    if show_jira_input:
        # Jira email - auto-use user email or allow override
        email_display_value = ""
        if existing_jira_email:
            if "@welocalize.com" in existing_jira_email:
                email_display_value = existing_jira_email.replace("@welocalize.com", "")
            else:
                email_display_value = existing_jira_email
        elif st.session_state.get("user_email"):
            email_display_value = st.session_state.user_email.replace("@welocalize.com", "")
        
        jira_email_input = st.text_input(
            "Jira Email", 
            value=email_display_value,
            help="Enter firstname.lastname (e.g., john.doe). @welocalize.com will be added automatically.",
            placeholder="firstname.lastname"
        )
        
        # Auto-append @welocalize.com if not present
        if jira_email_input:
            if "@welocalize.com" not in jira_email_input:
                jira_email = f"{jira_email_input}@welocalize.com"
            else:
                jira_email = jira_email_input
        else:
            jira_email = existing_jira_email or st.session_state.get("user_email", "")
        
        # Show the full email if auto-appended
        if jira_email_input and "@welocalize.com" not in jira_email_input:
            st.caption(f"📧 Email will be: {jira_email}")
        
        jira_api_token = st.text_input("Jira API Token", type="password", value="")
        jira_url = st.text_input("Jira URL", value=existing_jira_url, 
                                 help="Your Jira instance URL")
        st.markdown("📺 [How to generate Jira API Token?](#)", unsafe_allow_html=True)
        
        if jira_email and jira_api_token:
            if st.button("Test & Save Jira Credentials", key="save_jira", type="primary"):
                # Validate Jira credentials
                with st.spinner("Validating Jira credentials..."):
                    is_valid = validate_jira_credentials(jira_email, jira_api_token, jira_url)
                
                if is_valid:
                    # Save to session state
                    st.session_state.jira_email = jira_email
                    st.session_state.jira_token = jira_api_token
                    st.session_state.jira_url = jira_url
                    
                    # Save to encrypted storage (preserve TestRail if present)
                    credentials = {
                        "openai_key": st.session_state.get("openai_key", ""),
                        "anthropic_key": st.session_state.get("anthropic_key", ""),
                        "openrouter_key": st.session_state.get("openrouter_key", ""),
                        "jira_email": jira_email,
                        "jira_token": jira_api_token,
                        "jira_url": jira_url,
                        "testrail_url": st.session_state.get("testrail_url", ""),
                        "testrail_email": st.session_state.get("testrail_email", ""),
                        "testrail_token": st.session_state.get("testrail_token", ""),
                    }
                    save_user_credentials(
                        st.session_state.first_name,
                        st.session_state.last_name,
                        credentials
                    )
                    
                    st.success("✅ Jira credentials are valid and saved!")
                    time.sleep(1)
                    st.rerun()
                else:
                    st.error("❌ Jira credentials validation failed.")
                    st.info("Please check your Jira email, API token, and URL.")
    else:
        # Use existing credentials
        jira_email = existing_jira_email
        jira_api_token = existing_jira_token
        jira_url = existing_jira_url

    # TestRail configuration
    st.subheader("TestRail Configuration")
    default_testrail_url = "https://welocalize.testrail.io/"

    existing_testrail_url = st.session_state.get("testrail_url", default_testrail_url)
    existing_testrail_email = st.session_state.get("testrail_email", "")
    existing_testrail_token = st.session_state.get("testrail_token", "")

    if existing_testrail_url and existing_testrail_token and existing_testrail_email:
        st.success("✅ TestRail credentials saved")
        show_testrail_input = st.checkbox("Update TestRail Credentials", value=False, key="show_testrail")
    else:
        show_testrail_input = True

    if show_testrail_input:
        testrail_url_input = st.text_input(
            "TestRail URL",
            value=existing_testrail_url,
            help="Your TestRail instance URL (e.g. https://welocalize.testrail.io/)",
            key="testrail_url_input",
        )
        testrail_email_display = existing_testrail_email or (st.session_state.get("user_email", "") or "").replace("@welocalize.com", "")
        testrail_email_input = st.text_input(
            "TestRail Email",
            value=testrail_email_display,
            placeholder="firstname.lastname or email",
            help="Email used to log into TestRail. @welocalize.com is added if not present.",
            key="testrail_email_input",
        )
        if testrail_email_input and "@" not in testrail_email_input:
            testrail_email = f"{testrail_email_input}@welocalize.com"
        else:
            testrail_email = testrail_email_input or existing_testrail_email or st.session_state.get("user_email", "")

        testrail_api_token = st.text_input(
            "TestRail API Token",
            type="password",
            value="",
            help="API key from TestRail: My Settings → API Key",
            key="testrail_token_input",
        )
        st.caption("🔗 [TestRail](https://welocalize.testrail.io/) – Get API key from My Settings")

        if testrail_url_input and testrail_email and testrail_api_token:
            if st.button("Test & Save TestRail Credentials", key="save_testrail", type="primary"):
                with st.spinner("Validating TestRail credentials..."):
                    is_valid = validate_testrail_credentials(
                        testrail_url_input, testrail_api_token, testrail_email
                    )
                if is_valid:
                    st.session_state.testrail_url = testrail_url_input.rstrip("/") or testrail_url_input
                    st.session_state.testrail_email = testrail_email
                    st.session_state.testrail_token = testrail_api_token
                    credentials = {
                        "openai_key": st.session_state.get("openai_key", ""),
                        "anthropic_key": st.session_state.get("anthropic_key", ""),
                        "openrouter_key": st.session_state.get("openrouter_key", ""),
                        "jira_email": st.session_state.get("jira_email", ""),
                        "jira_token": st.session_state.get("jira_token", ""),
                        "jira_url": st.session_state.get("jira_url", ""),
                        "testrail_url": st.session_state.testrail_url,
                        "testrail_email": st.session_state.testrail_email,
                        "testrail_token": st.session_state.testrail_token,
                    }
                    save_user_credentials(
                        st.session_state.first_name,
                        st.session_state.last_name,
                        credentials,
                    )
                    st.success("✅ TestRail credentials are valid and saved!")
                    time.sleep(1)
                    st.rerun()
                else:
                    st.error("❌ TestRail credentials validation failed.")
                    st.info("Check TestRail URL, email, and API token. Get API key from My Settings in TestRail.")
    else:
        testrail_url_input = existing_testrail_url
        testrail_email = existing_testrail_email
        testrail_api_token = existing_testrail_token

    st.divider()

    # Help section at bottom of sidebar
    st.markdown("### 📚 Help & Resources")
    st.markdown("🎬 [Watch: How to use this tool](#)")
    st.markdown("💡 [Setup Guide](#)")

# ============================================================================
# MAIN CONTENT AREA
# ============================================================================

# Top left corner - App title
st.markdown("<p style='font-size: 14px; color: #666; margin-bottom: 20px;'><b>QA Assist</b><br><small>your tc generator and code generator</small></p>", unsafe_allow_html=True)

st.title("Test Case Generator and Playwright Code Generator")

# ============================================================================
# TEST CASE GENERATION SECTION (EXISTING)
# ============================================================================
st.subheader("📋 Generate Test Cases from Jira")

# Feature story input
feature_text = st.text_area(
    "Jira Feature story for which you want test cases and playwright code to be generated:",
    height=100
)

generate = st.button("Generate Test Cases", type="primary")

# ============================================================================
# SESSION STATE INITIALIZATION
# ============================================================================

# Detect page refresh and clear session state
if "page_loaded" not in st.session_state:
    # First time page loads - clear everything
    st.session_state.page_loaded = True
    st.session_state.test_cases = []
    st.session_state.ticket_history = []
    st.session_state.current_ticket_id = ""
    st.session_state.valid_jira_ticket = False
    st.session_state.pending_context = None
    st.session_state.pending_ticket_id = ""
    # Initialize code generation state
    st.session_state.generated_code = None
    st.session_state.selected_test_case_for_code = None
    st.session_state.show_code_generator = False
else:
    # Page already loaded - check if we need to initialize
    if "ticket_history" not in st.session_state:
        st.session_state.ticket_history = []
    if "test_cases" not in st.session_state:
        st.session_state.test_cases = []
    if "current_ticket_id" not in st.session_state:
        st.session_state.current_ticket_id = ""
    if "valid_jira_ticket" not in st.session_state:
        st.session_state.valid_jira_ticket = False
    # Initialize code generation state
    if "generated_code" not in st.session_state:
        st.session_state.generated_code = None
    if "selected_test_case_for_code" not in st.session_state:
        st.session_state.selected_test_case_for_code = None
    if "show_code_generator" not in st.session_state:
        st.session_state.show_code_generator = False

# ============================================================================
# TEST CASE GENERATION
# ============================================================================

# Generate test cases when button is clicked
if generate:
    # Get user info from session state
    first_name = st.session_state.get("first_name", "")
    last_name = st.session_state.get("last_name", "")
    
    with st.spinner("Validating credentials and generating test cases..."):
        # Call generator logic function
        result = handle_generate_test_cases(
            feature_text=feature_text,
            first_name=first_name,
            last_name=last_name,
            provider=provider,
            model=model
        )
    
    # Handle result
    if not result["success"]:
        # Check if needs more information
        if result.get("needs_more_info", False):
            context_data = result.get("context_data")
            if context_data:
                # Save context to session state
                st.session_state.pending_context = context_data
                st.session_state.pending_ticket_id = context_data.get("ticket_id", "")
                
                # Show error with questions
                st.warning(f"ℹ️ {result['error']}")
                
                # Show form for additional information
                st.divider()
                st.subheader("📝 Provide Additional Information")
                st.write("Please provide additional details about the ticket (backstory, epic description, feature details, etc.):")
                
                additional_info = st.text_area(
                    "Additional Information",
                    height=150,
                    placeholder="Paste backstory, epic description, feature details, acceptance criteria, or any other relevant information here...",
                    key="additional_info_input"
                )
                
                col1, col2 = st.columns([1, 4])
                with col1:
                    if st.button("🔄 Generate with Additional Info", type="primary"):
                        if additional_info and additional_info.strip():
                            # Generate with additional info
                            from features.testCaseGeneration import generate_test_cases_with_additional_info
                            
                            with st.spinner("Generating test cases with additional information..."):
                                df, raw, error, formatted_test_cases, new_context = generate_test_cases_with_additional_info(
                                    context_data=context_data,
                                    additional_info=additional_info.strip(),
                                    first_name=first_name,
                                    last_name=last_name,
                                    provider=provider,
                                    model=model
                                )
                                
                                if error:
                                    if error.startswith("NEEDS_MORE_INFO:"):
                                        st.warning(f"ℹ️ {error.replace('NEEDS_MORE_INFO:', '')}")
                                        st.info("💡 Please provide even more detailed information above and try again.")
                                        st.session_state.pending_context = new_context if new_context else context_data
                                    else:
                                        st.error(f"❌ {error}")
                                else:
                                    # Success - clear pending context
                                    if "pending_context" in st.session_state:
                                        del st.session_state.pending_context
                                    if "pending_ticket_id" in st.session_state:
                                        del st.session_state.pending_ticket_id
                                    
                                    # Use formatted test cases
                                    if formatted_test_cases:
                                        test_cases = formatted_test_cases
                                    else:
                                        test_cases = [{
                                            "id": "TC-01",
                                            "title": "Test Case 1",
                                            "steps": df.to_dict('records')
                                        }]
                                    
                                    st.session_state.test_cases = test_cases
                                    st.session_state.valid_jira_ticket = True
                                    # Store ticket ID for cache saving
                                    from features.testCaseGeneration.generator import extract_ticket_id
                                    ticket_id = extract_ticket_id(feature_text)
                                    if ticket_id:
                                        st.session_state.current_ticket_id = ticket_id
                                        
                                        # Get ticket summary
                                        ticket_summary = feature_text.split('\n')[0][:100] if feature_text else ticket_id
                                        
                                        # Save to ticket history
                                        st.session_state.ticket_history = update_ticket_in_history(
                                            st.session_state.get("ticket_history", []),
                                            ticket_id,
                                            ticket_summary,
                                            test_cases
                                        )
                                    
                                    st.success("✅ Test cases generated successfully with additional information!")
                                    st.rerun()
                        else:
                            st.warning("⚠️ Please provide additional information before generating.")
        elif result["error"]:
            st.error(f"❌ {result['error']}")
        else:
            st.warning("No test cases generated.")
    else:
        # Store in session state
        st.session_state.test_cases = result["test_cases"]
        
        # Mark valid ticket as found
        st.session_state.valid_jira_ticket = True
        
        # Store ticket ID for cache saving
        from features.testCaseGeneration.generator import extract_ticket_id
        ticket_id = extract_ticket_id(feature_text)
        if ticket_id:
            st.session_state.current_ticket_id = ticket_id
            
            # Get ticket summary from feature text or use ticket ID
            ticket_summary = feature_text.split('\n')[0][:100] if feature_text else ticket_id
            
            # Save to ticket history
            st.session_state.ticket_history = update_ticket_in_history(
                st.session_state.get("ticket_history", []),
                ticket_id,
                ticket_summary,
                result["test_cases"]
            )
        
        # Check if test cases were loaded from cache
        if "Cached test cases" in result.get("raw", ""):
            st.success("✅ Test cases loaded from cache!")
            st.info("💾 Using previously generated test cases. To regenerate, delete the cache file or modify the Jira ticket.")
        else:
            st.success("✅ Test cases generated successfully!")
        
        with st.expander("Raw model output (debug)"):
            st.code(result["raw"])

# ============================================================================
# HANDLE PENDING CONTEXT (Additional Information Needed)
# ============================================================================

# Show additional info form if there's pending context
if st.session_state.get("pending_context") and not st.session_state.get("valid_jira_ticket", False):
    context_data = st.session_state.pending_context
    ticket_id = st.session_state.get("pending_ticket_id", "")
    
    st.divider()
    st.subheader("📝 Additional Information Required")
    st.warning(f"ℹ️ The Jira ticket {ticket_id} needs more information to generate test cases.")
    
    # Show questions if available
    questions = context_data.get("questions", [])
    if questions:
        st.write("**Please provide information about:**")
        for q in questions:
            st.write(f"- {q}")
    
    st.write("**Please provide additional details** (backstory, epic description, feature details, acceptance criteria, etc.):")
    
    additional_info = st.text_area(
        "Additional Information",
        height=150,
        placeholder="Paste backstory, epic description, feature details, acceptance criteria, or any other relevant information here...",
        key="additional_info_pending"
    )
    
    col1, col2 = st.columns([1, 4])
    with col1:
        if st.button("🔄 Generate with Additional Info", type="primary", key="generate_with_info"):
            if additional_info and additional_info.strip():
                # Get user info
                first_name = st.session_state.get("first_name", "")
                last_name = st.session_state.get("last_name", "")
                
                # Generate with additional info
                from features.testCaseGeneration import generate_test_cases_with_additional_info
                
                with st.spinner("Generating test cases with additional information..."):
                    df, raw, error, formatted_test_cases, new_context = generate_test_cases_with_additional_info(
                        context_data=context_data,
                        additional_info=additional_info.strip(),
                        first_name=first_name,
                        last_name=last_name,
                        provider=provider,
                        model=model
                    )
                    
                    if error:
                        if error.startswith("NEEDS_MORE_INFO:"):
                            st.warning(f"ℹ️ {error.replace('NEEDS_MORE_INFO:', '')}")
                            st.info("💡 Please provide even more detailed information above and try again.")
                            st.session_state.pending_context = new_context if new_context else context_data
                        else:
                            st.error(f"❌ {error}")
                    else:
                        # Success - clear pending context
                        if "pending_context" in st.session_state:
                            del st.session_state.pending_context
                        if "pending_ticket_id" in st.session_state:
                            del st.session_state.pending_ticket_id
                        
                        # Use formatted test cases
                        if formatted_test_cases:
                            test_cases = formatted_test_cases
                        else:
                            test_cases = [{
                                "id": "TC-01",
                                "title": "Test Case 1",
                                "steps": df.to_dict('records')
                            }]
                        
                        st.session_state.test_cases = test_cases
                        st.session_state.valid_jira_ticket = True
                        
                        # Update ticket history
                        ticket_id = st.session_state.get("pending_ticket_id", "")
                        if ticket_id:
                            ticket_summary = feature_text.split('\n')[0][:100] if feature_text else ticket_id
                            st.session_state.ticket_history = update_ticket_in_history(
                                st.session_state.get("ticket_history", []),
                                ticket_id,
                                ticket_summary,
                                test_cases
                            )
                        
                        st.success("✅ Test cases generated successfully with additional information!")
                        st.rerun()
            else:
                st.warning("⚠️ Please provide additional information before generating.")

# ============================================================================
# TEST CASES DISPLAY & EDITING
# ============================================================================

# Check if valid Jira ticket is available (will be updated later with actual validation)
# For now, hide sections until valid ticket is found
valid_jira_ticket = st.session_state.get("valid_jira_ticket", False)

# Only show test cases section if valid Jira ticket is available
if valid_jira_ticket:
    # Display test cases section header
    st.subheader("Generated Test Cases")

    # Add new test case button
    col1, col2 = st.columns([6, 1])
    with col2:
        if st.button("➕ Add Test Case"):
            new_num = len(st.session_state.test_cases) + 1
            st.session_state.test_cases.append({
                "id": f"TC-{new_num:02d}",
                "title": f"Test Case {new_num}",
                "steps": [{"Step": "1. ", "Expected Result": ""}]
            })
            st.rerun()

    # Display test cases in a grid/table format
    st.markdown("### Test Cases Grid")
    
    # Create a table view of test cases
    if st.session_state.test_cases:
        # Prepare data for grid display
        grid_data = []
        for idx, test_case in enumerate(st.session_state.test_cases):
            test_case_id = test_case.get('id', f'TC-{idx+1:02d}')
            test_case_title = test_case.get('title', f'Test Case {idx+1}')
            steps = test_case.get('steps', [])
            num_steps = len(steps) if steps else 0
            grid_data.append({
                "ID": test_case_id,
                "Title": test_case_title,
                "Steps": num_steps
            })
        
        # Display as dataframe
        grid_df = pd.DataFrame(grid_data)
        st.dataframe(
            grid_df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "ID": st.column_config.TextColumn("Test Case ID", width="small"),
                "Title": st.column_config.TextColumn("Title", width="large"),
                "Steps": st.column_config.NumberColumn("Steps", width="small")
            }
        )
    
    st.markdown("---")
    st.markdown("### Test Cases Details")
    
    # Display each test case as an expandable row
    for idx, test_case in enumerate(st.session_state.test_cases):
        test_case_num = idx + 1
        test_case_id = test_case.get('id', f'TC-{test_case_num:02d}')
        test_case_title = test_case.get('title', f'Test Case {test_case_num}')
        
        # Expandable row for each test case
        with st.expander(f"Test Case {test_case_num}: {test_case_title}", expanded=False):
            # Test Case Title - editable
            new_title = st.text_input(
                "Test Case Title",
                value=test_case_title,
                key=f"title_{idx}"
            )
            st.session_state.test_cases[idx]['title'] = new_title
            
            # Display steps and expected results in editable table format
            if test_case.get('steps'):
                # Create DataFrame for editable table
                df = pd.DataFrame(test_case['steps'])
                
                # Use data_editor for editable grid (pure Streamlit, no HTML)
                updated_df = st.data_editor(
                    df,
                    num_rows="dynamic",
                    width="stretch",
                    key=f"steps_{idx}",
                    hide_index=True,
                    column_config={
                        "Step": st.column_config.TextColumn(
                            "Step",
                            width="large",
                            help="Test step description"
                        ),
                        "Expected Result": st.column_config.TextColumn(
                            "Expected Result",
                            width="large",
                            help="Expected outcome for this step"
                        )
                    }
                )
                st.session_state.test_cases[idx]['steps'] = updated_df.to_dict('records')
            else:
                st.info("No steps available for this test case. Add steps using the table above.")
            
            # Delete test case button
            if len(st.session_state.test_cases) > 1:
                if st.button(f"🗑️ Delete Test Case {test_case_num}", key=f"delete_{idx}"):
                    st.session_state.test_cases.pop(idx)
                    st.rerun()

    # ============================================================================
    # FEEDBACK & REGENERATION
    # ============================================================================

    # Feedback section for regenerating test cases
    st.divider()
    st.subheader("💬 Not Happy with Test Cases?")
    st.write("Review the generated test cases above and provide feedback on what you'd like to change.")
    
    # Show current test cases summary
    st.info(f"📊 Currently have {len(st.session_state.test_cases)} test case(s). Provide feedback to modify them.")

    feedback_text = st.text_area(
        "Tell us what you'd like to change:",
        placeholder="Examples:\n- Add more negative test scenarios\n- Make steps more detailed\n- Add edge cases for boundary testing\n- Remove test case TC-03\n- Modify test case TC-01 to include validation steps\n- Add test cases for error handling\n- Combine similar test cases",
        height=100,
        help="Be specific about what you want to change, add, or remove in the test cases"
    )

    col1, col2, col3 = st.columns([3, 1, 3])
    with col2:
        regenerate_button = st.button("🔄 Regenerate", type="secondary", use_container_width=True)

    if regenerate_button:
        # Get user info from session state
        first_name = st.session_state.get("first_name", "")
        last_name = st.session_state.get("last_name", "")
        
        with st.spinner("Regenerating test cases based on your feedback..."):
            # Get ticket ID from session state or extract from feature text
            ticket_id = st.session_state.get("current_ticket_id", "")
            if not ticket_id:
                from features.testCaseGeneration.generator import extract_ticket_id
                ticket_id = extract_ticket_id(feature_text)
            
            # Call generator logic function
            result = handle_regenerate_test_cases(
                original_feature_text=feature_text,
                current_test_cases=st.session_state.test_cases,
                feedback_text=feedback_text,
                first_name=first_name,
                last_name=last_name,
                provider=provider,
                model=model,
                ticket_id=ticket_id
            )
        
        # Handle result
        if not result["success"]:
            if result["error"]:
                st.error(f"❌ {result['error']}")
            else:
                st.warning("No test cases generated.")
        else:
            # Update test cases
            st.session_state.test_cases = result["test_cases"]
            
            # Ensure ticket ID is stored for future regenerations
            if "current_ticket_id" not in st.session_state:
                from features.testCaseGeneration.generator import extract_ticket_id
                ticket_id = extract_ticket_id(feature_text)
                if ticket_id:
                    st.session_state.current_ticket_id = ticket_id
            
            # Update ticket history with regenerated test cases
            current_ticket_id = st.session_state.get("current_ticket_id", "")
            if current_ticket_id:
                ticket_summary = feature_text.split('\n')[0][:100] if feature_text else current_ticket_id
                st.session_state.ticket_history = update_ticket_in_history(
                    st.session_state.get("ticket_history", []),
                    current_ticket_id,
                    ticket_summary,
                    result["test_cases"]
                )
            
            st.success("✅ Test cases regenerated based on your feedback!")
            st.rerun()

    # ============================================================================
    # EXPORT & PUBLISH TO JIRA / TESTRAIL
    # ============================================================================

    # Export and Publish buttons at the bottom
    st.divider()
    st.subheader("Export & Publish")

    # TestRail publish path (where to publish all test cases in TestRail)
    testrail_publish_path = st.text_input(
        "TestRail publish path",
        value=st.session_state.get("testrail_publish_path", ""),
        placeholder="e.g. project/suite or full TestRail URL where test cases will be published",
        help="Enter the path or URL in TestRail where all test cases will be published.",
        key="testrail_publish_path_input",
    )
    if testrail_publish_path:
        st.session_state.testrail_publish_path = testrail_publish_path

    col1, col2, col3 = st.columns([1, 1, 1])

    with col1:
        # Export to CSV button
        csv_data = export_test_cases_to_csv(st.session_state.test_cases)
        st.download_button(
            label="📥 Export CSV",
            data=csv_data,
            file_name="test_cases.csv",
            mime="text/csv",
            use_container_width=True,
            type="secondary"
        )

    with col2:
        # Export to Excel button
        excel_data = export_test_cases_to_excel(st.session_state.test_cases)
        st.download_button(
            label="📥 Export Excel",
            data=excel_data,
            file_name="test_cases.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
            type="secondary"
        )

    with col3:
        # Publish to TestRail: Submit button (dummy for now)
        if st.button("Submit", type="primary", use_container_width=True, key="publish_testrail_submit"):
            with st.spinner("Publishing to TestRail..."):
                time.sleep(1)  # Simulate API call
            st.success("✅ Test cases published to TestRail successfully (dummy message).")
            st.info("Publish to TestRail will be implemented in a future release.")

    # ============================================================================
    # CODE GENERATION SECTION
    # ============================================================================
    
    st.divider()
    st.subheader("🔧 Generate Playwright Code")
    
    # Initialize code history state
    if "code_history" not in st.session_state:
        st.session_state.code_history = get_all_cached_codes()
    
    # Code History Section
    col1, col2 = st.columns([4, 1])
    with col1:
        st.markdown("### 📚 Previously Generated Code")
    with col2:
        if st.button("🔄 Refresh History", key="refresh_code_history"):
            st.session_state.code_history = get_all_cached_codes()
            st.rerun()
    
    code_history = st.session_state.code_history
    if code_history:
        # Display code history table
        history_table_data = get_code_history_table_data(code_history)
        history_df = pd.DataFrame(history_table_data)
        
        st.dataframe(
            history_df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Test Case ID": st.column_config.TextColumn("Test Case ID", width="small"),
                "Title": st.column_config.TextColumn("Title", width="large"),
                "Ticket ID": st.column_config.TextColumn("Ticket ID", width="small"),
                "Generated Date": st.column_config.TextColumn("Generated Date", width="medium")
            }
        )
        
        # Code selection
        st.write("**Select a previously generated code to load:**")
        code_options = {}
        for idx, code_data in enumerate(code_history):
            test_case_id = code_data.get("test_case_id", "N/A")
            test_case_title = code_data.get("test_case_title", "N/A")
            ticket_id = code_data.get("ticket_id", "N/A")
            option_label = f"{test_case_id} - {test_case_title} ({ticket_id})"
            code_options[option_label] = idx
        
        selected_code_option = st.selectbox(
            "Choose Generated Code",
            options=list(code_options.keys()),
            key="code_history_selector",
            help="Select previously generated code to load"
        )
        
        col1, col2 = st.columns([1, 4])
        with col1:
            if st.button("📂 Load Selected Code", type="primary", key="load_code_btn"):
                selected_idx = code_options[selected_code_option]
                selected_code_data = code_history[selected_idx]
                
                # Load the code
                st.session_state.generated_code = selected_code_data.get("formatted", {})
                st.session_state.selected_test_case_for_code = {
                    "id": selected_code_data.get("test_case_id", "N/A"),
                    "title": selected_code_data.get("test_case_title", "N/A")
                }
                st.success(f"✅ Loaded code for {selected_code_data.get('test_case_id', 'N/A')}")
                st.rerun()
        
        st.markdown("---")
    else:
        st.info("📝 No previously generated code found. Generate code to see it here.")
        st.markdown("---")
    
    # Initialize code generation state
    if "show_code_generator" not in st.session_state:
        st.session_state.show_code_generator = False
    if "generated_code" not in st.session_state:
        st.session_state.generated_code = None
    if "selected_test_case_for_code" not in st.session_state:
        st.session_state.selected_test_case_for_code = None
    
    # Generate Code button
    if st.button("🚀 Generate Code", type="primary", use_container_width=False):
        st.session_state.show_code_generator = True
        st.rerun()
    
    # Show code generator UI if button was clicked
    if st.session_state.show_code_generator:
        st.markdown("---")
        st.write("**Select a test case to generate Playwright code:**")
        
        # Create test case selection options
        test_case_options = {}
        for idx, test_case in enumerate(st.session_state.test_cases):
            test_case_id = test_case.get('id', f'TC-{idx+1:02d}')
            test_case_title = test_case.get('title', f'Test Case {idx+1}')
            option_label = f"{test_case_id}: {test_case_title}"
            test_case_options[option_label] = idx
        
        if test_case_options:
            selected_option = st.selectbox(
                "Choose Test Case",
                options=list(test_case_options.keys()),
                key="test_case_selector",
                help="Select a test case to generate Playwright code for"
            )
            
            selected_idx = test_case_options[selected_option]
            selected_test_case = st.session_state.test_cases[selected_idx]
            
            # Display selected test case details
            with st.expander("📋 Selected Test Case Details", expanded=False):
                st.write(f"**ID:** {selected_test_case.get('id', 'N/A')}")
                st.write(f"**Title:** {selected_test_case.get('title', 'N/A')}")
                st.write("**Steps:**")
                steps = selected_test_case.get('steps', [])
                if isinstance(steps, list) and len(steps) > 0:
                    if isinstance(steps[0], dict):
                        # Steps are in DataFrame format
                        for step_dict in steps:
                            step_text = step_dict.get('Step', '')
                            if step_text:
                                st.write(f"- {step_text}")
                    else:
                        # Steps are in list format
                        for step in steps:
                            st.write(f"- {step}")
                else:
                    st.write("No steps available")
                
                st.write("**Expected Results:**")
                expected_results = selected_test_case.get('expected_results', [])
                if expected_results:
                    for result in expected_results:
                        st.write(f"- {result}")
                else:
                    st.write("No expected results available")
            
            # Framework path input for code generation
            st.markdown("---")
            st.markdown("### 📂 Framework Path")
            fw_path_input = st.text_input(
                "Local framework repository path:",
                value=st.session_state.get("framework_path", ""),
                placeholder="/Users/.../AutomationRepo/pantheon-regression-playwright",
                key="fw_path_codegen_input",
                help="Path to your Playwright JS framework (page-objects/, tests/, etc.)"
            )
            if fw_path_input and fw_path_input.strip():
                st.session_state.framework_path = fw_path_input.strip()

            st.markdown("---")

            # Direct generate button — no recording needed
            test_case_id = selected_test_case.get('id', 'TC-01')
            if st.button("✨ Generate Playwright Code", type="primary", key="generate_code_btn"):
                test_case_title = selected_test_case.get('title', 'Test Case')

                steps_list = []
                steps = selected_test_case.get('steps', [])
                if isinstance(steps, list) and len(steps) > 0:
                    if isinstance(steps[0], dict):
                        steps_list = [step_dict.get('Step', '') for step_dict in steps if step_dict.get('Step', '').strip()]
                    else:
                        steps_list = [str(step) for step in steps if str(step).strip()]

                if not steps_list:
                    st.error("❌ No test steps available. Please ensure the test case has steps.")
                    st.stop()

                expected_list = selected_test_case.get('expected_results', [])
                if not expected_list:
                    expected_list = []

                first_name = st.session_state.get("first_name", "")
                last_name = st.session_state.get("last_name", "")
                ticket_id = st.session_state.get("current_ticket_id", "")
                fw_path = st.session_state.get("framework_path", "").strip() or None

                with st.spinner("Generating Playwright code..."):
                    result = handle_generate_code(
                        test_case_id=test_case_id,
                        test_case_title=test_case_title,
                        test_steps=steps_list,
                        expected_results=expected_list,
                        provider=provider,
                        model=model,
                        first_name=first_name,
                        last_name=last_name,
                        ticket_id=ticket_id,
                        framework_path=fw_path,
                        preconditions=selected_test_case.get('preconditions', ''),
                        test_data=str(selected_test_case.get('test_data', '')),
                    )

                if result["success"]:
                    st.session_state.generated_code = result.get("formatted", {})
                    st.session_state.generated_code_raw = result.get("code", {})
                    st.session_state.selected_test_case_for_code = {
                        "id": test_case_id,
                        "title": test_case_title,
                    }
                    st.session_state.code_history = get_all_cached_codes()
                    if result.get("cached"):
                        st.success("✅ Code loaded from cache!")
                    else:
                        st.success("✅ Code generated successfully!")
                    st.rerun()
                else:
                    st.error(f"❌ {result.get('error', 'Failed to generate code')}")
        else:
            st.warning("⚠️ No test cases available. Please generate test cases first.")
    
# ============================================================================
# DISPLAY GENERATED CODE
# ============================================================================
if st.session_state.get("generated_code"):
    st.divider()
    st.subheader("📝 Generated Playwright Code")

    selected_tc = st.session_state.selected_test_case_for_code
    if selected_tc:
        st.info(f"**Generated for:** {selected_tc.get('id', 'N/A')} - {selected_tc.get('title', 'N/A')}")

    code = st.session_state.generated_code

    # Detect new vs legacy format
    _is_new_format = bool(code.get("page_object_path") or code.get("test_code"))

    if _is_new_format:
        # ---- NEW FORMAT: page object + test spec file (JavaScript) ----
        tab1, tab2, tab3 = st.tabs([
            "📌 Page Object (New Selectors & Methods)",
            "🧪 Test Spec (.spec.js)",
            "🔍 Match with Existing Framework",
        ])

        with tab1:
            st.markdown("### 📌 Page Object Additions")
            if code.get("page_object_path"):
                st.info(f"**Target file:** `{code['page_object_path']}`")
            if code.get("page_class_name"):
                st.write(f"**Class:** `{code['page_class_name']}`")

            # DRY summary
            reused_sel = code.get("reused_selectors", [])
            reused_meth = code.get("reused_methods", [])
            if reused_sel or reused_meth:
                with st.expander("✅ Reused from existing framework (DRY)", expanded=False):
                    if reused_sel:
                        st.write("**Selectors reused:** " + ", ".join(reused_sel))
                    if reused_meth:
                        st.write("**Methods reused:** " + ", ".join(reused_meth))

            if code.get("new_selectors"):
                st.markdown("**New selectors to add to the selectors object:**")
                st.code(code["new_selectors"], language="javascript", line_numbers=True)
            else:
                st.success("No new selectors needed — all exist in the framework.")

            if code.get("new_methods"):
                st.markdown("**New methods to add inside the class:**")
                st.code(code["new_methods"], language="javascript", line_numbers=True)
            else:
                st.success("No new methods needed — all exist in the framework.")

            if code.get("new_selectors") or code.get("new_methods"):
                if st.button("💾 Save to framework repo", key="save_page_obj_btn"):
                    try:
                        raw_code = st.session_state.get("generated_code_raw", {})
                        written = save_generated_files(raw_code)
                        if written.get("page_object"):
                            st.success(f"✅ Saved page object to: {written['page_object']}")
                        else:
                            st.warning("No page object changes to save.")
                    except Exception as e:
                        st.error(f"❌ Error saving: {e}")

        with tab2:
            st.markdown("### 🧪 Generated Test Spec")
            if code.get("test_file_path"):
                st.info(f"**Target file:** `{code['test_file_path']}`")

            if code.get("test_code"):
                st.code(code["test_code"], language="javascript", line_numbers=True)
                st.download_button(
                    label="📥 Download spec file",
                    data=code["test_code"],
                    file_name=os.path.basename(code.get("test_file_path", "test_generated.spec.js")),
                    mime="text/javascript",
                    key="download_test_btn",
                )
                if st.button("💾 Save spec to framework repo", key="save_test_btn"):
                    try:
                        raw_code = st.session_state.get("generated_code_raw", {})
                        written = save_generated_files(raw_code)
                        if written.get("test_file"):
                            st.success(f"✅ Saved test file to: {written['test_file']}")
                        else:
                            st.warning("No test file to save.")
                    except Exception as e:
                        st.error(f"❌ Error saving: {e}")
            else:
                st.info("No test code generated.")

    else:
        # ---- LEGACY FORMAT: locators / reusable_functions / test_functions ----
        tab1, tab2, tab3, tab4 = st.tabs([
            "📌 Section 1: Locators & Reusable Functions",
            "🔧 Section 2: Test Functions",
            "🔍 Section 3: Match with Existing Framework",
            "🤖 Section 4: Cursor Prompt",
        ])

        with tab1:
            st.markdown("### 📌 Locators and Reusable Functions")
            st.write("Copy the locators and reusable functions below. These should be added to your page class.")

            st.markdown("#### 🐍 Python")
            if code.get("locators_python"):
                st.markdown("**Locators:**")
                st.code(code["locators_python"], language="python", line_numbers=True)
            else:
                st.info("No Python locators generated.")

            st.markdown("---")

            if code.get("reusable_functions_python"):
                st.markdown("**Reusable Functions:**")
                st.code(code["reusable_functions_python"], language="python", line_numbers=True)
            else:
                st.info("No Python reusable functions generated.")

        with tab2:
            st.markdown("### 🔧 Test-Specific Reusable Functions (POM-based)")
            st.write("Copy the test-specific functions below.")

            st.markdown("#### 🐍 Python")
            if code.get("test_functions_python"):
                st.code(code["test_functions_python"], language="python", line_numbers=True)
            else:
                st.info("No Python test functions generated.")

    with tab3:
        st.markdown("### 🔍 Match with Existing Framework")
        st.markdown("Validate generated code against your existing Playwright framework and get suggestions for missing functions/locators only.")

        # Initialize session state for framework matching
        if "framework_path" not in st.session_state:
            st.session_state.framework_path = ""
        if "framework_scan_result" not in st.session_state:
            st.session_state.framework_scan_result = None
        if "framework_suggestions" not in st.session_state:
            st.session_state.framework_suggestions = None

        # Framework path input
        col_path1, col_path2 = st.columns([3, 1])
        with col_path1:
            framework_path = st.text_input(
                "📍 Locate your framework:",
                value=st.session_state.framework_path,
                placeholder="/Users/.../AutomationRepo/pantheon-regression-playwright",
                key="framework_path_input",
                help="Enter the root path of your Playwright framework (should contain 'page-objects' folder)"
            )

        with col_path2:
            if st.button("📂 Scan", type="primary", use_container_width=True, key="scan_framework_btn"):
                if framework_path and framework_path.strip():
                    framework_path = framework_path.strip()
                    st.session_state.framework_path = framework_path

                    # Normalize path for cross-platform compatibility
                    framework_path = os.path.normpath(framework_path)

                    # If path doesn't contain pantheon-regression-playwright, append it
                    if "pantheon-regression-playwright" not in framework_path:
                        framework_path = os.path.join(framework_path, "pantheon-regression-playwright")

                    # Check for page-objects folder
                    page_objects_path = os.path.join(framework_path, "page-objects")
                    if not os.path.exists(page_objects_path):
                        st.warning(f"⚠️ 'page-objects' folder not found at: {page_objects_path}")
                        st.info("💡 Expected structure: .../pantheon-regression-playwright/page-objects/{portal_name}/*.js")
                    else:
                        # Scan for all .js files in portal directories
                        found_files = []
                        portal_names = []

                        if os.path.isdir(page_objects_path):
                            try:
                                for item in os.listdir(page_objects_path):
                                    portal_dir = os.path.join(page_objects_path, item)
                                    if os.path.isdir(portal_dir):
                                        js_files = [f for f in os.listdir(portal_dir) if f.endswith('.js')]
                                        if js_files:
                                            portal_names.append(item)
                                            for js_file in js_files:
                                                found_files.append(os.path.join(portal_dir, js_file))
                            except Exception as e:
                                st.error(f"❌ Error scanning: {str(e)}")

                        if found_files:
                            # Read framework code files and store content
                            framework_code_content = {}
                            for file_path in found_files:
                                try:
                                    with open(file_path, 'r', encoding='utf-8') as f:
                                        framework_code_content[file_path] = f.read()
                                except Exception as e:
                                    print(f"Error reading {file_path}: {e}")
                            
                            st.session_state.framework_scan_result = {
                                "success": True,
                                "files_found": found_files,
                                "portal_names": list(set(portal_names)),
                                "count": len(found_files),
                                "base_path": framework_path,
                                "framework_code": framework_code_content  # Store code content
                            }
                            st.success(f"✅ Scan successful! Found {len(found_files)} JavaScript file(s) across {len(set(portal_names))} portal(s).")
                            st.info("💡 Ready to match with existing framework...")

                            with st.expander("📋 Found Framework Files", expanded=True):
                                for portal in sorted(set(portal_names)):
                                    st.markdown(f"**{portal}:**")
                                    portal_files = [f for f in found_files if f'/page-objects/{portal}/' in f.replace(os.sep, '/') or f'\\page-objects\\{portal}\\' in f]
                                    for file_path in portal_files:
                                        filename = os.path.basename(file_path)
                                        st.code(f"{portal}/{filename}", language=None)
                        else:
                            st.warning("⚠️ No JavaScript files found in portal directories.")
                            st.info("💡 Expected structure: .../pantheon-regression-playwright/page-objects/{portal_name}/*.js")
                            st.info(f"💡 Scanned path: {page_objects_path}")
                else:
                    st.warning("⚠️ Please enter a framework path.")

        # Portal selection (optional)
        if st.session_state.get("framework_scan_result") and st.session_state.framework_scan_result.get("success"):
            st.markdown("#### Optional: Select Specific Portal")

            portal_names = st.session_state.framework_scan_result.get("portal_names", [])

            if portal_names:
                portal_options = ["All Portals"] + sorted(portal_names)
                selected_portal = st.selectbox(
                    "Portal Name (optional):",
                    options=portal_options,
                    index=0,
                    key="framework_portal_select",
                    help="Select a specific portal to match, or 'All Portals' to match against all"
                )

                portal_name = None if selected_portal == "All Portals" else selected_portal

                if selected_portal != "All Portals":
                    st.info(f"💡 Will match against: {selected_portal} portal")
                else:
                    st.info(f"💡 Will match against all {len(portal_names)} portals")
            else:
                portal_name = None
                st.info("💡 Will scan all portals in page-objects folder")

            # Store framework and generated code for JavaScript access
            framework_code_for_js = ""
            if st.session_state.get("framework_scan_result") and st.session_state.framework_scan_result.get("framework_code"):
                # Filter by portal if specified
                framework_code_dict = st.session_state.framework_scan_result.get("framework_code", {})
                if portal_name:
                    # Filter files for specific portal
                    filtered_code = {}
                    for file_path, content in framework_code_dict.items():
                        if f'/page-objects/{portal_name}/' in file_path.replace(os.sep, '/') or f'\\page-objects\\{portal_name}\\' in file_path:
                            filtered_code[file_path] = content
                    framework_code_for_js = "\n\n".join([f"// File: {path}\n{content}" for path, content in filtered_code.items()])
                else:
                    framework_code_for_js = "\n\n".join([f"// File: {path}\n{content}" for path, content in framework_code_dict.items()])
            
            # Get generated code for JavaScript comparison
            generated_code_for_js = ""
            if st.session_state.get("generated_code"):
                code = st.session_state.generated_code
                code_parts = []
                # New format (page_object / test_file)
                if code.get("new_selectors"):
                    code_parts.append("// New Selectors:\n" + code["new_selectors"])
                if code.get("new_methods"):
                    code_parts.append("\n// New Methods:\n" + code["new_methods"])
                if code.get("test_code"):
                    code_parts.append("\n// Test Spec:\n" + code["test_code"])
                # Legacy format fallback
                if not code_parts:
                    if code.get("locators_javascript"):
                        code_parts.append("// Locators:\n" + code["locators_javascript"])
                    if code.get("reusable_functions_javascript"):
                        code_parts.append("\n// Reusable Functions:\n" + code["reusable_functions_javascript"])
                    if code.get("test_functions_javascript"):
                        code_parts.append("\n// Test Functions:\n" + code["test_functions_javascript"])
                generated_code_for_js = "\n".join(code_parts)
            
            # Inject JavaScript for comparison (hidden data storage)
            if framework_code_for_js and generated_code_for_js:
                # Escape HTML special characters for safe embedding
                import html
                framework_code_escaped = html.escape(framework_code_for_js)
                generated_code_escaped = html.escape(generated_code_for_js)
                
                st.markdown(
                    f"""
                    <div id="framework-code-data" style="display: none;">{framework_code_escaped}</div>
                    <div id="generated-code-data" style="display: none;">{generated_code_escaped}</div>
                    """,
                    unsafe_allow_html=True
                )
            
            # Match button - Agent-based comparison
            if st.button("🔍 Match with Existing Framework", type="primary", use_container_width=True, key="match_framework_btn"):
                if not st.session_state.get("generated_code"):
                    st.warning("⚠️ Please generate code first before matching with framework.")
                elif not st.session_state.get("framework_scan_result") or not st.session_state.framework_scan_result.get("framework_code"):
                    st.warning("⚠️ Please scan framework first before matching.")
                else:
                    # Log button click
                    import sys
                    from datetime import datetime
                    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    print(f"\n[{timestamp}] ========================================", flush=True)
                    print(f"[{timestamp}] 🔍 MATCH FRAMEWORK BUTTON CLICKED", flush=True)
                    print(f"[{timestamp}] Provider: {provider}, Model: {model}", flush=True)
                    print(f"[{timestamp}] ========================================\n", flush=True)
                    sys.stdout.flush()
                    
                    with st.spinner("Analyzing existing framework and comparing with generated code..."):
                        try:
                            # Ensure API key is set in environment
                            env_var_map = {
                                "OpenAI": "OPENAI_API_KEY",
                                "Anthropic": "ANTHROPIC_API_KEY",
                                "OpenRouter": "OPENROUTER_API_KEY"
                            }
                            
                            api_key_env_var = env_var_map.get(provider)
                            if api_key_env_var:
                                # Get API key from session state
                                if provider == "OpenAI":
                                    api_key = st.session_state.get("openai_key", "")
                                elif provider == "Anthropic":
                                    api_key = st.session_state.get("anthropic_key", "")
                                elif provider == "OpenRouter":
                                    api_key = st.session_state.get("openrouter_key", "")
                                else:
                                    api_key = ""
                                
                                if api_key:
                                    os.environ[api_key_env_var] = api_key
                                    print(f"[{timestamp}] ✅ API key set in environment for {provider}", flush=True)
                                    sys.stdout.flush()
                                elif not os.getenv(api_key_env_var):
                                    print(f"[{timestamp}] ❌ API key not found for {provider}", flush=True)
                                    sys.stdout.flush()
                                    st.error(f"❌ {provider} API key not found. Please configure it in Settings.")
                                    st.stop()
                            
                            print(f"[{timestamp}] Calling handle_match_with_framework()...", flush=True)
                            sys.stdout.flush()
                            
                            # Call the agent-based matching function
                            result = handle_match_with_framework(
                                framework_path=st.session_state.framework_path,
                                generated_code_json=st.session_state.generated_code,
                                portal_name=portal_name,
                                test_case_id=st.session_state.get("selected_test_case_for_code", {}).get("id"),
                                ticket_id=st.session_state.get("current_ticket_id"),
                                provider=provider,
                                model=model
                            )
                            
                            timestamp2 = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                            print(f"[{timestamp2}] handle_match_with_framework() returned", flush=True)
                            print(f"[{timestamp2}] Success: {result.get('success')}", flush=True)
                            sys.stdout.flush()

                            if result.get("success"):
                                st.session_state.framework_suggestions = result.get("result")
                                st.session_state.framework_suggestions_file = result.get("output_file")
                                st.success("✅ Framework matching completed!")
                                st.rerun()
                            else:
                                error_msg = result.get('error', 'Failed to match with framework')
                                timestamp3 = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                                print(f"[{timestamp3}] ❌ ERROR: {error_msg}", flush=True)
                                sys.stdout.flush()
                                st.error(f"❌ {error_msg}")
                        except Exception as e:
                            timestamp4 = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                            print(f"[{timestamp4}] ❌ EXCEPTION in button handler: {str(e)}", flush=True)
                            import traceback
                            exc_traceback = traceback.format_exc()
                            print(f"[{timestamp4}] Traceback:\n{exc_traceback}", flush=True)
                            sys.stdout.flush()
                            st.error(f"❌ Error: {str(e)}")
                            with st.expander("Error Details"):
                                st.code(exc_traceback)

        # Display suggestions if available
        if st.session_state.get("framework_suggestions"):
            st.divider()
            st.markdown("### 📝 Suggested Missing Code (JavaScript Only)")

            suggestions = st.session_state.framework_suggestions.get("suggestions", {})
            analysis = st.session_state.framework_suggestions.get("analysis", {})

            if analysis:
                st.markdown("#### 📊 Analysis Results")
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.metric("Existing Locators", analysis.get("existing_locators_count", 0))
                with col2:
                    st.metric("Existing Functions", analysis.get("existing_functions_count", 0))
                with col3:
                    st.metric("New Locators", analysis.get("new_locators_count", 0))
                with col4:
                    st.metric("New Functions", analysis.get("new_functions_count", 0))

                if analysis.get("matched_locators"):
                    with st.expander("✅ Matched Locators (Already Exist)", expanded=False):
                        st.write(", ".join(analysis.get("matched_locators", [])))

                if analysis.get("matched_functions"):
                    with st.expander("✅ Matched Functions (Already Exist)", expanded=False):
                        st.write(", ".join(analysis.get("matched_functions", [])))

            if suggestions:
                st.markdown("#### 💡 Suggested Missing Code")

                if suggestions.get("locators", {}).get("javascript"):
                    st.markdown("**Missing Locators:**")
                    st.code(suggestions["locators"]["javascript"], language="javascript", line_numbers=True)
                    st.download_button(
                        label="📋 Copy Locators",
                        data=suggestions["locators"]["javascript"],
                        file_name="suggested_locators.js",
                        mime="text/javascript",
                        key="copy_locators_btn_tab3"
                    )

                st.markdown("---")

                if suggestions.get("reusable_functions", {}).get("javascript"):
                    st.markdown("**Missing Reusable Functions:**")
                    st.code(suggestions["reusable_functions"]["javascript"], language="javascript", line_numbers=True)
                    st.download_button(
                        label="📋 Copy Reusable Functions",
                        data=suggestions["reusable_functions"]["javascript"],
                        file_name="suggested_reusable_functions.js",
                        mime="text/javascript",
                        key="copy_reusable_btn_tab3"
                    )

                st.markdown("---")

                if suggestions.get("test_functions", {}).get("javascript"):
                    st.markdown("**Missing Test Functions:**")
                    st.code(suggestions["test_functions"]["javascript"], language="javascript", line_numbers=True)
                    st.download_button(
                        label="📋 Copy Test Functions",
                        data=suggestions["test_functions"]["javascript"],
                        file_name="suggested_test_functions.js",
                        mime="text/javascript",
                        key="copy_test_btn_tab3"
                    )

                if st.session_state.get("framework_suggestions_file"):
                    import json
                    with open(st.session_state.framework_suggestions_file, 'r') as f:
                        suggestions_json = json.dumps(json.load(f), indent=2)

                    st.markdown("---")
                    st.download_button(
                        label="💾 Download Full Suggestions JSON",
                        data=suggestions_json,
                        file_name="suggested_final_code_AfterverifyingExistingFramework.json",
                        mime="application/json",
                        key="download_suggestions_json_btn_tab3",
                        help="Save suggestions for future reference"
                    )
                    st.info(f"💡 Suggestions saved to: {st.session_state.framework_suggestions_file}")

            if st.session_state.framework_suggestions.get("notes"):
                st.markdown("#### 📝 Notes")
                st.info(st.session_state.framework_suggestions.get("notes"))

    if not _is_new_format:
        with tab4:
            st.markdown("### 🤖 Cursor AI Prompt")
            st.write("Copy the prompt below and paste it into Cursor AI to integrate the generated code into your page classes:")
            if code.get("cursor_prompt"):
                st.code(code["cursor_prompt"], language="text", line_numbers=False)
                st.info("💡 **Tip:** Copy this prompt and paste it into Cursor AI. It will help you integrate the code following POM and DRY principles.")
            else:
                st.info("No Cursor prompt generated.")

    # Clear generated code button
    st.markdown("---")
    if st.button("🗑️ Clear Generated Code", type="secondary"):
        st.session_state.generated_code = None
        st.session_state.selected_test_case_for_code = None
        st.rerun()

# ============================================================================
# TICKET HISTORY TABLE
# ============================================================================

st.divider()
st.subheader("📋 Generated Tickets History")

# Get ticket history
ticket_history = st.session_state.get("ticket_history", [])

if ticket_history:
    history_df = get_ticket_history_table_data(ticket_history)
    st.dataframe(
        history_df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Ticket ID": st.column_config.TextColumn("Ticket ID", width="small"),
            "Summary": st.column_config.TextColumn("Summary", width="large"),
            "Test Cases": st.column_config.NumberColumn("Test Cases", width="small"),
            "Generated Date": st.column_config.TextColumn("Generated Date", width="medium")
        }
    )

    st.write("**Select a ticket to load its test cases:**")
    selected_ticket_ids = st.multiselect(
        "Select Ticket(s)",
        options=[entry.get("ticket_id", "") for entry in ticket_history],
        key="ticket_selector",
        help="Select one or more tickets to view their test cases"
    )

    if selected_ticket_ids:
        if st.button("📂 Load Selected Ticket", type="primary"):
            selected_ticket_id = selected_ticket_ids[0]
            ticket_entry = get_ticket_history_entry(ticket_history, selected_ticket_id)

            if ticket_entry:
                st.session_state.test_cases = ticket_entry.get("test_cases", [])
                st.session_state.current_ticket_id = selected_ticket_id
                st.session_state.valid_jira_ticket = True
                st.success(f"✅ Loaded test cases for {selected_ticket_id}")
                st.rerun()

    col1, col2 = st.columns([4, 1])
    with col2:
        if st.button("🗑️ Clear History", type="secondary"):
            st.session_state.ticket_history = clear_ticket_history()
            st.session_state.test_cases = []
            st.session_state.current_ticket_id = ""
            st.session_state.valid_jira_ticket = False
            st.success("✅ Ticket history cleared!")
            st.rerun()
else:
    st.info("📝 No tickets generated yet. Generate test cases to see them here.")

# ============================================================================
# TUTORIAL & FOOTER
# ============================================================================

# Demo/Tutorial section (placeholder for future GIF/video)
st.divider()
st.markdown("### 🎥 How it Works")
st.markdown(
    """
    <div style='text-align: center; padding: 20px; background-color: #f0f2f6; border-radius: 10px;'>
        <p style='color: #666;'>Tutorial video/GIF will be displayed here</p>
        <p style='font-size: 12px; color: #999;'>(Upload your demo GIF or video here in the future)</p>
    </div>
    """,
    unsafe_allow_html=True
)

# Footer
st.divider()
st.markdown(
    """
    <div style='text-align: center; color: #666; padding: 20px; font-size: 12px;'>
        <p>Your QA Assistant - Test Case Generator and Code Generator</p>
    </div>
    """,
    unsafe_allow_html=True
)