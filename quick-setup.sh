#!/bin/bash
# quick-setup.sh
# Automated setup script for QA Agentic Framework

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
    # Try to source shell config
    if [ -f ~/.zshrc ]; then
        source ~/.zshrc 2>/dev/null || true
    elif [ -f ~/.bash_profile ]; then
        source ~/.bash_profile 2>/dev/null || true
    fi
    # Verify uv is accessible
    if ! command -v uv &> /dev/null; then
        echo "⚠️  uv installed but not in PATH. Please restart your terminal or run:"
        echo "   source ~/.zshrc"
        echo "   Then run this script again."
        exit 1
    fi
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
    if [ -f env.example ]; then
        cp env.example .env
        echo "⚠️  Please edit .env file and add your API keys"
    else
        echo "⚠️  env.example not found. Please create .env file manually."
    fi
else
    echo "✅ .env file already exists"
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
echo ""
echo "📚 For detailed instructions, see INSTALLATION.md"
