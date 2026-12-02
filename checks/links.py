"""Every link and picture in the documents leads to something that is there. No browser, no Tiiny.
usage: links.py [ROOT]      (ROOT: the project's folder; without it, the one this script lies in)

Looked at: every Markdown file of the project. A link to a file must find that file; a link to a heading (#…) must
find a heading of that name, in the same file or in the one it names. Links to the web are listed, not followed."""
import os, re, sys

ROOT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = {".git", "__pycache__", "debug", "node_modules"}


def anchors(text: str) -> set:
    """The names GitHub gives a document's headings."""
    out, seen = set(), {}
    fenced = False
    for line in text.split("\n"):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        m = None if fenced else re.match(r"#{1,6}\s+(.*?)\s*#*\s*$", line)
        if not m:
            continue
        name = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", m.group(1))             # a picture in a heading
        name = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", name)                # a link: its words
        name = re.sub(r"[`*_]", "", name).strip().lower()
        name = re.sub(r"[^\w\- ]", "", name).replace(" ", "-")
        n = seen.get(name, 0)
        seen[name] = n + 1
        out.add(name if not n else f"{name}-{n}")
    return out


def main() -> int:
    docs = []
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in SKIP]
        docs += [os.path.join(d, f) for f in files if f.lower().endswith(".md")]
    bad, web, n = [], set(), 0
    for doc in sorted(docs):
        text = open(doc, encoding="utf-8").read()
        plain = re.sub(r"```.*?```", "", text, flags=re.S)
        plain = re.sub(r"`[^`\n]*`", "", plain)
        found = re.findall(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)", plain) + re.findall(r"""(?:src|href)=["']([^"']+)["']""", plain)
        for link in found:
            n += 1
            if re.match(r"[a-z][a-z0-9+.-]*:", link):                      # the web, mail: not followed
                web.add(link)
                continue
            path, _, frag = link.partition("#")
            target = os.path.normpath(os.path.join(os.path.dirname(doc), path)) if path else doc
            rel = os.path.relpath(doc, ROOT)
            if not os.path.exists(target):
                bad.append(f"{rel}: {link}  (no such file)")
            elif not os.path.abspath(target).startswith(ROOT):
                bad.append(f"{rel}: {link}  (leads out of the project)")
            elif frag and target.lower().endswith(".md") and frag.lower() not in anchors(open(target, encoding="utf-8").read()):
                bad.append(f"{rel}: {link}  (no heading of that name)")
    for b in bad:
        print("MISSING", b)
    print(f"{len(docs)} documents, {n} links and pictures, {len(web)} of them to the web (not followed), {len(bad)} that lead nowhere")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
