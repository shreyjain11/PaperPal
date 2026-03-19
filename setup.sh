#!/bin/bash
set -e

echo "🔬 Setting up PaperPal..."
pip install -r requirements.txt
echo "📥 Pulling Ollama model (this may take a few minutes)..."
ollama pull llama3.2
echo "✅ Setup complete! Edit paperpal/config.py with your phone number, then run:"
echo "   python -m paperpal.main"
