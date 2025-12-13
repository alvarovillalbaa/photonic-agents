#!/bin/bash

# CyberAgents Setup Script
# This script helps you get CyberAgents up and running quickly

set -e

echo "🚀 CyberAgents Setup"
echo "===================="

# Check if we're in the right directory
if [ ! -f "pyproject.toml" ]; then
    echo "❌ Error: Please run this script from the cyberagents project root directory"
    exit 1
fi

# Check Python version
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "📍 Python version: $python_version"

# Create virtual environment
echo "📦 Creating virtual environment..."
python3 -m venv venv

# Activate virtual environment
echo "🔧 Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo "⬆️  Upgrading pip..."
pip install --upgrade pip

# Install CyberAgents
echo "📥 Installing CyberAgents..."
pip install -e ".[dev,security]"

# Check if OpenAI Agents SDK is available
echo "🔍 Checking for OpenAI Agents SDK..."
if ! pip list | grep -q "openai-agents"; then
    echo "⚠️  OpenAI Agents SDK not found. Installing..."
    pip install openai-agents
else
    echo "✅ OpenAI Agents SDK already installed"
fi

# Create .env file if it doesn't exist
if [ ! -f ".env" ]; then
    echo "📝 Creating .env file..."
    cp env.example .env
    echo "⚠️  Please edit .env and add your OPENAI_API_KEY"
else
    echo "✅ .env file already exists"
fi

# Run basic tests
echo "🧪 Running basic tests..."
if python -c "import cyberagents; print('✅ Import successful')"; then
    echo "✅ CyberAgents import test passed"
else
    echo "❌ CyberAgents import test failed"
    exit 1
fi

# Test CLI
echo "🖥️  Testing CLI..."
if python -m cyberagents.apps.cli.main --help > /dev/null 2>&1; then
    echo "✅ CLI test passed"
else
    echo "⚠️  CLI test failed (expected in development environment)"
fi

echo ""
echo "🎉 Setup complete!"
echo ""
echo "Next steps:"
echo "1. Add your OpenAI API key to .env:"
echo "   OPENAI_API_KEY=your_key_here"
echo ""
echo "2. Test on a repository:"
echo "   cyberagents scan /path/to/your/repo --profile fast"
echo ""
echo "3. Run full test suite:"
echo "   pytest"
echo ""
echo "Happy scanning! 🔒"