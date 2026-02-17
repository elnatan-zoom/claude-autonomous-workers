#!/bin/bash
# install.sh - Install claude-autonomous-workers into a target git repo
#
# Usage:
#   ./install.sh                   # Install into current directory
#   ./install.sh /path/to/repo     # Install into specific repo
#
# What it does:
#   1. Copies scripts/, dashboard/, templates/, data/ into <target>/.autonomous-workers/
#   2. Copies commands/ into <target>/.claude/commands/
#   3. Appends autonomous workers section to <target>/CLAUDE.md (creates if missing)
#   4. Initializes data/jobs.json from template
#   5. Makes scripts executable

set -e

SOURCE_DIR="$(cd "$(dirname "$0")" && pwd)"
TARGET_DIR="${1:-.}"
TARGET_DIR="$(cd "$TARGET_DIR" && pwd)"

# Verify target is a git repo
if [ ! -d "$TARGET_DIR/.git" ]; then
    echo "Error: $TARGET_DIR is not a git repository"
    echo "Usage: $0 [/path/to/git/repo]"
    exit 1
fi

CW_DIR="$TARGET_DIR/.autonomous-workers"

echo "Installing claude-autonomous-workers"
echo "  Source: $SOURCE_DIR"
echo "  Target: $TARGET_DIR"
echo ""

# Check if already installed
if [ -d "$CW_DIR/scripts" ]; then
    echo "Warning: .autonomous-workers/ already exists in target repo."
    read -p "Overwrite? (y/N): " confirm
    if [ "$confirm" != "y" ] && [ "$confirm" != "Y" ]; then
        echo "Aborted."
        exit 0
    fi
fi

# 1. Copy core directories
echo "Copying scripts..."
mkdir -p "$CW_DIR/scripts"
cp "$SOURCE_DIR/scripts/"*.sh "$CW_DIR/scripts/"
chmod +x "$CW_DIR/scripts/"*.sh

echo "Copying dashboard..."
mkdir -p "$CW_DIR/dashboard"
cp "$SOURCE_DIR/dashboard/dashboard.py" "$CW_DIR/dashboard/"

echo "Copying templates..."
mkdir -p "$CW_DIR/templates"
cp "$SOURCE_DIR/templates/"*.md "$CW_DIR/templates/"

echo "Copying updater..."
cp "$SOURCE_DIR/update.sh" "$CW_DIR/update.sh"
chmod +x "$CW_DIR/update.sh"

# 2. Initialize data directory
echo "Initializing data..."
mkdir -p "$CW_DIR/data"
if [ ! -f "$CW_DIR/data/jobs.json" ]; then
    cp "$SOURCE_DIR/data/jobs.json.template" "$CW_DIR/data/jobs.json"
    echo "  Created fresh jobs.json"
else
    echo "  Keeping existing jobs.json"
fi

# 3. Create config.json (port + tmux session name)
CONFIG_FILE="$CW_DIR/config.json"
REPO_NAME="$(basename "$TARGET_DIR")"
if [ ! -f "$CONFIG_FILE" ]; then
    # Auto-pick port: scan sibling repos for existing config.json files, find next available
    BASE_PORT=8420
    USED_PORTS=""
    PARENT_DIR="$(dirname "$TARGET_DIR")"
    for sibling_config in "$PARENT_DIR"/*/.autonomous-workers/config.json; do
        [ -f "$sibling_config" ] || continue
        p=$(python3 -c "import json; print(json.load(open('$sibling_config')).get('port',''))" 2>/dev/null)
        [ -n "$p" ] && USED_PORTS="$USED_PORTS $p"
    done
    PORT=$BASE_PORT
    while echo "$USED_PORTS" | grep -qw "$PORT"; do
        PORT=$((PORT + 1))
    done
    TMUX_NAME="${REPO_NAME}-dashboard"
    cat > "$CONFIG_FILE" <<EOJSON
{
  "port": $PORT,
  "tmux_session": "$TMUX_NAME"
}
EOJSON
    echo "  Created config.json (port=$PORT, tmux=$TMUX_NAME)"
else
    PORT=$(python3 -c "import json; print(json.load(open('$CONFIG_FILE')).get('port','8420'))" 2>/dev/null)
    TMUX_NAME=$(python3 -c "import json; print(json.load(open('$CONFIG_FILE')).get('tmux_session','dashboard'))" 2>/dev/null)
    echo "  Keeping existing config.json (port=$PORT, tmux=$TMUX_NAME)"
fi

# 3. Copy slash commands
echo "Copying slash commands..."
mkdir -p "$TARGET_DIR/.claude/commands"
cp "$SOURCE_DIR/commands/"autonomous-*.md "$TARGET_DIR/.claude/commands/"

# 4. Update CLAUDE.md
CLAUDE_MD="$TARGET_DIR/CLAUDE.md"
SNIPPET_FILE="$SOURCE_DIR/templates/claude-md-snippet.md"
MARKER="### Autonomous Workers"

if [ -f "$CLAUDE_MD" ]; then
    if grep -q "$MARKER" "$CLAUDE_MD"; then
        echo "Replacing autonomous workers section in CLAUDE.md..."
        # Extract everything before the marker
        BEFORE="$(sed -n "/$MARKER/q;p" "$CLAUDE_MD")"
        # Extract everything after the section (next ### heading or EOF)
        AFTER="$(sed -n "/$MARKER/,\$p" "$CLAUDE_MD" | tail -n +2 | sed -n '/^### /,$p')"
        # Rebuild: before + snippet + after
        {
            printf '%s\n' "$BEFORE"
            cat "$SNIPPET_FILE"
            if [ -n "$AFTER" ]; then
                echo ""
                printf '%s\n' "$AFTER"
            fi
        } > "$CLAUDE_MD.tmp"
        mv "$CLAUDE_MD.tmp" "$CLAUDE_MD"
    else
        echo "Appending autonomous workers section to CLAUDE.md..."
        echo "" >> "$CLAUDE_MD"
        cat "$SNIPPET_FILE" >> "$CLAUDE_MD"
    fi
else
    echo "Creating CLAUDE.md with autonomous workers section..."
    echo "# CLAUDE.md" > "$CLAUDE_MD"
    echo "" >> "$CLAUDE_MD"
    cat "$SNIPPET_FILE" >> "$CLAUDE_MD"
fi

# 5. Add .autonomous-workers/data/ to .gitignore if not already there
GITIGNORE="$TARGET_DIR/.gitignore"
if [ -f "$GITIGNORE" ]; then
    if ! grep -q ".autonomous-workers/data/jobs.json" "$GITIGNORE"; then
        echo "" >> "$GITIGNORE"
        echo "# Autonomous workers runtime data" >> "$GITIGNORE"
        echo ".autonomous-workers/data/jobs.json" >> "$GITIGNORE"
        echo ".autonomous-workers/data/dashboard.html" >> "$GITIGNORE"
        echo ".autonomous-workers/config.json" >> "$GITIGNORE"
        echo "Updated .gitignore"
    fi
else
    echo "# Autonomous workers runtime data" > "$GITIGNORE"
    echo ".autonomous-workers/data/jobs.json" >> "$GITIGNORE"
    echo ".autonomous-workers/data/dashboard.html" >> "$GITIGNORE"
    echo ".autonomous-workers/config.json" >> "$GITIGNORE"
    echo "Created .gitignore"
fi

echo ""
echo "Installation complete!"
echo ""
echo "Installed to:"
echo "  Scripts:    $CW_DIR/scripts/"
echo "  Dashboard:  $CW_DIR/dashboard/"
echo "  Templates:  $CW_DIR/templates/"
echo "  Data:       $CW_DIR/data/"
echo "  Config:     $CW_DIR/config.json"
echo "  Updater:    $CW_DIR/update.sh"
echo "  Commands:   $TARGET_DIR/.claude/commands/autonomous-*.md"
echo ""
echo "Dashboard:"
echo "  Port: $PORT  (http://127.0.0.1:$PORT)"
echo "  tmux: $TMUX_NAME"
echo ""
echo "Quick start:"
echo "  /autonomous-start \"your task description\""
echo ""
echo "Requirements: tmux, jq, claude (Claude Code CLI)"
