#!/usr/bin/env bash
# Moves leftover files of the ORIGINAL storefront/admin templates out of the way.
# Why: an early sync copied the raw templates into apps/storefront and apps/admin; later syncs never removed
# them, so old files (e.g. src/components/search/search-modal.tsx) get compiled together with the new code.
# Nothing is deleted: files are MOVED to _stale_template_files/ (git-ignored), keeping their paths.
#   bash infrastructure/scripts/clean-stale.sh            dry run: shows what would move
#   bash infrastructure/scripts/clean-stale.sh --apply    moves them
set -euo pipefail
cd "$(dirname "$0")/../.."
LIST="infrastructure/scripts/stale-files.txt"; DEST="_stale_template_files"
APPLY=0; [ "${1:-}" = "--apply" ] && APPLY=1
found=0
while IFS= read -r f; do
  [ -e "$f" ] || continue
  found=$((found+1))
  if [ "$APPLY" = 1 ]; then mkdir -p "$DEST/$(dirname "$f")"; mv "$f" "$DEST/$f"; elif [ "$found" -le 8 ]; then echo "  would move: $f"; fi
done < "$LIST"
if [ "$APPLY" = 1 ]; then
  for d in apps/storefront/.next apps/admin/.next; do [ -d "$d" ] && { mkdir -p "$DEST/$(dirname "$d")"; mv "$d" "$DEST/$d"; }; done
  for d in apps/storefront apps/admin; do find "$d" -type d -empty -not -path '*/node_modules/*' -not -path '*/.venv/*' -delete 2>/dev/null || true; done
  echo "Moved $found stale file(s) (and the old .next build caches) into $DEST/. You can delete that folder whenever you like."
else
  echo "$found stale file(s) found. Run again with --apply to move them into $DEST/."
fi
