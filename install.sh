#!/usr/bin/env bash
set -e

REPO="https://github.com/KULLANICI_ADIN/karat"
HEDEF="$HOME/.local/share/karat"

if ! command -v python3 >/dev/null 2>&1; then
    echo "Hata: Python 3 bulunamadi. Once python3 kurun."
    exit 1
fi

echo "KARAT v10 kuruluyor..."
rm -rf "$HEDEF"
mkdir -p "$HEDEF"

if command -v git >/dev/null 2>&1; then
    git clone --depth 1 "$REPO.git" "$HEDEF"
else
    TMP_TAR="$(mktemp)"
    curl -fsSL "$REPO/archive/refs/heads/main.tar.gz" -o "$TMP_TAR"
    tar -xzf "$TMP_TAR" -C "$HEDEF" --strip-components=1
    rm -f "$TMP_TAR"
fi

if [ -n "$PREFIX" ] && [ -d "$PREFIX/bin" ]; then
    BIN_DIR="$PREFIX/bin"
else
    BIN_DIR="$HOME/.local/bin"
    mkdir -p "$BIN_DIR"
fi

cat <<'KOMUT' > "$BIN_DIR/karat"
#!/usr/bin/env bash
exec python3 "$HOME/.local/share/karat/karat.py" "$@"
KOMUT
chmod +x "$BIN_DIR/karat"

if [[ ":$PATH:" != *":$BIN_DIR:"* ]]; then
    for rc in "$HOME/.bashrc" "$HOME/.zshrc"; do
        [ -f "$rc" ] && echo "export PATH=\"$BIN_DIR:\$PATH\"" >> "$rc"
    done
    echo "Not: Yeni terminal acin veya 'export PATH=\"$BIN_DIR:\$PATH\"' calistirin."
fi

echo "Kurulum tamamlandi! Terminale 'karat' yazarak baslatabilirsiniz."
