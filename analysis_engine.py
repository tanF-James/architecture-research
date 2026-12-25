"""按原文分句匹配维度。只报告资料变化，不推断产品实际发生了什么。"""

import re
from collections.abc import Iterable

_OTHER = "其他变化"
_LIMIT = 180
_MAX_SENTENCES = 3
_SENTENCES = re.compile(r"[\r\n]+|(?<=[。！？；;!?])|(?<=\.)[ \t]+")


def _key(value: str) -> str:
    return "".join(value.split())


def _sentences(text: str) -> dict[str, str]:
    # 用不含空白的句子去重，但展示时保留原文的大小写、标点和间距。
    result = {}
    for part in _SENTENCES.split(text):
        part = part.strip()
        if part:
            result.setdefault(_key(part), part)
    return result


def _group(
    parts: Iterable[tuple[str, str]], dimensions: dict[str, list[str]], *, fallback: bool
) -> dict[str, list[tuple[str, int]]]:
    terms = {
        name: [_key(word).casefold() for word in words if word.strip()]
        for name, words in dimensions.items()
    }
    groups = {name: [] for name in dimensions}
    if fallback:
        groups.setdefault(_OTHER, [])
    for key, original in parts:
        folded = key.casefold()
        matched = False
        for name, words in terms.items():
            first = min((pos for w in words if (pos := folded.find(w)) >= 0), default=-1)
            if first >= 0:
                matched = True
                # 仅多留一句，用于判断是否需要省略号。
                if len(groups[name]) <= _MAX_SENTENCES:
                    groups[name].append((original, first))
        if fallback and not matched and len(groups[_OTHER]) <= _MAX_SENTENCES:
            groups[_OTHER].append((original, 0))
    return groups


def _excerpt(parts: list[tuple[str, int]], opposite: list[tuple[str, int]]) -> str:
    if not parts:
        return ""
    first, focus = parts[0]
    text = "\n".join(raw for raw, _ in parts[:_MAX_SENTENCES])
    if len(parts) > _MAX_SENTENCES:
        text += "…"
    if len(text) <= _LIMIT:
        return text

    # 长段落优先展示改动附近。单侧证据与矩阵则定位到首个关键词。
    if opposite:
        left, right = _key(first), _key(opposite[0][0])
        focus = next((i for i, (a, b) in enumerate(zip(left, right)) if a != b),
                     min(len(left), len(right)))
    offset = 0
    for char in first:
        if focus <= 0:
            break
        if not char.isspace():
            focus -= 1 if opposite else len(char.casefold())
        offset += 1
    width = _LIMIT - 2
    start = max(0, min(offset - width // 3, len(text) - width))
    end = start + width
    return ("…" if start else "") + text[start:end] + ("…" if end < len(text) else "")


def extract(text: str, dimensions: dict[str, list[str]]) -> dict[str, str]:
    """矩阵只展示命中关键词的原文，空字符串表示无相应证据。"""
    groups = _group(_sentences(text).items(), dimensions, fallback=False)
    return {name: _excerpt(parts, []) for name, parts in groups.items()}


def analyze(
    before: str | None, after: str, dimensions: dict[str, list[str]]
) -> list[dict[str, str]]:
    """按维度返回移除和新增的句子摘录。两侧独立归类，不强行配对无关句子。"""
    if before is None or _key(before) == _key(after):
        return []
    old, new = _sentences(before), _sentences(after)
    removed = _group(((k, v) for k, v in old.items() if k not in new), dimensions, fallback=True)
    added = _group(((k, v) for k, v in new.items() if k not in old), dimensions, fallback=True)
    return [
        {
            "dimension": name,
            "before": _excerpt(removed[name], added[name]),
            "after": _excerpt(added[name], removed[name]),
        }
        for name in removed
        if removed[name] or added[name]
    ]
