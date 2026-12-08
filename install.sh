#!/bin/sh
# Install CodeWithVoice on macOS.
#
#   curl -fsSL https://raw.githubusercontent.com/yoshuacas/codewithvoice/main/install.sh | sh
#
# The script downloads the latest release from GitHub, checks it against the
# checksum published with the release, copies CodeWithVoice.app to
# /Applications, and opens it. It needs no administrator password.
#
# Because curl does not mark files as downloaded from the internet, macOS
# does not show the "can't be opened" warning that a browser download gets.
#
# Options (environment variables):
#   CODEWITHVOICE_VERSION=0.9.1   install this version instead of the latest
#   CODEWITHVOICE_NO_OPEN=1       don't open the app after installing

set -eu

REPO="yoshuacas/codewithvoice"
APP_NAME="CodeWithVoice.app"
PROCESS="CodeWithVoice.app/Contents/MacOS/codewithvoice"

say() { printf '%s\n' "$*"; }
fail() { printf 'install.sh: %s\n' "$*" >&2; exit 1; }

# ---- 1. Check that this Mac can run it --------------------------------------
[ "$(uname -s)" = "Darwin" ] || fail "CodeWithVoice runs on macOS only."
[ "$(uname -m)" = "arm64" ] || fail "CodeWithVoice needs a Mac with Apple Silicon."
os_major="$(sw_vers -productVersion | cut -d. -f1)"
[ "$os_major" -ge 14 ] || fail "CodeWithVoice needs macOS 14 or later. This Mac has $(sw_vers -productVersion)."

# ---- 2. Find the release -----------------------------------------------------
if [ -n "${CODEWITHVOICE_VERSION:-}" ]; then
  version="${CODEWITHVOICE_VERSION#v}"
else
  # github.com/<repo>/releases/latest redirects to .../releases/tag/v<version>.
  latest="$(curl -fsSLI -o /dev/null -w '%{url_effective}' "https://github.com/$REPO/releases/latest")" \
    || fail "Could not reach GitHub to find the latest release."
  version="${latest##*/v}"
  case "$version" in
    ''|*[!0-9.]*) fail "Could not work out the latest version from $latest" ;;
  esac
fi
dmg_name="CodeWithVoice-$version.dmg"
base="https://github.com/$REPO/releases/download/v$version"

# ---- 3. Download and verify --------------------------------------------------
work="$(mktemp -d "${TMPDIR:-/tmp}/codewithvoice-install.XXXXXX")"
mount="$work/mount"
cleanup() {
  [ -d "$mount" ] && hdiutil detach -quiet "$mount" 2>/dev/null || true
  rm -rf "$work"
}
trap cleanup EXIT
trap 'exit 1' INT TERM

say "Downloading CodeWithVoice $version (about 550 MB)..."
curl -fL --progress-bar -o "$work/$dmg_name" "$base/$dmg_name" \
  || fail "Could not download $base/$dmg_name"
curl -fsSL -o "$work/$dmg_name.sha256" "$base/$dmg_name.sha256" \
  || fail "Could not download the checksum for $dmg_name"

expected="$(cut -d' ' -f1 < "$work/$dmg_name.sha256")"
actual="$(shasum -a 256 "$work/$dmg_name" | cut -d' ' -f1)"
[ -n "$expected" ] && [ "$expected" = "$actual" ] \
  || fail "The download does not match its published checksum. Nothing was installed."
say "Checksum matches."

# ---- 4. Install --------------------------------------------------------------
if [ -w /Applications ]; then
  dest="/Applications"
else
  dest="$HOME/Applications"
  mkdir -p "$dest"
fi

mkdir -p "$mount"
hdiutil attach -quiet -nobrowse -readonly -mountpoint "$mount" "$work/$dmg_name" \
  || fail "Could not open $dmg_name"
[ -d "$mount/$APP_NAME" ] || fail "$dmg_name does not contain $APP_NAME"

if pgrep -f "$PROCESS" >/dev/null 2>&1; then
  say "Quitting the running CodeWithVoice..."
  pkill -TERM -f "$PROCESS" 2>/dev/null || true
  i=0
  while pgrep -f "$PROCESS" >/dev/null 2>&1 && [ "$i" -lt 25 ]; do
    sleep 0.2
    i=$((i + 1))
  done
fi

# Copy next to the destination first, then swap, so a failed copy never
# leaves the Mac without the app it had.
staging="$dest/.$APP_NAME.installing"
rm -rf "$staging"
ditto "$mount/$APP_NAME" "$staging" || fail "Could not copy the app to $dest"
rm -rf "$dest/$APP_NAME"
mv "$staging" "$dest/$APP_NAME"
xattr -dr com.apple.quarantine "$dest/$APP_NAME" 2>/dev/null || true

say "Installed $dest/$APP_NAME"

# ---- 5. Open -----------------------------------------------------------------
if [ -z "${CODEWITHVOICE_NO_OPEN:-}" ]; then
  open "$dest/$APP_NAME"
  say ""
  say "CodeWithVoice is starting. Look for the hourglass in the menu bar."
  say "The first launch downloads about 500 MB of models. When the icon"
  say "changes to a dot, allow the three permissions on the tab that opens,"
  say "then quit and reopen the app."
fi
say "Guide: https://yoshuacas.github.io/codewithvoice/tutorials/getting-started/"
