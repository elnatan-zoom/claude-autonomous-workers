#!/bin/bash
# update.sh - Update claude-autonomous-workers to the latest version from GitHub
#
# Usage (from within any repo where it's installed):
#   ./.autonomous-workers/update.sh
#
# What it does:
#   1. Clones the latest source from GitHub into a temp directory
#   2. Updates scripts/, dashboard/, templates/ in .autonomous-workers/
#   3. Updates slash commands in .claude/commands/
#   4. Refreshes the CLAUDE.md snippet
#   5. Updates itself (update.sh) so future updates get the latest updater
#   6. Preserves data/jobs.json and config.json (never touched)

set -e

GITHUB_URL="https://github.com/ak-9701-d/claude-autonomous-workers.git"

# Determine where we are installed
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
CW_DIR="$SCRIPT_DIR"
TARGET_DIR="$(cd "$CW_DIR/.." && pwd)"

# Verify this looks like a valid installation
if [ ! -d "$CW_DIR/scripts" ]; then
    echo "Error: This doesn't look like a valid autonomous-workers installation."
    echo "Expected to find scripts/ in $CW_DIR"
    exit 1
fi

echo "Updating claude-autonomous-workers"
echo "  Installation: $CW_DIR"
echo "  Repo: $TARGET_DIR"
echo ""

# Clone latest into temp directory
TMPDIR="$(mktemp -d)"
trap 'rm -rf "$TMPDIR"' EXIT

echo "Fetching latest from GitHub..."
git clone --depth 1 --quiet "$GITHUB_URL" "$TMPDIR/source"
SOURCE="$TMPDIR/source"

echo ""

# Track what we update
UPDATED=()

# 1. Update scripts
echo "Updating scripts..."
cp "$SOURCE/scripts/"*.sh "$CW_DIR/scripts/"
chmod +x "$CW_DIR/scripts/"*.sh
UPDATED+=("scripts/*.sh")

# 2. Update dashboard
echo "Updating dashboard..."
cp "$SOURCE/dashboard/dashboard.py" "$CW_DIR/dashboard/"
UPDATED+=("dashboard/dashboard.py")

# 3. Update templates
echo "Updating templates..."
cp "$SOURCE/templates/"*.md "$CW_DIR/templates/"
UPDATED+=("templates/*.md")

# 4. Update slash commands
echo "Updating slash commands..."
mkdir -p "$TARGET_DIR/.claude/commands"
cp "$SOURCE/commands/"autonomous-*.md "$TARGET_DIR/.claude/commands/"
UPDATED+=(".claude/commands/autonomous-*.md")

# 5. Update this script itself
echo "Updating updater..."
cp "$SOURCE/update.sh" "$CW_DIR/update.sh"
chmod +x "$CW_DIR/update.sh"
UPDATED+=("update.sh")

# 6. Refresh CLAUDE.md snippet
CLAUDE_MD="$TARGET_DIR/CLAUDE.md"
SNIPPET_FILE="$SOURCE/templates/claude-md-snippet.md"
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
        UPDATED+=("CLAUDE.md (snippet replaced)")
    else
        echo "Appending autonomous workers section to CLAUDE.md..."
        echo "" >> "$CLAUDE_MD"
        cat "$SNIPPET_FILE" >> "$CLAUDE_MD"
        UPDATED+=("CLAUDE.md (snippet appended)")
    fi
else
    echo "CLAUDE.md not found — skipping snippet update"
fi

echo ""
echo "Update complete!"
echo ""
echo "Updated:"
for item in "${UPDATED[@]}"; do
    echo "  - $item"
done
echo ""
echo "Preserved:"
echo "  - data/jobs.json"
echo "  - config.json"
