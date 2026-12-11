"""T1.7 验收：Markdown / HTML / PDF / DOCX 四种格式解析出标题层级。"""

import tempfile
from pathlib import Path

from app.ingest.parsers import parse_document, parse_html, parse_markdown


def _tmp_file(name: str, data: bytes) -> Path:
    d = Path(tempfile.mkdtemp(prefix="wmcs-parser-"))
    f = d / name
    f.write_bytes(data)
    return f


def test_markdown_heading_hierarchy() -> None:
    md = (
        "# Customs Guide\n\n"
        "Intro paragraph.\n\n"
        "## Held at customs\n\n"
        "Reason one.\n\n"
        "### Documents\n\n"
        "- ID copy\n- Receipt\n\n"
        "## Clearing steps\n\n"
        "Pay duties first.\n"
    )
    doc = parse_markdown(md, title="Customs Guide")
    assert doc.title == "Customs Guide"
    headings = [(s.level, s.heading) for s in doc.sections]
    assert headings == [
        (1, "Customs Guide"),
        (2, "Held at customs"),
        (3, "Documents"),
        (2, "Clearing steps"),
    ]
    # 每个 section 带出自己路径与正文
    docs = next(s for s in doc.sections if s.heading == "Documents")
    assert docs.path == "Customs Guide > Held at customs > Documents"
    assert "ID copy" in docs.text
    assert docs.level == 3


def test_markdown_without_h1_uses_given_title() -> None:
    doc = parse_markdown("Just one paragraph, no headings.", title="Plain")
    assert doc.title == "Plain"
    assert len(doc.sections) == 1
    assert doc.sections[0].heading == "Plain"
    assert doc.sections[0].text == "Just one paragraph, no headings."


def test_html_heading_hierarchy_ignores_scripts() -> None:
    html = """
    <html><head><title>FAQ Page</title>
    <style>.x { color: red }</style>
    <script>alert('x')</script></head>
    <body>
      <h1>Shipping Rules</h1>
      <p>Rules apply to all parcels.</p>
      <h2>Restricted items</h2>
      <ul><li>Batteries</li><li>Flammables</li></ul>
      <table><tr><td>Item</td><td>Allowed</td></tr></table>
    </body></html>
    """
    doc = parse_html(html)
    assert doc.title == "Shipping Rules"
    assert [(s.level, s.heading) for s in doc.sections] == [
        (1, "Shipping Rules"),
        (2, "Restricted items"),
    ]
    restricted = doc.sections[1]
    assert "Batteries" in restricted.text
    assert "alert" not in restricted.text
    assert "color: red" not in restricted.text


def test_pdf_parser_extracts_text() -> None:
    pytest = __import__("pytest")
    pytest.importorskip("pypdf")
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    f = _tmp_file("blank.pdf", b"")
    with open(f, "wb") as fh:
        writer.write(fh)

    doc = parse_document(f.read_bytes(), filename="blank.pdf")
    assert doc.title  # 空 PDF 也应产生一个带标题的文档（标题取文件名）


def test_docx_parser_extracts_headings() -> None:
    pytest = __import__("pytest")
    pytest.importorskip("docx")
    import docx

    d = docx.Document()
    d.add_heading("Warehouse Policy", level=1)
    d.add_paragraph("All parcels are scanned at intake.")
    d.add_heading("Storage", level=2)
    d.add_paragraph("Stored up to 30 days.")
    f = _tmp_file("policy.docx", b"")
    d.save(f)

    doc = parse_document(f.read_bytes(), filename="policy.docx")
    assert doc.title == "Warehouse Policy"
    assert [(s.level, s.heading) for s in doc.sections] == [
        (1, "Warehouse Policy"),
        (2, "Storage"),
    ]


def test_parse_document_dispatches_by_extension() -> None:
    doc = parse_document(b"# Title\n\nBody", filename="a.md")
    assert doc.sections[0].heading == "Title"

    doc = parse_document(b"<h1>Html Title</h1><p>Body</p>", filename="a.html")
    assert doc.sections[0].heading == "Html Title"

    pytest = __import__("pytest")
    with pytest.raises(ValueError):
        parse_document(b"x", filename="a.xyz")
