#!/data/data/com.termux/files/usr/bin/bash
set -e

echo "Karat kuruluyor..."
pkg update -y && pkg install -y python curl

HEDEF_DIZIN="$HOME/.local/share/karat"
BIN_YOLU="$PREFIX/bin/karat"
RAW_URL="https://raw.githubusercontent.com/karatcreater/Karat-coding-language/main/karat.py"

mkdir -p "$HEDEF_DIZIN"
curl -fsSL "$RAW_URL" -o "$HEDEF_DIZIN/karat.py"

cat << 'WRAPPER' > "$BIN_YOLU"
#!/data/data/com.termux/files/usr/bin/bash
exec python3 "$HOME/.local/share/karat/karat.py" "$@"
WRAPPER

chmod +x "$BIN_YOLU"
echo "Kurulum tamam! artik her yerden 'karat' yazarak calistirabilirsin."
