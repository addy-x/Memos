"""메모 본문을 마크다운으로 읽을 수 있게 다듬기. (화면과 무관한 글자 처리만)

메모는 마크다운과 규칙이 조금 다릅니다. 줄을 바꾸면 그대로 줄이 바뀌어야 하고, 체크리스트는 ☐ / ☑ 글자입니다.
폰 화면(mobile/Index.html 의 mdSource)도 같은 규칙을 씁니다. 한쪽을 고치면 다른 쪽도 맞춥니다.
"""
import re

_FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
_BOX = re.compile(r"^(\s*)([☐☑])\s?")
_BULLET = re.compile(r"^(\s*)•\s+")
_RULE = re.compile(r"^\s{0,3}(-+|=+)\s*$")
_TABLE_LINE = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")


def to_markdown_source(text: str) -> str:
    """메모 글자를 마크다운 원문으로. 코드 블록(```) 안은 손대지 않습니다."""
    lines = text.replace("\r\n", "\n").split("\n")
    out: list = []
    fence = ""
    for i, line in enumerate(lines):
        mark = _FENCE.match(line)
        if fence:
            out.append(line)
            if mark and mark.group(1).startswith(fence) and not line.strip().strip(fence[0]):
                fence = ""
            continue
        if mark:
            fence = mark.group(1)
            out.append(line)
            continue
        line = _BOX.sub(lambda m: f"{m.group(1)}- [{'x' if m.group(2) == '☑' else ' '}] ", line)
        line = _BULLET.sub(r"\1- ", line)
        after = lines[i + 1] if i + 1 < len(lines) else ""
        starts_table = "|" in line and "|" in after and bool(_TABLE_LINE.match(after)) and not _TABLE_LINE.match(line)
        # 글 바로 아래의 --- 는 윗줄을 제목으로 만들지 않고 가로줄로, 글 바로 아래의 표도 표로 보이게 한 줄 띄웁니다.
        if out and out[-1].strip() and (_RULE.match(line) or starts_table):
            out.append("")
        out.append(line.rstrip() + "  " if line.strip() else "")      # 줄 끝 공백 두 칸 = 줄 바꿈
    return "\n".join(out)
