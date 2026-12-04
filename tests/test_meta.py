import zipfile

from doc_meta import pdf_date, people, read

CORE = """<?xml version="1.0"?><cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
 xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/">
<dc:creator>Jane Doe</dc:creator><cp:lastModifiedBy>jsmith</cp:lastModifiedBy>
<dcterms:created>2022-03-01T09:00:00Z</dcterms:created><cp:revision>7</cp:revision></cp:coreProperties>"""
APP = """<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">
<Application>Microsoft Office Word</Application><Company>Acme BV</Company><TotalTime>42</TotalTime></Properties>"""
DOC = '<w:document xmlns:w="x"><w:ins w:author="Piet Jansen" w:date="2022"/><w:del w:author="Jane Doe"/></w:document>'
SETTINGS = '<w:settings xmlns:w="x" xmlns:r="y"><w:attachedTemplate r:id="rId1"/></w:settings>'
RELS = '<Relationships><Relationship Id="rId1" Target="file:///C:\\Users\\jdoe\\AppData\\Roaming\\Microsoft\\Templates\\Normal.dotm"/></Relationships>'


def make_docx(path):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("docProps/core.xml", CORE)
        z.writestr("docProps/app.xml", APP)
        z.writestr("word/document.xml", DOC)
        z.writestr("word/settings.xml", SETTINGS)
        z.writestr("word/_rels/settings.xml.rels", RELS)
        z.writestr("word/media/image1.png", b"x")
    return path


def test_docx(tmp_path):
    r = read(make_docx(tmp_path / "a.docx"))
    assert r["author"] == "Jane Doe" and r["last_modified_by"] == "jsmith"
    assert r["company"] == "Acme BV" and r["software"] == "Microsoft Office Word" and r["edit_minutes"] == "42"
    assert r["revision_authors"] == ["Jane Doe", "Piet Jansen"]
    assert "jdoe" in r["template_path"] and r["embedded_media"] == 1
    ppl = people([r])
    assert ppl["Jane Doe"] == 2 and ppl["jdoe (from file path)"] == 1


def test_pdf(tmp_path):
    p = tmp_path / "x.pdf"
    p.write_bytes(b"%PDF-1.4\n1 0 obj<</Author (Jane \\(JD\\) Doe)/Producer <FEFF0041006300720061>"
                  b"/CreationDate (D:20230102030405+01'00')>>endobj\n2 0 obj<</Type /Page >>endobj\n%%EOF")
    r = read(p)
    assert r["author"] == "Jane (JD) Doe" and r["producer"] == "Acra"
    assert r["created"] == "2023-01-02T03:04:05+01:00" and r["pages"] == 1


def test_pdf_date():
    assert pdf_date("D:2021") == "2021-01-01T00:00:00"
    assert pdf_date("D:20210304050607Z") == "2021-03-04T05:06:07Z"


def test_bad_file(tmp_path):
    p = tmp_path / "broken.docx"
    p.write_bytes(b"nope")
    assert "error" in read(p)
