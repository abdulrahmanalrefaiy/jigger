#!/data/data/com.termux/files/usr/bin/bash
# Pull all latest rendered MP4 artifacts directly to Android Downloads/BarMX_Ready/
OUT="$HOME/storage/downloads/BarMX_Ready"
mkdir -p "$OUT"
cd "$HOME/jigger" || exit 1
if ! command -v gh >/dev/null 2>&1; then
  echo "Install GitHub CLI first: pkg install gh && gh auth login"
  exit 1
fi
echo "Pulling latest artifacts to $OUT ..."
gh api repos/abdulrahmanalrefaiy/jigger/actions/artifacts?per_page=20 --jq '.artifacts[] | select(.expired==false) | "\(.id) \(.name)"' | while read -r ID NAME; do
  TARGET="$OUT/${NAME}_${ID}"
  if [ -d "$TARGET" ]; then
    continue
  fi
  mkdir -p "$TARGET"
  gh api "repos/abdulrahmanalrefaiy/jigger/actions/artifacts/${ID}/zip" > "$TARGET/pack.zip" && unzip -oq "$TARGET/pack.zip" -d "$TARGET" && rm -f "$TARGET/pack.zip"
  echo "READY: $TARGET"
done
echo "Done! Open Gallery / YouTube App -> Downloads/BarMX_Ready"
