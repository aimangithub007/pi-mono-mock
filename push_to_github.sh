#!/bin/bash
# Script to push pi-mono-mock to GitHub for the first time

set -e

GITHUB_USERNAME="aimangithub007"
REPO_NAME="pi-mono-mock"
GITHUB_URL="https://github.com/${GITHUB_USERNAME}/${REPO_NAME}.git"

echo "🚀 Pushing pi-mono-mock to GitHub..."
echo "   Username: ${GITHUB_USERNAME}"
echo "   Repo: ${REPO_NAME}"
echo ""

# Check if already initialized
if [ -d ".git" ]; then
    echo "⚠️  Git already initialized in this directory"
    echo "   Skipping git init..."
else
    echo "📦 Initializing git repository..."
    git init
fi

# Add all files
echo "📝 Adding files..."
git add .

# Commit
echo "💾 Creating initial commit..."
git commit -m "Initial commit: Pi-Mono mock agent for PaperNode testing" || echo "   (No changes to commit)"

# Check if remote exists
if git remote | grep -q "origin"; then
    echo "⚠️  Remote 'origin' already exists"
    echo "   Current remote: $(git remote get-url origin)"
    read -p "   Replace with ${GITHUB_URL}? (y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        git remote set-url origin "${GITHUB_URL}"
        echo "   ✅ Remote updated"
    fi
else
    echo "🔗 Adding remote origin..."
    git remote add origin "${GITHUB_URL}"
fi

# Set main branch
echo "🌿 Setting main branch..."
git branch -M main

# Push
echo "⬆️  Pushing to GitHub..."
echo "   (You may need to enter your GitHub credentials)"
git push -u origin main

echo ""
echo "✅ Done! Your repo is now at:"
echo "   ${GITHUB_URL%.git}"
echo ""
echo "📝 Next steps:"
echo "   1. Update database agent_types:"
echo "      UPDATE u1_agent_types SET github_url = '${GITHUB_URL}' WHERE name = 'pi-mono';"
echo ""
echo "   2. Test deployment via Telegram:"
echo "      'buat pi mono agent PM5 di local'"
