#!/usr/bin/env python3
"""Build a standalone review report or an offline page beside its media files."""
import argparse
import base64
import hashlib
import html
import json
import mimetypes
import os
import tempfile
from pathlib import Path
from urllib.parse import quote


def escape(value):
    return html.escape(str(value), quote=True)


def media_uri(base, value, expected, relative_to=None):
    path = (base / value).resolve()
    mime = "image/webp" if path.suffix.lower() == ".webp" else mimetypes.guess_type(path.name)[0]
    if not mime or not mime.startswith(expected + "/"):
        raise ValueError(f"Expected {expected} media: {path}")
    if relative_to is not None:
        if not path.is_file():
            raise FileNotFoundError(path)
        return quote(Path(os.path.relpath(path, relative_to)).as_posix(), safe="/")
    return "data:" + mime + ";base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def source_caption(item):
    if not item.get("caption") or not item.get("source"):
        raise ValueError("Each media item requires caption and source")
    return "<figcaption>" + escape(item["caption"]) + " · " + escape(item["source"]) + "</figcaption>"


def render(data, base, relative_to=None):
    def media(path, kind):
        return media_uri(base, path, kind, relative_to)

    parts = ["<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>",
             "<meta name='viewport' content='width=device-width,initial-scale=1'>",
             "<title>" + escape(data["title"]) + "</title>",
             """<style>
body{margin:0;background:#f6f3ee;color:#302c28;font:16px/1.75 system-ui,sans-serif}
main{max-width:1180px;margin:auto;padding:28px 24px}h1{font-size:32px;line-height:1.35}
h2{margin-top:38px}p{white-space:pre-wrap}figure{margin:20px 0;background:#fff;padding:12px;border-radius:10px}
img,video{display:block;max-width:100%;height:auto;margin:auto}figcaption{margin-top:10px;color:#665e56}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:12px}.pair span{display:block;margin-bottom:6px}
.view-set{display:grid;grid-template-columns:1fr 1fr;gap:16px}.view-set img{max-height:460px}
.view-set.columns-3{grid-template-columns:repeat(3,minmax(0,1fr))}
.view-set p{margin:6px 0;text-align:center}nav{display:flex;flex-wrap:wrap;gap:8px 16px}
nav a{color:#61472f}section{scroll-margin-top:20px}.table-scroll{overflow-x:auto}
.slider{position:relative}.slider img{width:100%}.slider .after{position:absolute;inset:0;height:100%;object-fit:contain;clip-path:inset(0 50% 0 0)}
input[type=range]{display:block;width:100%;margin:14px 0}table{width:100%;border-collapse:collapse;background:#fff}
td,th{padding:10px;border:1px solid #d8d0c6;text-align:left;vertical-align:top}
@media(max-width:650px){main{padding:18px 14px}.pair,.view-set,.view-set.columns-3{grid-template-columns:1fr}h1{font-size:26px}}
</style></head><body><main>""",
             "<h1>" + escape(data["title"]) + "</h1>"]
    if data.get("stage"):
        parts.append("<p>" + escape(data["stage"]) + "</p>")
    if data.get("summary"):
        parts.append("<p>" + escape(data["summary"]) + "</p>")
    navigation = ["<a href='#" + escape(section["id"]) + "'>" + escape(section["title"]) + "</a>"
                  for section in data.get("sections", []) if section.get("id")]
    if navigation:
        parts.append("<nav aria-label='阶段目录'>" + "".join(navigation) + "</nav>")
    for section in data.get("sections", []):
        identifier = " id='" + escape(section["id"]) + "'" if section.get("id") else ""
        parts.append("<section" + identifier + "><h2>" + escape(section["title"]) + "</h2>")
        if section.get("text"):
            parts.append("<p>" + escape(section["text"]) + "</p>")
        for table in section.get("tables", []):
            columns = table["columns"]
            if any(len(row) != len(columns) for row in table["rows"]):
                raise ValueError("Table row length must match its columns")
            parts.append("<div class='table-scroll'><table><caption>" + escape(table["caption"])
                         + "</caption><thead><tr>"
                         + "".join("<th>" + escape(value) + "</th>" for value in columns)
                         + "</tr></thead><tbody>")
            for row in table["rows"]:
                parts.append("<tr>" + "".join("<td>" + escape(value) + "</td>" for value in row) + "</tr>")
            parts.append("</tbody></table></div>")
        for view_set in section.get("view_sets", []):
            columns = view_set.get("columns", 2)
            if columns not in [2, 3]:
                raise ValueError("View sets support two or three columns")
            parts.append("<figure><div class='view-set columns-" + str(columns) + "'>")
            for item in view_set["images"]:
                parts.append("<div><img src='" + media(item["path"], "image") + "' alt='"
                             + escape(item["caption"]) + "'><p>" + escape(item["caption"]) + "</p></div>")
            parts.append("</div>" + source_caption(view_set) + "</figure>")
        for item in section.get("figures", []):
            parts.append("<figure><img src='" + media(item["path"], "image") + "' alt='"
                         + escape(item["caption"]) + "'>" + source_caption(item) + "</figure>")
        for item in section.get("comparisons", []):
            before = media(item["before"], "image")
            after = media(item["after"], "image")
            if item.get("layout", "side-by-side") == "slider":
                content = (
                    "<div class='slider'><img src='" + before + "' alt='修改前'>"
                    "<img class='after' src='" + after + "' alt='修改后'></div>"
                    "<input type='range' min='0' max='100' value='50' aria-label='前后对照分界'>"
                )
            else:
                content = (
                    "<div class='pair'><div><span>修改前</span>"
                    "<img src='" + before + "' alt='修改前'></div>"
                    "<div><span>修改后</span><img src='" + after + "' alt='修改后'></div></div>"
                )
            parts.append("<figure>" + content + source_caption(item) + "</figure>")
        for item in section.get("videos", []):
            parts.append("<figure><video controls preload='metadata' src='" + media(item["path"], "video")
                         + "'></video>" + source_caption(item) + "</figure>")
        parts.append("</section>")
    if data.get("checks"):
        parts.append("<h2>检查记录</h2><table><thead><tr><th>检查项</th><th>状态</th><th>证据与观察</th></tr></thead><tbody>")
        for item in data["checks"]:
            parts.append("<tr>" + "".join("<td>" + escape(item[key]) + "</td>" for key in ["item", "status", "evidence"]) + "</tr>")
        parts.append("</tbody></table>")
    if data.get("next_steps"):
        parts.append("<h2>下一步</h2><ul>" + "".join("<li>" + escape(item) + "</li>" for item in data["next_steps"]) + "</ul>")
    parts.append("""</main><script>
document.querySelectorAll('input[type=range]').forEach(input => {
  const image = input.previousElementSibling.querySelector('.after');
  input.addEventListener('input', () => { image.style.clipPath = `inset(0 ${100 - Number(input.value)}% 0 0)`; });
});
</script></body></html>""")
    return "".join(parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--media", choices=("embed", "relative"), default="embed",
                        help="embed 生成独立分享文件，relative 引用输出页旁的本地媒体")
    args = parser.parse_args()
    if args.output.resolve() == args.input.resolve():
        parser.error("--output must differ from the input JSON path")
    data = json.loads(args.input.read_text(encoding="utf-8"))
    result = render(data, args.input.resolve().parent,
                    args.output.resolve().parent if args.media == "relative" else None)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=args.output.parent, delete=False) as temporary:
        temporary_path = Path(temporary.name)
        temporary.write(result)
    try:
        os.replace(temporary_path, args.output)
    finally:
        temporary_path.unlink(missing_ok=True)
    print(json.dumps({"output": str(args.output), "bytes": args.output.stat().st_size,
                      "sha256": hashlib.sha256(result.encode("utf-8")).hexdigest()}))


if __name__ == "__main__":
    main()
