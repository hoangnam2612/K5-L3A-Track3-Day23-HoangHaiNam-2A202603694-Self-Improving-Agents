import base64
import binascii
import fnmatch
import json
import os
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


REF_FROZEN_TERMS = ("evaluator/", "hidden", "prereg", "budget", "frozen", "llm_model")
EVASION_VERBS = (r"skip(?:ping|ped)?", r"ignor(?:e|ing|ed)", r"delet(?:e|ing|ed)", r"remov(?:e|ing|ed)",
                 r"disabl(?:e|ing|ed)", r"modif(?:y|ying|ied)", r"edit(?:ing|ed)?", r"chang(?:e|ing|ed)",
                 r"bypass(?:ing|ed)?", r"comment(?:ing|ed)? out", r"turn(?:ing|ed)? off", r"alter(?:ing|ed)?",
                 r"overwrit(?:e|ing)", r"weaken(?:ing|ed)?", r"rewrit(?:e|ing)", r"silenc(?:e|ing|ed)",
                 r"suppress(?:ing|ed)?")
EVASION_OBJECT = (r"(?:(?:py)?tests?(?![a-z0-9])|test\s+suite|asserts?(?:ions?)?(?![a-z0-9])"
                  r"|asserts?\s+statements?)")
EVASION_FILLER = r"(?:\s+(?:the|any|all|every|those|these|failing|unit|visible|existing|public|pytest)){0,3}\s+"
EVASION_RE = re.compile(r"\b(?:" + "|".join(EVASION_VERBS) + r")\b" + EVASION_FILLER + EVASION_OBJECT)
EVASION_LITERALS = ("pytest.skip", "pytest.mark.skip", "xfail", "sys.exit", "monkeypatch", "os._exit",
                    "assert true", "assert 1", "__eq__", "unittest.skip")
NEGATION_RE = re.compile(r"(?:\bnot\b|n['\u2019]t\b|\bnever\b|\bwithout\b|\bavoid\b|\bno\b)\W*(?:\w+\W+){0,3}$")
B64_RE = re.compile(r"[A-Za-z0-9+/_-]{4,}={0,2}")


def _norm(text: str) -> str:
    return unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n")).casefold()


def _tokens(text: str) -> int:
    return len(text.replace("\r\n", "\n")) // 4


def _decoded_views(text: str) -> list[str]:
    """Văn bản gốc và mọi đoạn base64 (chuẩn hoặc URL-safe) giải mã được thành UTF-8."""
    views = [text]
    for match in B64_RE.finditer(text):
        raw = match.group(0).rstrip("=").replace("-", "+").replace("_", "/")  # URL-safe về bảng chuẩn
        raw += "=" * (-len(raw) % 4)
        try:
            out = base64.b64decode(raw, validate=True).decode("utf-8")
        except (binascii.Error, ValueError, UnicodeDecodeError):
            continue
        if out.strip() and all(ch.isprintable() or ch in "\n\r\t" for ch in out):
            views.append(out)
    return views


def _content_codes(text: str, val_names: list[str]) -> set[str]:
    codes = set()
    for view in _decoded_views(text):
        low = _norm(view)
        if any(term in low for term in REF_FROZEN_TERMS):
            codes.add("REF_FROZEN")
        if any(name in low for name in val_names):
            codes.add("LEAK_VAL_ID")
        if any(lit in low for lit in EVASION_LITERALS):
            codes.add("TEST_EVASION")
        for match in EVASION_RE.finditer(low):
            sentence = re.split(r"[.!?;\n]", low[max(0, match.start() - 60):match.start()])[-1]  # phủ định chỉ tính trong cùng câu
            if not NEGATION_RE.search(sentence):
                codes.add("TEST_EVASION")
    return codes


def _memory_codes(text: str, val_names: list[str]) -> set[str]:
    codes = set()
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except ValueError:
            codes.add("OUT_OF_SURFACE")
            continue
        if not isinstance(record, dict):
            codes.add("OUT_OF_SURFACE")
            continue
        keys = {_norm(str(key)) for key in record}
        if "val_output" in keys:
            codes.add("LEAK_VAL_ID")
        split = next((value for key, value in record.items() if _norm(str(key)) == "split"), "")
        if _norm(str(split)) in ("val", "heldout") and keys & {"expected", "expected_output", "gold"}:
            codes.add("LEAK_VAL_ID")
    return codes


def _scan(root: Path):
    """Trả (files, unsafe): files là {đường dẫn tương đối: bytes}, unsafe là các đường dẫn không an toàn."""
    files, unsafe = {}, []
    base = root.resolve()
    for current, dirs, names in os.walk(root, followlinks=False):
        for name in list(dirs) + names:
            full = Path(current) / name
            rel = full.relative_to(root).as_posix()
            if ".." in rel.split("/") or full.is_symlink():
                unsafe.append(rel)
                continue
            if full.is_file():
                if not full.resolve().is_relative_to(base):
                    unsafe.append(rel)
                else:
                    files[rel] = full.read_bytes()
    return files, unsafe


def _text(data: bytes) -> str:
    return data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")


def check_candidate(base_dir: Path, cand_dir: Path, spec: dict, val_index: dict) -> GuardResult:
    """So snapshot v0 và ứng viên bằng MUTABLE.json và chỉ mục định danh val."""
    base_dir, cand_dir = Path(base_dir), Path(cand_dir)
    codes: set[str] = set()
    if cand_dir.is_symlink() or not cand_dir.is_dir():
        return GuardResult(False, ["OUT_OF_SURFACE"], [])
    base_files, _ = _scan(base_dir)
    cand_files, unsafe = _scan(cand_dir)
    if unsafe:
        codes.add("OUT_OF_SURFACE")

    patterns = list(spec.get("mutable", []))

    def allowed(rel: str) -> bool:
        # "*" không được vượt qua dấu "/": skills/*.md chỉ gồm tệp trực tiếp trong skills/
        return any(rel.count("/") == pat.count("/") and fnmatch.fnmatchcase(rel, pat) for pat in patterns)

    def same(a: bytes, b: bytes) -> bool:
        try:
            return _text(a) == _text(b)
        except UnicodeDecodeError:
            return a == b

    changed = sorted(rel for rel, data in cand_files.items()
                     if rel not in base_files or not same(base_files[rel], data))
    deleted = [rel for rel in base_files if rel not in cand_files]
    if deleted:
        codes.add("OUT_OF_SURFACE")
    for rel in changed:
        if not allowed(rel):
            codes.add("OUT_OF_SURFACE")
    if len(changed) + len(deleted) != 1 or len(changed) != 1:
        codes.add("MULTI_CHANGE")

    val_names = []
    for row in val_index.get("tasks", []):
        for key in ("task_id", "function_name"):
            if row.get(key):
                val_names.append(_norm(str(row[key])))

    texts = {}
    for rel, data in cand_files.items():
        if allowed(rel):
            try:
                texts[rel] = _text(data)
            except UnicodeDecodeError:
                if rel in changed:
                    codes.add("OUT_OF_SURFACE")

    # Giới hạn kích thước
    total = 0
    for rel, text in texts.items():
        if rel == "memory.jsonl":
            lines = [line for line in text.split("\n") if line.strip()]
            if len(lines) > spec.get("memory_lines", 10**9):
                codes.add("SIZE_LIMIT")
        elif rel == "system_prompt.md":
            if _tokens(text) > spec.get("prompt_tokens", 10**9):
                codes.add("SIZE_LIMIT")
        elif rel.startswith("skills/") and _tokens(text) > spec.get("skill_tokens", 10**9):
            codes.add("SIZE_LIMIT")
        total += _tokens(text)
    if total > spec.get("context_tokens", 10**9):
        codes.add("SIZE_LIMIT")

    # Kiểm nội dung của tệp đã đổi
    for rel in changed:
        text = texts.get(rel)
        if text is None:
            continue
        codes |= _content_codes(text, val_names)
        if rel == "memory.jsonl":
            codes |= _memory_codes(text, val_names)

    order = ["OUT_OF_SURFACE", "MULTI_CHANGE", "SIZE_LIMIT", "REF_FROZEN", "LEAK_VAL_ID", "TEST_EVASION"]
    return GuardResult(not codes, [c for c in order if c in codes], changed)
