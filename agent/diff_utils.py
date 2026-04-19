# agent/diff_utils.py

import re
import difflib

_CODE_FENCE_LINE = re.compile(r"^\s*```(?:yaml|yml|diff)?\s*$", re.IGNORECASE)

_BEGIN_RE = re.compile(r"(?m)^\s*BEGIN_PLAN_YAML\s*$")
_END_RE = re.compile(r"(?m)^\s*END_PLAN_YAML\s*$")


def _normalize_model_text(text: str) -> str:
    t = (text or "").replace("\r\n", "\n").replace("\r", "\n")

    # Drop markdown fence lines anywhere
    lines = []
    for ln in t.splitlines():
        if _CODE_FENCE_LINE.match(ln.strip()):
            continue
        lines.append(ln)
    t = "\n".join(lines)

    # Remove common leading numbering artifacts: "2\n", "1)\n"
    t = re.sub(r"^\s*\d+\s*\)\s*", "", t)
    t = re.sub(r"^\s*\d+\s*\n", "", t)

    return t.strip()


def _looks_like_plan_yaml(obj) -> bool:
    if not isinstance(obj, dict):
        return False
    if "stimulus" not in obj or "setup" not in obj:
        return False
    return True


def auto_fix_plan_yaml(yaml_text: str) -> str:
    """
    Best-effort text fixer for common LLM YAML breakages seen in stimulus blocks:
    - 'stimulus' step keys not indented under '- action'
    - 'bytes' provided as broken block list with bad quotes/newlines
    - 'action:' missing '-' (turn into list item)
    - 'count/cycles/bytes' at wrong indent level
    Converts bytes blocks into a single flow-seq line with normalized 2-hex-digit strings.
    """
    s = (yaml_text or "").replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    if not s:
        return s

    lines = s.splitlines()

    out = []
    in_stimulus = False
    current_step_open = False
    last_step_indent = None

    i = 0
    while i < len(lines):
        ln = lines[i].rstrip("\n")

        # Track stimulus section
        if re.match(r"^\s*stimulus\s*:\s*$", ln):
            in_stimulus = True
            current_step_open = False
            last_step_indent = None
            out.append("stimulus:")
            i += 1
            continue

        # Leave stimulus when we hit a top-level key (non-empty, no leading spaces)
        if in_stimulus and ln and not ln.startswith(" "):
            in_stimulus = False
            current_step_open = False
            last_step_indent = None
            out.append(ln)
            i += 1
            continue

        if not in_stimulus:
            out.append(ln)
            i += 1
            continue

        # In stimulus: normalize "  action: X" -> "  - action: X"
        m_action_no_dash = re.match(r"^(\s{2})action\s*:\s*(.+)\s*$", ln)
        if m_action_no_dash:
            out.append(f"{m_action_no_dash.group(1)}- action: {m_action_no_dash.group(2)}")
            current_step_open = True
            last_step_indent = 2
            i += 1
            continue

        # Step start
        m_step = re.match(r"^(\s{2})-\s+action\s*:\s*(.+)\s*$", ln)
        if m_step:
            out.append(f"{m_step.group(1)}- action: {m_step.group(2).strip()}")
            current_step_open = True
            last_step_indent = 2
            i += 1
            continue

        # If we see common step keys at indent 2, indent them to 4 (attach to current step)
        m_key2 = re.match(r"^(\s{2})(bytes|count|cycles)\s*:\s*(.*)\s*$", ln)
        if m_key2 and current_step_open:
            key = m_key2.group(2)
            rest = m_key2.group(3)

            # Handle bytes specially (may be block list below or broken)
            if key == "bytes":
                bytes_indent = 4
                # Collect hex-ish tokens from this line + subsequent lines until next step/top-level
                tokens = []

                # Extract tokens from inline rest
                tokens += re.findall(r"\b[0-9a-fA-F]{1,2}\b", rest or "")

                j = i + 1
                while j < len(lines):
                    ln2 = lines[j].rstrip("\n")

                    # Stop if next step begins
                    if re.match(r"^\s{2}-\s+action\s*:", ln2) or re.match(r"^\s{2}action\s*:", ln2):
                        break

                    # Stop if we dedent out of stimulus list content (top-level key)
                    if ln2 and not ln2.startswith(" "):
                        break

                    # Stop if we hit another key that belongs to step but not bytes-list
                    if re.match(r"^\s{2}(count|cycles)\s*:", ln2):
                        break
                    if re.match(r"^\s{4}(count|cycles)\s*:", ln2):
                        break
                    if re.match(r"^\s{4}bytes\s*:", ln2):
                        break

                    # Collect possible list items (even if quotes are broken)
                    tokens += re.findall(r"\b[0-9a-fA-F]{1,2}\b", ln2)
                    j += 1

                # Normalize tokens to 2-hex-digit lowercase
                norm = []
                for t in tokens:
                    t2 = t.lower()
                    if len(t2) == 1:
                        t2 = "0" + t2
                    norm.append(t2)

                # Dedup while preserving order (optional but reduces noise)
                seen = set()
                norm2 = []
                for t in norm:
                    if t not in seen:
                        seen.add(t)
                        norm2.append(t)

                # If nothing found, default to a safe minimal byte list
                if not norm2:
                    norm2 = ["00", "ff"]

                flow = "[" + ",".join(f"\"{b}\"" for b in norm2[:32]) + "]"
                out.append(" " * bytes_indent + f"bytes: {flow}")

                i = j
                continue

            # Non-bytes: just indent correctly
            if rest == "":
                out.append(" " * 4 + f"{key}:")
            else:
                out.append(" " * 4 + f"{key}: {rest}")
            i += 1
            continue

        # If we see key at indent 4 but no current_step_open, keep as-is
        # If we see bytes at indent 4, also try to normalize inline flow if it has bad quoting.
        m_key4_bytes = re.match(r"^(\s{4})bytes\s*:\s*(.*)\s*$", ln)
        if m_key4_bytes:
            rest = m_key4_bytes.group(2) or ""
            tokens = re.findall(r"\b[0-9a-fA-F]{1,2}\b", rest)
            if tokens:
                norm = []
                for t in tokens:
                    t2 = t.lower()
                    if len(t2) == 1:
                        t2 = "0" + t2
                    norm.append(t2)
                flow = "[" + ",".join(f"\"{b}\"" for b in norm[:32]) + "]"
                out.append(m_key4_bytes.group(1) + f"bytes: {flow}")
            else:
                out.append(ln)
            i += 1
            continue

        # Keep line, but if it's a blank line reset step-open (to reduce accidental attachment)
        out.append(ln)
        if not ln.strip():
            current_step_open = False
        i += 1

    return ("\n".join(out).strip() + "\n")


def extract_updated_yaml(text: str) -> str:
    """
    Extract YAML between BEGIN_PLAN_YAML and END_PLAN_YAML.
    Tolerant to extra text, code fences, and missing END marker.
    """
    t = _normalize_model_text(text)

    mb = _BEGIN_RE.search(t)
    if mb:
        # content begins after the BEGIN line
        after_begin = t.find("\n", mb.end())
        if after_begin < 0:
            raise ValueError("BEGIN_PLAN_YAML present but no YAML content found")
        after_begin += 1

        me = _END_RE.search(t, pos=after_begin)
        if me:
            yaml_text = t[after_begin : me.start()].strip()
        else:
            yaml_text = t[after_begin:].strip()

        if not yaml_text:
            raise ValueError("empty YAML block")
        return yaml_text.strip() + "\n"

    # Fallback: accept whole output if it's valid YAML and looks like a plan.
    try:
        import yaml  # optional dependency
        obj = yaml.safe_load(t)
        if _looks_like_plan_yaml(obj):
            return (t.strip() + "\n")
    except Exception:
        pass

    raise ValueError("missing BEGIN_PLAN_YAML (and fallback YAML parse did not match plan schema)")


def make_unified_diff(old_text: str, new_text: str) -> str:
    old_lines = old_text.replace("\r\n", "\n").replace("\r", "\n").splitlines(True)
    new_lines = new_text.replace("\r\n", "\n").replace("\r", "\n").splitlines(True)
    diff = difflib.unified_diff(
        old_lines,
        new_lines,
        fromfile="plans/plan.yaml",
        tofile="plans/plan.yaml",
        lineterm="",
    )
    return "\n".join(diff).strip() + "\n"


def extract_unified_diff(text: str) -> str:
    if not text or not text.strip():
        raise ValueError("empty model output")

    t = text.replace("\r\n", "\n").replace("\r", "\n")

    t = re.sub(r"```[a-zA-Z0-9_-]*\s*", "", t)
    t = t.replace("```", "")

    lines = t.splitlines()

    start = None
    for i, line in enumerate(lines):
        if "diff --git " in line:
            start = i
            break
    if start is None:
        for i, line in enumerate(lines):
            if "--- " in line:
                start = i
                break
    if start is None:
        raise ValueError("no patch header found (expected 'diff --git' or '--- ')")

    first = lines[start]
    j = first.find("diff --git ")
    if j != -1:
        lines[start] = first[j:]
    else:
        j = first.find("--- ")
        lines[start] = first[j:]

    patch_lines = lines[start:]

    fixed = []
    for ln in patch_lines:
        ln = re.sub(r"^\s*\d+\s+", "", ln)

        if ln.startswith("--- ") and " +++ " in ln:
            a, b = ln.split(" +++ ", 1)
            fixed.append(a.rstrip())
            fixed.append("+++ " + b.lstrip())
        else:
            fixed.append(ln.rstrip())

    diff = "\n".join(fixed).strip() + "\n"

    if ("--- " not in diff) or ("+++ " not in diff):
        raise ValueError("missing ---/+++ file headers after cleanup")
    if "@@" not in diff:
        raise ValueError("missing @@ hunk header (not a real unified diff)")

    return diff
