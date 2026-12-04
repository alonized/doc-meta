# doc-meta

Who made this document, on what, and when?

Office files and PDFs carry a surprising amount of metadata: author names, the account that last saved it, the company the copy of Word is licensed to, edit time, and template paths like `C:\Users\jdoe\...` that leak Windows usernames. Run doc-meta on a folder of documents pulled from a website and you get a list of the people behind them.

```
$ doc-meta ./downloads

./downloads/annual-report.docx
  author            Jane Doe
  last_modified_by  jsmith
  created           2022-03-01T09:00:00Z
  software          Microsoft Office Word
  company           Acme BV
  edit_minutes      42
  revision_authors  Jane Doe, Piet Jansen
  template_path     file:///C:\Users\jdoe\AppData\Roaming\Microsoft\Templates\Normal.dotm

./downloads/price-list.pdf
  author            Piet Jansen
  software          Microsoft® Excel® for Microsoft 365
  created           2023-01-02T03:04:05+01:00

people across all files
    3×  Jane Doe
    2×  Piet Jansen
    1×  jsmith
    1×  jdoe (from file path)
```

| format | fields |
|---|---|
| docx / xlsx / pptx | author, last modified by, company, manager, software + version, created / modified / printed, revision, total edit time, **tracked-change and comment authors**, **attached template path** |
| odt / ods / odp | author, last editor, generator, dates, editing time and cycles |
| pdf | Info dictionary + XMP: author, creator tool, producer, dates (with timezone), document id, page count |

Pair it with a `filetype:pdf site:target.com` search ([dork-gen](https://github.com/alonized/dork-gen) makes those).

```bash
pip install git+https://github.com/alonized/doc-meta
doc-meta report.docx
doc-meta ./folder --json > meta.json
```

Standard library only. The example output above is illustrative.

MIT
