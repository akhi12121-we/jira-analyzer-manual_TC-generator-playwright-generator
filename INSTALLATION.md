# Installation Guide - QA Agentic Framework

This guide will help you install and configure the QA Agentic Framework Test Case Generator and Playwright Code Generator on macOS.

## Table of Contents
- [Prerequisites](#prerequisites)
- [Step-by-Step Installation](#step-by-step-installation)
- [Configuration](#configuration)
- [Running the Application](#running-the-application)
- [Troubleshooting](#troubleshooting)
- [Common Issues & Solutions](#common-issues--solutions)

---

## Prerequisites

### System Requirements
- **macOS** 10.15 (Catalina) or later
- **Python 3.13** (required version: >=3.13,<3.14)
- **Homebrew** (package manager for macOS)
- **Internet connection** for downloading dependencies

### Required Tools
1. **Homebrew** - Package manager
2. **Python 3.13** - Programming language
3. **uv** - Fast Python package manager
4. **Git** - Version control (usually pre-installed)

---

## Step-by-Step Installation

### Step 1: Install Homebrew

If you don't have Homebrew installed:

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

**For Apple Silicon Macs (M1/M2/M3):**
After installation, you may need to add Homebrew to your PATH:
```bash
echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
eval "$(/opt/homebrew/bin/brew shellenv)"
```

Verify installation:
```bash
brew --version
```

### Step 2: Install Python 3.13

```bash
brew install python@3.13
```

Verify installation:
```bash
python3.13 --version
# Should output: Python 3.13.x
```

**Note:** If you have multiple Python versions, ensure Python 3.13 is accessible:
```bash
which python3.13
```

### Step 3: Install uv (Python Package Manager)

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

After installation, restart your terminal or reload your shell configuration:
```bash
source ~/.zshrc
# or
source ~/.bash_profile
```

Verify installation:
```bash
uv --version
```

**Alternative installation method (via Homebrew):**
```bash
brew install uv
```

### Step 4: Clone or Navigate to Project Directory

If you have the project in a repository:
```bash
git clone <repository-url>
cd jiraTCGeneratorAndPlaywrightCodeGenerator
```

Or if you already have the project:
```bash
cd /path/to/jiraTCGeneratorAndPlaywrightCodeGenerator
```

### Step 5: Pin Python Version

This ensures the project uses the correct Python version:
```bash
uv python pin 3.13
```

This command will:
- Create/update `.python-version` file
- Ensure Python 3.13 is used for this project

Verify:
```bash
cat .python-version
# Should show: 3.13
```

### Step 6: Install Project Dependencies

Install all required packages:
```bash
uv sync
```

This command will:
- Create a virtual environment (`.venv`)
- Install Python 3.13 if not already available
- Install all dependencies from `pyproject.toml`
- Create `uv.lock` file for dependency locking

**Expected output:**
```
✓ Python 3.13.x installed
✓ Virtual environment created
✓ Dependencies installed
```

### Step 7: Install Playwright Browsers

Playwright requires browser binaries to be installed separately:
```bash
uv run playwright install
```

This installs:
- Chromium
- Firefox
- WebKit

**Note:** This may take a few minutes depending on your internet speed.

### Step 8: Configure Environment Variables

1. Copy the example environment file:
```bash
cp env.example .env
```

2. Edit `.env` file and add your API keys:
```bash
# Open in your preferred editor
nano .env
# or
open -a TextEdit .env
```

3. Add your API keys:
```env
# OpenAI
OPENAI_API_KEY=your_openai_api_key_here

# Anthropic (optional)
ANTHROPIC_API_KEY=your_anthropic_api_key_here

# OpenRouter (optional)
OPENROUTER_API_KEY=your_openrouter_api_key_here

# Jira Configuration (optional)
JIRA_EMAIL=your_email@example.com
JIRA_API_TOKEN=your_jira_api_token_here
JIRA_SERVER=https://your-domain.atlassian.net
```

**Important:** Never commit `.env` file to git. It's already in `.gitignore`.

---

## Configuration

### API Keys Setup

#### Option 1: Via Application UI (Recommended)
1. Start the application (see [Running the Application](#running-the-application))
2. Select your AI provider
3. Enter your API key
4. Click "Test & Save API Key"
5. The key will be automatically saved to `.env` file

#### Option 2: Manual Setup
Edit `.env` file directly as shown in Step 8 above.

### Jira Configuration (Optional)

If you want to publish test cases to Jira:

1. Get your Jira API token:
   - Go to: https://id.atlassian.com/manage-profile/security/api-tokens
   - Click "Create API token"
   - Copy the token

2. Add to `.env`:
```env
JIRA_EMAIL=your_email@example.com
JIRA_API_TOKEN=your_api_token_here
JIRA_SERVER=https://your-domain.atlassian.net
```

---

## Running the Application

### Local Access Only (Default)

Run the application locally:
```bash
uv run streamlit run app.py
```

Access at: `http://localhost:8501`

### Network Access (Share with Team on Same WiFi)

**Option 1: Using Startup Script (Recommended)**
```bash
chmod +x start-network.sh
./start-network.sh
```

**Option 2: Manual Command**
```bash
uv run streamlit run app.py --server.address=0.0.0.0 --server.port=8501
```

Find your Mac's IP address:
```bash
ipconfig getifaddr en0
```

Share URL: `http://YOUR_IP:8501`

### Public Access (ngrok - Works from Anywhere)

For managed/corporate Macs or external access:

1. Install ngrok (if not already installed):
```bash
brew install ngrok/ngrok/ngrok
```

2. Authenticate ngrok (one-time setup):
```bash
# Sign up at: https://dashboard.ngrok.com/signup
# Get authtoken from: https://dashboard.ngrok.com/get-started/your-authtoken
ngrok config add-authtoken YOUR_TOKEN
```

3. Run ngrok setup:
```bash
chmod +x ngrok-setup.sh
./ngrok-setup.sh
```

This will:
- Start Streamlit on port 8501
- Create a public ngrok URL
- Display the URL in the terminal

**Get ngrok URL anytime:**
```bash
./get-ngrok-url.sh
```

Or visit: `http://127.0.0.1:4040` (ngrok web interface)

---

## Troubleshooting

### Verification Checklist

Run these commands to verify your installation:

```bash
# 1. Check Python version
uv run python --version
# Expected: Python 3.13.x

# 2. Check uv is installed
uv --version

# 3. Check .python-version file
cat .python-version
# Expected: 3.13

# 4. Check virtual environment exists
ls -la .venv

# 5. Check dependencies installed
uv pip list

# 6. Check Playwright browsers
uv run playwright --version
```

---

## Common Issues & Solutions

### Issue 1: "Python 3.13 not found"

**Error:**
```
error: The Python request from `.python-version` resolved to Python 3.14.0, 
which is incompatible with the project's Python requirement: `==3.13.*`
```

**Solution:**
```bash
# Install Python 3.13
brew install python@3.13

# Pin the correct version
uv python pin 3.13

# Verify
cat .python-version
# Should show: 3.13
```

### Issue 2: "uv: command not found"

**Solution:**
```bash
# Reinstall uv
curl -LsSf https://astral.sh/uv/install.sh | sh
source ~/.zshrc

# Or via Homebrew
brew install uv

# Verify
uv --version
```

### Issue 3: "Architecture mismatch" (Intel vs Apple Silicon)

**Check your architecture:**
```bash
uname -m
# arm64 = Apple Silicon (M1/M2/M3)
# x86_64 = Intel
```

**For Apple Silicon:**
```bash
# Ensure you're using native arm64 Python
arch -arm64 brew install python@3.13
```

**For Intel:**
```bash
# Use standard installation
brew install python@3.13
```

### Issue 4: "Permission denied" errors

**Solution:**
```bash
# Fix uv permissions
chmod +x ~/.cargo/bin/uv

# Or reinstall uv
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### Issue 5: "Dependency conflicts" or "Package installation failed"

**Solution:**
```bash
# Clean and reinstall
rm -rf .venv
rm -f uv.lock
uv sync

# If still failing, try with verbose output
uv sync --verbose
```

### Issue 6: "Playwright browsers not installing"

**Solution:**
```bash
# Install system dependencies
brew install libffi

# Reinstall Playwright browsers
uv run playwright install

# For specific browser
uv run playwright install chromium
```

### Issue 7: "Port 8501 already in use"

**Solution:**
```bash
# Find what's using the port
lsof -i :8501

# Kill the process (replace PID with actual process ID)
kill -9 PID

# Or use a different port
uv run streamlit run app.py --server.port=8502
```

### Issue 8: "Module not found" errors

**Solution:**
```bash
# Ensure you're using uv run
uv run streamlit run app.py

# Or activate virtual environment first
source .venv/bin/activate
streamlit run app.py
```

### Issue 9: "Streamlit not found"

**Solution:**
```bash
# Reinstall dependencies
uv sync

# Verify Streamlit is installed
uv run pip list | grep streamlit
```

### Issue 10: "Network access not working"

**Diagnostic:**
```bash
# Run network diagnostic
chmod +x network-diagnostic.sh
./network-diagnostic.sh
```

**Common fixes:**
- Ensure Streamlit is bound to `0.0.0.0` not `127.0.0.1`
- Check firewall settings
- Verify devices are on same WiFi network
- Use ngrok for managed/corporate Macs

---

## Quick Setup Script

For automated setup, you can create and run this script:

```bash
#!/bin/bash
# quick-setup.sh

set -e  # Exit on error

echo "🔧 QA Agentic Framework - Quick Setup"
echo "======================================"
echo ""

# Check Homebrew
if ! command -v brew &> /dev/null; then
    echo "📦 Installing Homebrew..."
    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
    if [[ $(uname -m) == "arm64" ]]; then
        echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
        eval "$(/opt/homebrew/bin/brew shellenv)"
    fi
else
    echo "✅ Homebrew already installed"
fi

# Install Python 3.13
echo "📦 Installing Python 3.13..."
if ! command -v python3.13 &> /dev/null; then
    brew install python@3.13
else
    echo "✅ Python 3.13 already installed"
fi

# Install uv
echo "📦 Installing uv..."
if ! command -v uv &> /dev/null; then
    curl -LsSf https://astral.sh/uv/install.sh | sh
    source ~/.zshrc 2>/dev/null || source ~/.bash_profile 2>/dev/null
else
    echo "✅ uv already installed"
fi

# Pin Python version
echo "📌 Pinning Python version..."
uv python pin 3.13

# Install dependencies
echo "📦 Installing project dependencies..."
uv sync

# Install Playwright browsers
echo "🌐 Installing Playwright browsers..."
uv run playwright install

# Setup .env if it doesn't exist
if [ ! -f .env ]; then
    echo "📝 Creating .env file..."
    cp env.example .env
    echo "⚠️  Please edit .env file and add your API keys"
fi

echo ""
echo "✅ Setup complete!"
echo ""
echo "🚀 To run the application:"
echo "   uv run streamlit run app.py"
echo ""
echo "📖 For network access:"
echo "   ./start-network.sh"
echo ""
echo "🌐 For public access (ngrok):"
echo "   ./ngrok-setup.sh"
```

**To use the script:**
```bash
chmod +x quick-setup.sh
./quick-setup.sh
```

---

## Post-Installation

### First Run

1. Start the application:
```bash
uv run streamlit run app.py
```

2. Open browser: `http://localhost:8501`

3. Configure API keys via the UI

4. Start using the application!

### Updating Dependencies

To update all dependencies:
```bash
uv sync --upgrade
```

To update a specific package:
```bash
uv pip install --upgrade package-name
```

### Uninstalling

To remove the installation:
```bash
# Remove virtual environment
rm -rf .venv

# Remove lock file (optional)
rm uv.lock

# Remove .env file (optional, contains your API keys)
rm .env
```

---

## Getting Help

### Diagnostic Commands

Run these if you encounter issues:

```bash
# System information
uname -a
python3.13 --version
uv --version
brew --version

# Project status
uv run python --version
cat .python-version
ls -la .venv

# Network diagnostics
./network-diagnostic.sh
```

### Logs

Check application logs in the terminal where you ran `streamlit run app.py`.

### Additional Resources

- **Network Access Issues:** See [LOCAL_NETWORK_ACCESS.md](LOCAL_NETWORK_ACCESS.md)
- **Windows Firewall:** See [WINDOWS_FIREWALL_GUIDE.md](WINDOWS_FIREWALL_GUIDE.md)
- **ChromaDB Setup:** See [CHROMADB_SETUP.md](CHROMADB_SETUP.md)

---

## Summary

✅ **Installation Complete When:**
- [ ] Python 3.13 installed and verified
- [ ] uv installed and working
- [ ] `.python-version` file shows `3.13`
- [ ] Dependencies installed (`uv sync` completed)
- [ ] Playwright browsers installed
- [ ] `.env` file configured with API keys
- [ ] Application runs without errors

🚀 **Ready to Use:**
```bash
uv run streamlit run app.py
```

---

**Last Updated:** January 2026
**Compatible with:** macOS 10.15+, Python 3.13.x
