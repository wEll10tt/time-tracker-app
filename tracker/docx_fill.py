"""Fill a Word (.docx) template that contains {{placeholders}}.

No extra packages needed. How templates work:
  * Any {{name}} in the document is replaced with its value.
  * A table row that contains a "row marker" (e.g. {{line_desc}}) is copied once
    per item, so the table grows to fit however many lines there are.
You can freely restyle the template in Word; just keep the {{...}} words intact.
"""
import re
import zipfile
from xml.sax.saxutils import escape

PARA_RE = re.compile(r"<w:p(?:\s[^>]*?)?(?<!/)>.*?</w:p>", re.S)
TEXT_RE = re.compile(r"(<w:t(?:\s[^>]*)?>)(.*?)(</w:t>)", re.S)
PLACEHOLDER_RE = re.compile(r"\{\{\s*([A-Za-z0-9_]+)\s*\}\}")


def para_text(p_xml):
    return "".join(m.group(2) for m in TEXT_RE.finditer(p_xml))


def set_para_text(p_xml, new_text_escaped):
    """Put all the paragraph's text into its first text run (keeps that run's style)."""
    first = [True]

    def repl(m):
        if first[0]:
            first[0] = False
            return '<w:t xml:space="preserve">' + new_text_escaped + m.group(3)
        return m.group(1) + m.group(3)

    return TEXT_RE.sub(repl, p_xml)


def _merge_split_placeholders(xml):
    """Word sometimes splits {{name}} across several runs; join them back up."""
    def fix(m):
        p = m.group(0)
        if "{{" not in para_text(p):
            return p
        texts = [t.group(2) for t in TEXT_RE.finditer(p)]
        if all(t.count("{{") == t.count("}}") for t in texts):
            return p
        return set_para_text(p, "".join(texts))

    return PARA_RE.sub(fix, xml)


def _row_bounds(xml, idx):
    starts = [m.start() for m in re.finditer(r"<w:tr[\s>]", xml[:idx])]
    if not starts:
        return None
    s = starts[-1]
    e = xml.find("</w:tr>", idx)
    return (s, e + len("</w:tr>")) if e != -1 else None


def _sub(xml, values):
    return PLACEHOLDER_RE.sub(lambda m: escape(str(values.get(m.group(1), ""))), xml)


def fill_xml(xml, values, rows=None):
    xml = _merge_split_placeholders(xml)
    for marker, items in (rows or {}).items():
        idx = xml.find("{{" + marker + "}}")
        if idx == -1:
            continue
        b = _row_bounds(xml, idx)
        if not b:
            continue
        row = xml[b[0]:b[1]]
        xml = xml[:b[0]] + "".join(_sub(row, it) for it in items) + xml[b[1]:]
    return _sub(xml, values)


def placeholders_in(path):
    with zipfile.ZipFile(path) as z:
        xml = _merge_split_placeholders(z.read("word/document.xml").decode("utf8"))
    return sorted(set(PLACEHOLDER_RE.findall(xml)))


def fill_docx(template_path, out_path, values, rows=None):
    with zipfile.ZipFile(template_path) as zin, \
            zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            name = item.filename
            if name == "word/document.xml" or re.fullmatch(r"word/(header|footer)\d*\.xml", name):
                data = fill_xml(data.decode("utf8"), values, rows).encode("utf8")
            zout.writestr(item, data)
