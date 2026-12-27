"""Self-contained, printable Chinese publications without scripts or web fonts."""
from base64 import b64encode
from html import escape
from io import BytesIO


CSS = """
*{box-sizing:border-box}
body{margin:0;background:#e9ebe7;color:#1f292a;font:16px/1.75 "Microsoft YaHei","PingFang SC",sans-serif;
     --ink:#185b53;--pale:#ecf4ef;--quiet:#566664}
body.comparison{--ink:#28486e;--pale:#eef3f7}
body.atlas{--ink:#8b492f;--pale:#faf1e8}
main{width:min(100%,940px);margin:3vw auto;padding:clamp(20px,6vw,84px);background:white;
     box-shadow:0 4px 35px #1e302715;overflow-wrap:anywhere}
.comparison main{max-width:1250px;width:100%}
h1,h2,h3,p,figure{margin:0;white-space:pre-wrap}
h1,h2,.Question{font-family:"Songti SC","SimSun",serif;line-height:1.4}
h1{font-size:clamp(30px,5vw,52px);margin:.2em 0 .6em;letter-spacing:.04em}
h2{color:var(--ink);font-size:1.75em;margin:1.8em 0 .2em}
h3{font-size:1.15em;margin:1.6em 0 .5em}
p{margin-bottom:.55em}
.Kicker,.Label,.Pending{color:var(--ink);font-size:.88em;font-weight:bold;letter-spacing:.08em}
.Label,.Pending,.Source{margin:1.25em 0 .15em}
.Pending{color:#994124}
.Question{font-size:1.32em;background:var(--pale);padding:.75em 1em}
.Meta,.Link,.Index,.Excerpt,figcaption{font-size:.87em;color:var(--quiet)}
.Source,figcaption strong{font-weight:bold;color:#252e30}
.Excerpt{border-left:2px solid var(--ink);padding-left:1em}
.Index{padding:.45em 0;margin:0;border-bottom:1px solid #d9dfdf}
a{color:var(--ink);text-decoration:underline;text-underline-offset:.19em;text-decoration-thickness:1px}
figure{margin:2em 0 1em;break-inside:avoid}
img{display:block;width:100%;max-height:460px;object-fit:contain}
.atlas img{max-height:760px}
figcaption{margin-top:.8em}
figcaption strong,figcaption a{display:block}
figcaption strong{font-size:1.13em}
.matrix{overflow-x:auto;margin:1.5em 0}
table{width:100%;min-width:650px;border-collapse:collapse;table-layout:fixed;font-size:.93em}
th,td{padding:.85em 1em;border:1px solid #ccd5dd;text-align:left;vertical-align:top;white-space:pre-wrap}
thead th{background:var(--ink);color:white}
thead th:first-child{width:16%}
tbody th{color:var(--ink)}
tbody tr:nth-child(odd){background:var(--pale)}
@media print{
 *{print-color-adjust:exact;-webkit-print-color-adjust:exact}
 body{background:white;font-size:10.5pt}
 main,.comparison main{margin:0;padding:0;box-shadow:none;width:100%;max-width:none}
 h1{font-size:28pt}
 h2{margin:1.15em 0 .12em}
 .next{break-before:page;margin-top:0}
 h1,h2,h3,.Label,.Kicker,.Pending,.Source{break-after:avoid}
 p{orphans:2;widows:2}
 figure{margin:5mm 0}
 img{max-height:108mm}
 .comparison img{max-height:62mm}
 .atlas img{max-height:150mm}
 .matrix{overflow:visible}
 table{min-width:0}
 th,td{padding:.65em}
 thead{display:table-header-group}
 tr,.Index{break-inside:avoid}
}
"""


class Html:
    mime = "text/html; charset=utf-8"

    def __init__(self, template, title):
        self.template = template
        self.stream = BytesIO()
        self.remaining = 8 * 1024 * 1024
        orientation = "landscape" if template == "comparison" else "portrait"
        self._write(f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer"><meta http-equiv="x-dns-prefetch-control" content="off">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>{escape(title)} · 筑迹</title><style>@page{{size:A4 {orientation};margin:17mm}}{CSS}</style>
</head><body class="{template}"><main>""")

    def _write(self, text):
        data = text.encode("utf-8", errors="replace")
        self.remaining -= len(data)
        if self.remaining < 0:
            raise ValueError("文字和图件索引过长，请减少勾选后分批生成")
        self.stream.write(data)

    @staticmethod
    def _link(text, url):
        if not url:
            return escape(text)
        return f'<a href="{escape(url)}" target="_blank" rel="noreferrer noopener">{escape(text)}</a>'

    def p(self, text, style="Body", *, url="", page=False):
        tag = {"Title": "h1", "Heading1": "h2", "Heading2": "h3"}.get(style, "p")
        cls = style + (" next" if page else "")
        self._write(f'<{tag} class="{cls}">{self._link(text, url)}</{tag}>\n')

    def table(self, rows):
        self._write('<div class="matrix"><table><thead><tr>')
        for cell in rows[0]:
            self._write(f'<th scope="col">{escape(cell)}</th>')
        self._write("</tr></thead><tbody>")
        for row in rows[1:]:
            self._write(f'<tr><th scope="row">{escape(row[0])}</th>')
            for cell in row[1:]:
                self._write(f"<td>{escape(cell)}</td>")
            self._write("</tr>")
        self._write("</tbody></table></div>")

    def figure(self, pic, title, credit, url, case, subsequent):
        page = self.template == "atlas" and subsequent
        cls = "next" if page else ""
        alt = escape(case + "　" + title)
        self._write(f'<figure class="{cls}"><img alt="{alt}" src="data:{pic.mime};base64,')
        # Keep large base64 data out of the HTML string concatenations.
        self.stream.write(b64encode(pic.body))
        self._write(f'"><figcaption><strong>{alt}</strong>{escape(credit)}')
        if url:
            self._write(self._link(url, url))
        self._write("</figcaption></figure>")

    def finish(self):
        self._write("</main></body></html>")
        return self.stream.getvalue()
