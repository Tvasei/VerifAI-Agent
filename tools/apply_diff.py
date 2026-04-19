import sys, subprocess, tempfile, os

def main():
    diff_text = sys.stdin.read()
    if not diff_text.strip():
        print("Empty diff", file=sys.stderr)
        sys.exit(2)

    with tempfile.NamedTemporaryFile("w", delete=False, encoding="utf-8", suffix=".diff") as f:
        f.write(diff_text)
        path = f.name

    try:
        subprocess.check_call(["git", "apply", "--whitespace=nowarn", path])
    finally:
        os.unlink(path)

if __name__ == "__main__":
    main()
