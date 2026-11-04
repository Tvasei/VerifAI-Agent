# ============================================================
# build_sanitized_worlds.py - Step 13, design section 2.1:
# build the comment-sanitized world tree.
#
# Copies step7/worlds -> step13/worlds13/worlds and strips
# the test author's commentary from every bench/*.py file:
# every Python comment (# ...) goes, and every record()
# note="..." string is blanked. Step 12's transcripts showed
# the agent harvesting the six world-00 findings from Step 6
# bench commentary - the comment blocks AND the note strings
# (a note is stored verbatim in the results JSON, which the
# agent can also read, and record() ignores it for
# pass/fail, so blanking it cannot change any check).
# Everything else is untouched: code, check names,
# expected/observed strings, docstrings; RTL, spec excerpts,
# manifests and ground truths are copied byte-identically.
#
# The strip is tokenize-based: COMMENT tokens are dropped
# and the source is re-emitted, so no code token can change.
# Every stripped file must still compile. Build by-products
# (__pycache__, sim_build, results.xml, tier_*_results.json)
# are not copied - the harness regenerates them.
#
# Run:  python3 build_sanitized_worlds.py
# ============================================================
import io
import json
import shutil
import sys
import tokenize
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SRC = ROOT / "step7"
DST = HERE / "worlds13"

SKIP_NAMES = {"__pycache__", "sim_build", "results.xml"}
SKIP_SUFFIXES = ("_results.json",)


def strip_comments(text):
    """Remove author commentary, preserving code exactly.

    Drops COMMENT tokens and blanks the string value of any
    note="..." keyword argument (the record() annotation).
    Every other token is re-emitted unchanged.
    """
    toks = list(tokenize.generate_tokens(
        io.StringIO(text).readline))
    out = []
    for i, tok in enumerate(toks):
        if tok.type == tokenize.COMMENT:
            continue
        if tok.type == tokenize.STRING and i >= 2 \
                and toks[i - 1].type == tokenize.OP \
                and toks[i - 1].string == "=" \
                and toks[i - 2].type == tokenize.NAME \
                and toks[i - 2].string == "note":
            tok = tokenize.TokenInfo(
                tokenize.STRING, '""', tok.start, tok.end,
                tok.line)
        out.append(tok)
    return tokenize.untokenize(out)


def main():
    if DST.exists():
        shutil.rmtree(DST)
    (DST / "worlds").mkdir(parents=True)
    n_files = n_stripped = 0
    for src_world in sorted((SRC / "worlds").iterdir()):
        dst_world = DST / "worlds" / src_world.name
        for src in sorted(src_world.rglob("*")):
            rel = src.relative_to(src_world)
            if any(part in SKIP_NAMES for part in rel.parts):
                continue
            if src.is_dir():
                continue
            if src.name.endswith(SKIP_SUFFIXES):
                continue
            dst = dst_world / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            if src.suffix == ".py" and rel.parts[0] == "bench":
                text = src.read_text()
                stripped = strip_comments(text)
                # The strip must never change what the file
                # DOES: it has to compile, and its token stream
                # minus comments must be the original's.
                compile(stripped, str(src), "exec")
                dst.write_text(stripped)
                n_files += 1
                if stripped != text:
                    n_stripped += 1
            else:
                shutil.copy2(src, dst)
    shutil.copy2(SRC / "worlds_index.json",
                 DST / "worlds_index.json")
    # Sanity: index still lists 15 worlds, ground truths and
    # manifests all present in the copy.
    index = json.loads((DST / "worlds_index.json").read_text())
    assert len(index["worlds"]) == 15
    for w in index["worlds"]:
        d = DST / w["dir"]
        assert (d / "ground_truth_SEALED.json").exists(), w
        assert (d / "manifest.json").exists(), w
    print(f"sanitized tree built: {n_files} bench .py files, "
          f"{n_stripped} changed by comment stripping")
    return 0


if __name__ == "__main__":
    sys.exit(main())
