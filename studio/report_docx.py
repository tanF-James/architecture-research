"""Small native WordprocessingML writer for the three offline publications."""
from html import escape
from io import BytesIO
import re
from urllib.parse import quote
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED


BASE = "http://schemas.openxmlformats.org"
W = BASE + "/wordprocessingml/2006/main"
R = BASE + "/officeDocument/2006/relationships"
DRAW = BASE + "/drawingml/2006"
CONTENT = "application/vnd.openxmlformats-officedocument.wordprocessingml."
PALETTES = {"report": ("185B53", "ECF4EF"), "comparison": ("28486E", "EEF3F7"),
            "atlas": ("8B492F", "FAF1E8")}


def _escape(text):
    return escape(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", "", text))


def _text(value):
    chunks = _escape(value).splitlines() or [""]
    return "<w:br/>".join(f'<w:t xml:space="preserve">{part}</w:t>' for part in chunks)


def _rels(entries):
    items = []
    for i, (kind, target) in enumerate(entries, 1):
        external = ' TargetMode="External"' if kind == "hyperlink" else ""
        items.append(f'<Relationship Id="rId{i}" Type="{R}/{kind}" Target="{_escape(target)}"{external}/>')
    return f'<Relationships xmlns="{BASE}/package/2006/relationships">' + "".join(items) + "</Relationships>"


def _styles(ink):
    def style(name, size, color, before=0, after=90, bold=False, keep=False, serif=False):
        default = ' w:default="1"' if name == "Normal" else ""
        title = {"Heading1": "heading 1", "Heading2": "heading 2"}.get(name, name)
        face = "SimSun" if serif else "Microsoft YaHei"
        line = 260 if name in ("Cell", "CellLabel", "CellHead", "Index", "Link") else 300
        outline = (f'<w:outlineLvl w:val="{int(name[-1])-1}"/>' if name.startswith("Heading") else "")
        return f"""<w:style w:type="paragraph" w:styleId="{name}"{default}><w:name w:val="{title}"/>
<w:qFormat/><w:pPr>{'<w:keepNext/>' if keep else ''}<w:widowControl/>
<w:spacing w:before="{before}" w:after="{after}" w:line="{line}" w:lineRule="auto"/>{outline}</w:pPr>
<w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="{face}"/>
{'<w:b/>' if bold else ''}<w:color w:val="{color}"/><w:sz w:val="{size}"/>
<w:lang w:val="en-US" w:eastAsia="zh-CN"/></w:rPr></w:style>"""

    dark, quiet = "1F292A", "536362"
    return "".join([
        f'<w:styles xmlns:w="{W}">',
        style("Normal", 22, dark),
        style("Title", 54, "000000", after=220, bold=True, keep=True, serif=True),
        style("Kicker", 19, ink, after=100, bold=True, keep=True),
        style("Question", 26, dark, after=140, serif=True),
        style("Heading1", 35, ink, 300, 100, bold=True, keep=True, serif=True),
        style("Heading2", 25, dark, 230, 80, bold=True, keep=True),
        style("Label", 20, ink, 135, 50, bold=True, keep=True),
        style("Pending", 20, "994124", 135, 50, bold=True, keep=True),
        style("Source", 21, dark, 150, 45, bold=True, keep=True),
        style("Meta", 19, quiet, after=60),
        style("Link", 18, ink, after=60),
        style("Index", 18, quiet, 40, 50),
        style("Excerpt", 20, quiet),
        style("Caption", 21, dark, 100, 45, bold=True, keep=True),
        style("Cell", 20, dark, 60, 60),
        style("CellLabel", 20, ink, 60, 60, bold=True),
        style("CellHead", 20, "FFFFFF", 80, 80, bold=True),
        "</w:styles>"])


class Word:
    mime = CONTENT + "document"

    def __init__(self, template, title):
        self.template, self.title = template, title
        self.ink, self.pale = PALETTES[template]
        self.parts = [f'<w:document xmlns:w="{W}" xmlns:r="{R}" xmlns:wp="{DRAW}/wordprocessingDrawing" '
                      f'xmlns:a="{DRAW}/main" xmlns:pic="{DRAW}/picture"><w:body>']
        self.relations = [("styles", "styles.xml"), ("footer", "footer1.xml")]
        self.pictures = []
        self.remaining = 16 * 1024 * 1024

    def _add(self, xml):
        self.remaining -= len(xml.encode("utf-8"))
        if self.remaining < 0:
            raise ValueError("文字和图件索引过长，请减少勾选后分批生成")
        self.parts.append(xml)

    def _relation(self, kind, target):
        self.relations.append((kind, target))
        return f"rId{len(self.relations)}"

    def p(self, text, style="Normal", *, url="", page=False):
        props = f'<w:pStyle w:val="{style}"/>'
        if page:
            props += "<w:pageBreakBefore/>"
        if style in ("Link", "Index"):
            props += '<w:wordWrap w:val="0"/>'
        run = f"<w:r>{_text(text)}</w:r>"
        if url:
            target = quote(url, safe=":/?#[]@!$&'()*+,;=%~-._")
            rid = self._relation("hyperlink", target)
            run = (f'<w:hyperlink r:id="{rid}"><w:r><w:rPr><w:color w:val="{self.ink}"/>'
                   f'<w:u w:val="single"/></w:rPr>{_text(text)}</w:r></w:hyperlink>')
        self._add(f"<w:p><w:pPr>{props}</w:pPr>{run}</w:p>")

    def table(self, rows):
        cols = len(rows[0]) - 1
        widths = [2310] + [12600 // cols] * cols
        grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
        margins = "".join(f'<w:{side} w:w="115" w:type="dxa"/>' for side in ("top", "left", "bottom", "right"))
        self._add(f'<w:tbl><w:tblPr><w:tblW w:w="14910" w:type="dxa"/><w:tblLayout w:type="fixed"/>'
                  f'<w:tblCellMar>{margins}</w:tblCellMar></w:tblPr><w:tblGrid>{grid}</w:tblGrid>')
        for i, row in enumerate(rows):
            header = "<w:tblHeader/>" if i == 0 else ""
            self._add(f"<w:tr><w:trPr><w:cantSplit/>{header}</w:trPr>")
            for j, cell in enumerate(row):
                style = "CellHead" if not i else "CellLabel" if not j else "Cell"
                shade = self.ink if not i else self.pale if i % 2 else "FFFFFF"
                self._add(f'<w:tc><w:tcPr><w:tcW w:w="{widths[j]}" w:type="dxa"/>'
                          f'<w:shd w:val="clear" w:fill="{shade}"/></w:tcPr>')
                self.p(cell, style)
                self._add("</w:tc>")
            self._add("</w:tr>")
        self._add("</w:tbl>")

    def figure(self, pic, title, credit, url, case, subsequent):
        n = len(self.pictures) + 1
        path = f"media/image{n}.{pic.ext}"
        self.pictures.append((path, pic))
        rid = self._relation("image", path)
        atlas = self.template == "atlas"
        page = "<w:pageBreakBefore/>" if atlas and subsequent else ""
        max_w = 256 if self.template == "comparison" else 174
        max_h = {"atlas": 170 if subsequent else 133, "report": 90, "comparison": 60}[self.template]
        scale = min(max_w / pic.width, max_h / pic.height) * 36000  # EMU per mm
        cx, cy = max(1, int(pic.width * scale)), max(1, int(pic.height * scale))
        label = case + "　" + title
        self._add(f"""<w:p><w:pPr><w:keepNext/>{page}<w:spacing w:before="160" w:after="0"
 w:line="240" w:lineRule="auto"/><w:jc w:val="center"/></w:pPr><w:r><w:drawing><wp:inline>
<wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="{n}" name="Image {n}" descr="{_escape(label)}"/>
<wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>
<a:graphic><a:graphicData uri="{DRAW}/picture"><pic:pic><pic:nvPicPr>
<pic:cNvPr id="{n}" name="Image {n}"/><pic:cNvPicPr/></pic:nvPicPr>
<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>
<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>
<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData>
</a:graphic></wp:inline></w:drawing></w:r></w:p>""")
        self.p(label, "Caption")
        self.p(credit, "Meta")
        if url:
            self.p(url, "Link", url=url)
        if pic.ext == "webp":
            self.p("如阅读器不支持 WebP，请用 HTML 版查看此图。", "Meta")

    def finish(self):
        size = ('w:w="16838" w:h="11906" w:orient="landscape"' if self.template == "comparison"
                else 'w:w="11906" w:h="16838"')
        self._add(f"""<w:sectPr><w:footerReference w:type="default" r:id="rId2"/><w:pgSz {size}/>
<w:pgMar w:top="964" w:right="964" w:bottom="964" w:left="964" w:header="440" w:footer="440" w:gutter="0"/>
</w:sectPr></w:body></w:document>""")
        footer = (f'<w:ftr xmlns:w="{W}"><w:p><w:pPr><w:pStyle w:val="Meta"/><w:jc w:val="right"/></w:pPr>'
                  f'<w:r>{_text("筑迹    /    " + self.title + "    /    ")}</w:r>'
                  '<w:fldSimple w:instr="PAGE"><w:r><w:t>1</w:t></w:r></w:fldSimple></w:p></w:ftr>')
        defaults = {"rels": "application/vnd.openxmlformats-package.relationships+xml", "xml": "application/xml"}
        defaults.update({pic.ext: pic.mime for _, pic in self.pictures})
        types = [f'<Default Extension="{ext}" ContentType="{mime}"/>' for ext, mime in defaults.items()]
        for part, kind in (("document", "document.main"), ("styles", "styles"), ("footer1", "footer")):
            types.append(f'<Override PartName="/word/{part}.xml" ContentType="{CONTENT}{kind}+xml"/>')
        buffer = BytesIO()
        with ZipFile(buffer, "w", ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml", f'<Types xmlns="{BASE}/package/2006/content-types">' +
                       "".join(types) + "</Types>")
            z.writestr("_rels/.rels", _rels([("officeDocument", "word/document.xml")]))
            z.writestr("word/document.xml", "".join(self.parts))
            z.writestr("word/styles.xml", _styles(self.ink))
            z.writestr("word/footer1.xml", footer)
            z.writestr("word/_rels/document.xml.rels", _rels(self.relations))
            for path, pic in self.pictures:
                z.writestr("word/" + path, pic.body, compress_type=ZIP_STORED)
        return buffer.getvalue()
