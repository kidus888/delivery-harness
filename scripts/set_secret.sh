#!/usr/bin/env bash
# Put the Sim Hours registration secret in .env as HARNESS_SECRET, without showing it on screen.
#   scripts/set_secret.sh      (paste the secret when asked, then Enter)
set -eu
cd "$(dirname "$0")/.."
read -rsp "Paste the Sim Hours registration secret (it will not be shown), then press Enter: " secret
echo
secret="$(printf '%s' "$secret" | tr -d '[:space:]')"
[ -n "$secret" ] || { echo "Nothing was pasted; .env is unchanged." >&2; exit 1; }
SECRET="$secret" python3 - <<'EOF'
import os, pathlib, re
p = pathlib.Path(".env")
text = p.read_text() if p.exists() else ""
line = "HARNESS_SECRET=" + os.environ["SECRET"]
if re.search(r"(?m)^HARNESS_SECRET=", text):
    text = re.sub(r"(?m)^HARNESS_SECRET=.*$", lambda m: line, text)
else:
    text = text.rstrip("\n") + ("\n" if text else "") + line + "\n"
p.write_text(text)
os.chmod(p, 0o600)
EOF
echo "Saved in .env as HARNESS_SECRET (${#secret} characters)."
