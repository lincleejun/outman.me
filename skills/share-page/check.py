#!/usr/bin/env python3
"""share check — warn about a page before it is shared. Standard library only.

  check.py page.html [--strict]       print warnings; --strict exits 1 when there are any
  check.py --publish page.html out [--living] [--keep]
                                      same checks, then write the upload copy to out (draft footer → published)

Writing rules are adapted from ASD-STE100 (Simplified Technical English): short sentences, short paragraphs,
plain words. Text that is not the author's prose is skipped: q, code, pre, kbd, script, style, svg,
.mermaid, .math, and anything under [data-ste="off"].
Kit rules: the kit blocks must match template.html next to this file, and <style id="page"> stays layout only.
"""
import datetime
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIMIT = {"zh": 45, "en": 25}          # descriptive sentences: 汉字 (+ Latin words) / English words
STEP_LIMIT = {"zh": 35, "en": 20}     # sentences inside an ordered list (steps)
MAX_SENTENCES = 6                     # per paragraph
ZH_WORDY = {
    "进行": "删掉虚动词：「进行优化」→「优化」", "赋能": "套话，写具体做了什么", "闭环": "套话，写具体做了什么",
    "抓手": "套话，写具体做了什么", "打通": "套话，写具体连了什么", "综上所述": "删掉，结论放在开头",
    "总的来说": "删掉，结论放在开头", "值得注意的是": "删掉，直接写事实", "下面我来": "删掉开场白",
    "希望对你有帮助": "删掉结尾客套", "非常": "删掉，或换成数字", "若干": "写出数量", "尽快": "写出时间",
    "大概": "写出数字，或说明没有核实", "等等": "列全，或写出完整清单在哪",
}
EN_WORDY = {
    "utilize": "use", "utilise": "use", "prior to": "before", "in order to": "to", "leverage": "use",
    "facilitate": "help", "a number of": "give the number", "in terms of": "rewrite", "at this point in time": "now",
}
SKIP_TAGS = {"q", "code", "pre", "kbd", "script", "style", "svg", "math", "template", "title", "head"}
SKIP_CLASSES = {"mermaid", "math"}
BLOCKS = {"p", "li", "td", "th", "dd", "dt", "h1", "h2", "h3", "h4", "figcaption", "summary", "blockquote", "div", "section", "footer", "header"}
VOID = {"br", "img", "meta", "link", "input", "hr", "source", "col", "wbr"}
CJK = re.compile(r"[\u3400-\u9fff]")
LATIN_WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.'/+-]*")


class Text(HTMLParser):
    """Collects prose blocks as (line, text, kind) where kind is 'p', 'step' or 'other'."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.skip, self.buf, self.line, self.blocks = [], 0, [], 1, []

    def handle_starttag(self, tag, attrs):
        if tag in VOID:
            return
        a = dict(attrs)
        off = tag in SKIP_TAGS or a.get("data-ste") == "off" or bool(SKIP_CLASSES & set((a.get("class") or "").split()))
        if tag in BLOCKS:
            self.flush()
            self.line = self.getpos()[0]
        self.stack.append((tag, off))
        self.skip += off

    def handle_endtag(self, tag):
        if not any(t == tag for t, _ in self.stack):
            return
        if tag in BLOCKS:
            self.flush()
        while self.stack:
            t, off = self.stack.pop()
            self.skip -= off
            if t == tag:
                break

    def handle_data(self, data):
        if not self.skip:
            self.buf.append(data)

    def flush(self):
        text = re.sub(r"\s+", " ", "".join(self.buf)).strip()
        self.buf = []
        if len(text) < 6:
            return
        tags = [t for t, _ in self.stack]
        kind = "step" if "li" in tags and "ol" in tags else "p" if tags and tags[-1] == "p" else "other"
        self.blocks.append((self.line, text, kind))


def lang(s):
    return "zh" if len(CJK.findall(s)) >= len(LATIN_WORD.findall(s)) else "en"


def size(s, lg):
    words = len(LATIN_WORD.findall(s))
    return len(CJK.findall(s)) + words if lg == "zh" else words


def sentences(text):
    parts = re.split(r"(?<=[。！？；!?])|(?<=\.)\s+(?=[A-Z\u3400-\u9fff])", text)
    return [p.strip() for p in parts if p and p.strip()]


def writing(html):
    p = Text()
    p.feed(html)
    p.flush()
    out = []
    for line, text, kind in p.blocks:
        ss = sentences(text)
        if kind == "p" and len(ss) > MAX_SENTENCES:
            out.append((line, "段落", f"{len(ss)} 句，超过 {MAX_SENTENCES} 句：拆段或改成列表", text))
        for s in ss:
            lg = lang(s)
            lim = (STEP_LIMIT if kind == "step" else LIMIT)[lg]
            n = size(s, lg)
            if n > lim:
                unit = "字" if lg == "zh" else "词"
                out.append((line, "句长", f"{n} {unit}，上限 {lim}：一句只说一件事", s))
            if s.count("的") >= 3:
                out.append((line, "的字", f"一句里 {s.count('的')} 个「的」：拆句或删掉修饰", s))
            for w, fix in ZH_WORDY.items():
                if w in s:
                    out.append((line, "用词", f"「{w}」：{fix}", s))
            for w, fix in EN_WORDY.items():
                if re.search(rf"\b{w}\b", s, re.I):
                    out.append((line, "用词", f"“{w}” → {fix}", s))
            if kind == "step" and lg == "en" and re.search(r"\b(is|are|was|were|be|been|being)\s+\w+ed\b", s):
                out.append((line, "被动", "步骤写成命令句", s))
    return out


def block(html, start, end):
    m = re.search(rf"^{re.escape(start)}\n.*?^{re.escape(end)}\n", html, re.S | re.M)
    return m.group(0) if m else None


def kit(html):
    out = []
    tpl = (HERE / "template.html").read_text()
    for start, end, name in (('<style id="kit">', "</style>", "kit 样式"), ('<script id="kit-js">', "</script>", "kit 脚本")):
        mine, ref = block(html, start, end), block(tpl, start, end)
        if mine is None:
            out.append((1, "kit", f"没有{name}块：页面应从 template.html 复制（./share new page.html）", ""))
        elif mine != ref:
            line = html[: html.find(mine)].count("\n") + 1
            out.append((line, "kit", f"{name}和 template.html 不一致：整块重新复制，不要改", ""))
    m = re.search(r'<style id="page">(.*?)</style>', html, re.S)
    if m:
        css = re.sub(r"/\*.*?\*/", "", m.group(1), flags=re.S)
        line = html[: m.start()].count("\n") + 1
        if re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(|color-mix\(", css):
            out.append((line, "页面样式", "页面样式里写了颜色：颜色只用 kit 的变量和组件", css.strip()))
        if re.search(r"(^|[;{\s])(font|font-family|font-size|border|background|box-shadow)\s*:", css):
            out.append((line, "页面样式", "页面样式只写布局（grid、宽度、间距），字体、边框、背景交给 kit", css.strip()))
    if not re.search(r"<title>\s*[^<\s][^<]*</title>", html) or "<title>页面标题" in html:
        out.append((1, "标题", "<title> 没改：它是分享历史里的名字", ""))
    return out


def report(path, warnings):
    for line, rule, msg, text in warnings:
        snippet = (text[:60] + "…") if len(text) > 60 else text
        print(f"  L{line} [{rule}] {msg}" + (f"  | {snippet}" if snippet else ""))
    print(f"{path}: {len(warnings)} 条提示" if warnings else f"{path}: 通过")


DRAFT_FOOT = re.compile(r'<footer class="foot">本地草稿 · 未发布 · [^<]*</footer>')


def published(html, today=None, living=False, keep=False):
    """The upload copy: a draft footer becomes the published one. A living page (publish --as) shows when it was
    last updated, because its reader comes back and must know how fresh it is."""
    day = (today or datetime.date.today()).isoformat()
    tail = f"{day} · 90 天后过期"
    if living:
        tail = f"更新于 {day}" + (" · 长期有效" if keep else "")
    return DRAFT_FOOT.sub(f'<footer class="foot">share.outman.cc · {tail}</footer>', html, count=1)


def main(argv):
    if argv[:1] == ["--publish"] and len(argv) >= 3:
        src, out = argv[1], argv[2]
        living, keep = "--living" in argv[3:], "--keep" in argv[3:]
        html = Path(src).read_text()
        report(src, (kit(html) if 'id="kit"' in html else []) + writing(html))
        Path(out).write_text(published(html, living=living, keep=keep))
        return 0
    strict = "--strict" in argv
    files = [a for a in argv if a != "--strict"]
    if not files:
        print(__doc__.strip().splitlines()[2], file=sys.stderr)
        return 2
    total = 0
    for f in files:
        html = Path(f).read_text()
        w = kit(html) + writing(html)
        report(f, w)
        total += len(w)
    return 1 if strict and total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
