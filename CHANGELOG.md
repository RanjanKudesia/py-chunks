# Changelog

All notable changes to `py-chunks` are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
Seeded 2026-08 from the git history for 0.4.5 → 0.6.0; earlier releases are
summarised only by their tags.

## [Unreleased]

Markdown changes for many `.docx` files, and chunk text for some, so re-index those
you need the fixes for.

### Changed

- Office files are read faster: most parts of a file are now unpacked and parsed
  once, where they were read again for each feature. Compared with 0.8.3, a
  typical `.xls` takes about a third less time, `.docx` and `.docm` a quarter less,
  `.odt` a fifth less, `.xlsm` and `.xltm` a seventh less and `.xlsx` up to a tenth
  less. Markdown from `.csv` takes about a third of the time it did.
- Markdown shows a list number of more than one level in full, in every format
  with list numbers: `- 10.48. Child`, where it was `48. Child`. Markdown has no
  such number itself, so the item is a bullet that says it. Chunks already had it.
- `.docx` Markdown: a line break inside a paragraph is a hard line break, where it
  started a new paragraph.
- `.docx`: tables nested more than 16 deep are kept as text in the cell they are in.

### Added

- `.docx`: the text of SmartArt, in chunks, Markdown and JSON.
- `.docx` and `.pptx`: axis titles, and the titles of charts that have no data.
  `.pptx` chart titles were missing altogether.
- JSON: a list item has `number` where its `marker` alone reads as another number.

### Fixed

- `.docx`: `get_json` no longer crashes on tables nested thousands deep, and
  `render_markdown` reads back the JSON of any nesting.
- `.docx`: text after a text box that holds a table, in the same paragraph, is no
  longer lost.
- A Word, PowerPoint, Excel, OpenDocument or EPUB file with a part in UTF-16, or
  with a byte that is not valid, keeps its text. Before, the document, slide or
  sheet could come back empty without an error, or the file was refused. When
  nothing in the main part can be read there is now an error.
- `.docx`: "no numbering" set on a paragraph or a style is respected.
- `.docx`: a footnote or endnote referred to from a paragraph of its own is in the
  Markdown and in chunk metadata.
- `.docx`: a text box in a header, footer or note is read once, not twice.
- `.docx` Markdown: links stand where they are in the text. Two links with the same
  words, or words that are also in an address, no longer spoil each other.
- `.docx` Markdown: a list item with a picture keeps its number, and a nested item
  after other content keeps its indent.
- `.docx`: a drop cap is joined to its word, "List Paragraph" text without
  numbering is no longer a bullet, and an empty nested table leaves nothing in its
  cell (`.odt` too).
- `.docx`: the Markdown and chunks made from the JSON match those made from the
  file in many more cases: list numbers, note marks in cells, spaces and tabs.
- `.pdf`: a document of blank pages gives an empty result instead of an error that
  calls it scanned. Pages with only drawn shapes still give an error, which now
  says so.

## [0.8.3] - 2026-12-31

Chunk text changes for `.doc` and `.ppt` files with numbered lists or headings, so
re-index those.

### Added

- `.doc` and `.ppt` keep the numbers of their lists: `1. First step`, `b) Second
  part`, in chunk text, in the Markdown and as `marker` in the JSON. A numbered
  `.doc` heading keeps its number too: `III. Math`.

### Fixed

- `.docx`: list items inside table cells now count, so the items after the table
  get the numbers Word shows. Before, they were too low.
- `.docx`: a paragraph whose formatting was changed with Track Changes on uses
  its new formatting. Before, the old one could win, for example showing a
  numbered item as a bullet.
- `.docx`: a block's `comments` in the JSON names each comment once. A comment on
  a range of text was listed twice.

## [0.8.2] - 2026-12-30

Chunk text changes for every numbered list and heading, so re-index your documents.
JSON saved by an earlier version has no list numbers for most formats, so make
it again to get them in chunks.

### List numbers

- A numbered list item's chunk text starts with its number, in every mode:
  `1. First step`, `b) Second part`, `iv. Third part`. Until now only plain text
  files and Word files in `semantic` mode kept it. Bullets are unchanged.
- This covers Word, PDF, Markdown, HTML, EPUB, email, notebooks, OpenDocument,
  RTF and PowerPoint. Numbers in legacy `.doc` and `.ppt` files are not read.
- In the JSON, a numbered item has its number in `marker` in the same formats.
  A PDF item's `marker` is the label as printed (`a)`, `(4)`, `3)`), and a
  lettered PDF list is `ordered`.

### Heading numbers

- A heading numbered by Word, LibreOffice or another word processor (`.docx`
  family, ODT, RTF) keeps its number: `2.1 Fees`, `Article II. Term`. It is in
  the chunk text, in `heading_path`, `section_heading` and `headings`, and in
  the Markdown. If you match headings by their exact text, allow for the number.
- In the JSON, `numbering` holds it for ODT and RTF too, and `text` stays
  without it. A heading's bullet is no longer given as its `numbering`.

### Fixed

- Word numbering is counted as Word counts it for lists that start at 0, lists
  that continue one another, lists restarted under a bullet, levels that never
  restart, legal numbering (`Section 1.01` under `Article I`) and levels
  changed for one list only.
- Markdown lists from HTML, OpenDocument and PowerPoint start at the number the
  file says. A bullet inside a numbered HTML list, and bullet levels of an
  OpenDocument list, are no longer written as numbers, and a second paragraph
  stays in its HTML list item.
- An RTF list item right after a heading keeps its number or bullet.
- PDF chunks no longer lose an initial or area code that starts a line, as in
  `D. E. Rumelhart` or `(202) 707-6577`.
- `sentence` mode no longer cuts `4.1.` from the title after it.
- Markdown made from a Word file's JSON counts Roman lists correctly.
- A Markdown list number may have up to nine digits, as CommonMark says.

## [0.8.1] - 2026-12-30

Page keys and chunk text change in some formats, so re-index your documents.

### Page numbers

- Word chunks carry `page_number` in every mode, with `page_start` and
  `page_end` when a chunk runs over several pages, and `page_break_type` when the
  break is explicit or the page is estimated.
- OpenDocument text and RTF chunks carry `page_start` and `page_end` when the
  file marks its page breaks. They have no `page_number`.
- `fit_tokens` therefore no longer merges Word chunks from different pages
  by default. OpenDocument text and RTF chunks still merge across pages, and
  the merged chunk's `page_end` names the last one; add `page_start` to
  `boundary_keys` to keep them apart.

### Changed

- `metadata_truncated: true` says that a header, footer, note, column name or
  category value in a chunk's metadata was shortened.
- `has_hidden_text` also marks hidden text in Word headers, footers, notes and
  comments, and text of hidden PowerPoint shapes. The JSON marks the same text
  with `hidden`.
- Legacy `.doc` footnote and endnote marks are in the Markdown and the JSON.
  DOCX notes referred to in table cells are marked and listed.
- OpenDocument tables repeat merged and repeated cells as Word tables do.
- `.odp` image chunks carry `slide_number`, `alt_text` and
  `document_metadata`. `.ppt` speaker notes are read in files without a slide
  index.
- PowerPoint: `Table:` stands before the table, and in `semantic` mode a slide
  outside every section no longer takes the section before it.
- HTML and EPUB: of an inline SVG only its text is read; `<noscript>` is read
  only when the page has no other text; comments give no images; a long
  paragraph stays whole in the JSON and Markdown.
- In email bodies, JSON values, raw notebook cells and PDF paragraphs, text
  that looks like Markdown at the start of a line is kept as written.
- Spreadsheets and CSV: `page_aware` gives the data inside any print area;
  `Column N` counts the sheet's own columns; comments of old `.xls` files are
  read; merged cells in `.ods` and in further tables of a sheet are filled; a
  tag in a cell stays visible in the Markdown.
- RTF titles and authors written as `\u` escapes are decoded.
- Pictures of the same file name in one email are numbered, not dropped.
- EPUB: the JSON names a picture as its image chunk does.
- Unusually long values are shortened where they are repeated. A name in
  chunk metadata (a heading, a `heading_path` part, a slide or section
  title, a document title or subject, a message field) is cut at 4 KB and
  ends in ` […]`. A contents list or address list copied into every chunk is
  cut to its share of 128 MB over all chunks, never below 16 KB a chunk.
  Such chunks say `metadata_truncated: true`. Chunk text is unchanged.
- Link targets over 256 bytes that are repeated on many runs come out of a
  16 MB budget for each document. Once it is spent, the text stays and the
  link is left out, in the JSON and the Markdown.
- A DOCX list marker over 255 bytes becomes the plain marker of its level, a
  notebook language name over 64 bytes is ignored, and a heading style name
  in the JSON is cut at 4 KB.

### Security and robustness

- Time and memory are bounded for: workbooks with very many print areas, very
  long column names or large shared formulas; Word files with comments that are
  never closed or very many notes and page breaks.
- An `<svg>` or `<noscript>` that is never closed no longer loses the rest of
  the page.
- CSV and TSV files are refused past the same text limit as workbooks. Legacy
  `.xls` files whose shared formulas come to more than 256 MB are refused.
- Small files that repeat one long value many times could make the library
  use several GB. This is now bounded.

### Fixed

- `fit_tokens`: with `merge_metadata` `"first"`, the `page_end` of a merged
  chunk names the last page it reaches, not the first chunk's. PDF chunks
  had this wrong range in 0.8.0.
- `fit_tokens(overlap=1.0)` means one token, as in js-chunks, not the whole
  budget.

## [0.8.0] - 2026-12-29

Chunk text and boundaries change in many formats, so re-index your documents.
Spreadsheet numbers now read as shown; the stored number is in the JSON `value`.

### Changed
- Spreadsheet numbers read as the sheet shows them (`25%`, `$1,148.00`,
  `00501`). Merged cells repeat their value down their rows and across the
  header row. Cell comments are in the JSON and the Markdown.
- A two-column form keeps its first row as data. `.ppt` paragraphs that are only
  digits are kept. Word headers, footers, notes and comments keep equations.
- Invalid mode arguments raise `ValueError` with the engine's messages, the same in
  py-chunks and js-chunks. A mode ignores the arguments it does not read; CSV,
  TSV and spreadsheets read `sentences_per_chunk` in every mode.
- `fit_tokens` keeps the source text's line breaks, repeats table headers and keeps
  code fenced.
- Engine changes by format: an embedded Outlook message is written with a
  `**Subject:**` label, its recipients and its own attachments, not headings;
  OpenDocument comments, headers and footers are annotations, with
  `header_text` / `footer_text` in default and structural metadata; in CSV and
  other delimited files an opening quote with no closing quote at the end of
  the field is plain text (valid RFC 4180 files are read as before);
  `header_row` holds at most 1,024 column names (256 in the parts of a cut
  chunk) and `col_count` the real number.
- One line below a plain header no longer decides a CSV file's delimiter.
- A sheet with a cell past row 1,048,576 or column 16,384 is unreadable and
  listed in `skipped_sheets`; a workbook that gives nothing else raises an
  error instead of returning an empty result.
- Repeated column, sheet and table names are bounded for each file (CSV and
  spreadsheets).
- The full list: https://www.chunkengine.dev/docs/changelog

### Security
- URLs are downloaded only over http and https, from public addresses, with a
  size limit and checked redirects.
- HTML images are read only from the HTML file's folder. Files that unpack to
  too much are refused.

## [0.7.1] - 2026-12-22

No change to this package's behaviour or output. Released with `rs-chunks`
0.7.1, which fixes a build failure in new Rust projects.

## [0.7.0] - 2026-12-22

### Added
- **`get_json(source, *, filename=None)`** — the whole document as structured
  data (`chunk-engine/document@1`): typed blocks in reading order, table cells
  with `rowspan` / `colspan`, formatting spans and links, list markers,
  threaded comments, footnotes, headers, footers and document properties.
  Every format the engine reads.
  Byte-identical with js-chunks and rs-chunks. JSON Schema:
  https://www.chunkengine.dev/schema/document-1.json

- **`chunk_document(doc, *, mode=…)` / `render_markdown(doc)`** — chunks and
  markdown from a structured document (`get_json`'s dict or its JSON text,
  edited or not), with the modes and parameters of `get_chunks`. For an
  unedited document the output equals `get_chunks` / `get_markdown` on the
  file, except the cases listed per format below and, in Word, three
  documented ones. A value that is not a
  `chunk-engine/document@1` document raises `RuntimeError`.
- **`get_json`: `drawing` blocks and `paragraph` links** — a chart or shape with
  no picture is now a `drawing` block (it was missing); pictures and breaks
  sharing a paragraph with an earlier block carry `paragraph: <id>`.
- **Structured JSON for PDF.** `.pdf` joins the structured document: headings
  (inferred from type size, ranked across the document), paragraphs with
  bold / italic / link spans, lists, tables, images by their published name,
  each with its real page (`pagination.basis: "physical"`), plus the file's
  properties (`/Info` and XMP, XMP winning unless `/Info` is newer —
  ISO 32000-1 §14.3.2; `/Lang`). Chunks and markdown from a PDF
  document equal the file's in every mode except `default`, which ranks
  headings per page on the file path (23 of 48 test PDFs differ there).
- **Structured JSON for PowerPoint** (`.pptx` `.potx` `.potm` `.ppsx`
  `.ppsm`). Each slide's title is a level-1 heading, followed by its text
  (paragraphs and lists, with bold / italic / link spans), tables with real
  merged cells (`colspan` / `rowspan`), pictures by their published name,
  and SmartArt and charts as `drawing` blocks holding their text or data
  table. Every block carries `location.slide`, and text also carries
  `location.shape`. `annotations.slides` holds one record per slide:
  `number`, `title`, `hidden`, `section`, `notes`. The schema adds
  `location.shape`, `drawing.blocks` and `annotations.slides`, all optional.
  For an unedited deck, `chunk_document` / `render_markdown` give exactly what
  `get_chunks` / `get_markdown` give on the file, in every mode (all 64 test
  decks, no exceptions).
- **Structured JSON for spreadsheets and delimited text** (`.xlsx` `.xls`
  `.xlsm` `.xlsb` `.ods` `.xltx` `.xltm` `.csv` `.tsv`).
  - Each sheet is one `table` block with `location.sheet` and
    `location.range` (`"B5:K200"`); the workbook's pictures follow all the
    tables, each naming its sheet. A table's `id` is its sheet's position.
  - Cells carry the text chunks show, plus a `type` (`number`, `boolean`,
    `date`, `duration`, `error`, or `string` for an empty string) where the
    text does not say it.
  - `annotations.sheets` holds one record per worksheet: `name`, `error`,
    named `tables`, ODS `named_ranges`, `print_areas`.
  - A CSV/TSV file is one `table` of its records, with the detected
    delimiter in `metadata.custom.delimiter`.
  - For an unedited file, `chunk_document` / `render_markdown` give exactly
    what `get_chunks` / `get_markdown` give, in every spreadsheet and
    delimited mode (all 148 test files, no exceptions).
- **Structured JSON for HTML and EPUB** (`.html` `.htm` `.epub`).
  - Headings, paragraphs, code, lists and tables, as the engine's HTML reader
    finds them. HTML properties come from `<head>`.
  - An EPUB's blocks carry `location.chapter`, and `annotations.chapters`
    records each spine document's `href` and whether it is the book's
    navigation. The package's Dublin Core metadata fills `metadata`.
  - Chunks and markdown from the JSON equal the file's in every mode (all 68
    test files).
- **Structured JSON for Markdown and plain text** (`.md` `.txt`).
  - Headings, paragraphs, lists, tables and code as the engine's readers
    find them, with fields cleaned for reading.
  - Each block also keeps `source`, its text as written, so the sources
    joined are the file's body.
  - Markdown front matter fills `metadata`.
  - Chunks and markdown from the JSON equal the file's in every mode (83 test
    files), except the markdown of a file that is only whitespace, which has
    no blocks.
- **Structured JSON for email, OpenDocument, RTF, notebooks and JSON**
  (`.eml` `.mbox` `.msg` `.odt` `.odp` `.rtf` `.ipynb` `.json` `.jsonl`
  `.ndjson`).
  - The blocks of the Markdown each format is chunked from, with `source`.
  - `metadata.custom` is the format's `document_metadata` (common keys also
    typed).
  - `location.record` marks each JSON block's record.
  - `annotations.messages` holds a mailbox's message headers.
  - Chunks and markdown from the JSON equal the file's in every mode (146
    readable test files).
- **Structured JSON for legacy `.doc` and `.ppt`.**
  - Headings, paragraphs, lists (with depth) and tables, with real
    per-row cells.
  - `.doc` blocks carry their hard page; `.ppt` blocks their slide, with one
    `annotations.slides` record per live slide.
  - `metadata.custom.source` is the name chunks report as `source`.
  - Chunks and markdown from the JSON equal the file's in every mode (all 56
    test files). Every format the engine reads now has structured JSON.
- **Every chunk says which JSON blocks it came from: `metadata.blocks`.**
  - The ids, ascending, of the top-level `get_json` blocks whose text is in the
    chunk: go from a search hit back to the table, heading or list it was cut
    from, with its page, rows and formatting.
  - In every format and mode, from `get_chunks` and `chunk_document`. A document you
    edited keeps its own ids.
  - Not on image chunks, and not when streaming a PDF in `default` mode: that
    stream reads a page at a time, and block ids depend on the whole
    document. `default` without streaming has it, and so do the other modes'
    streams.
  - `fit_tokens` keeps it right: a merged chunk names both sides' blocks, and
    each part of a split chunk keeps the whole chunk's.
- **JSON positions.** `.doc` documents say `pagination.basis: "breaks"`,
  `.mbox` blocks carry `location.message` and `.odp` blocks `location.slide`.

### Changed — chunk output

Measured against 0.6.4 on every test file, in every mode and markdown. Every
text chunk gains `metadata.blocks`. Beyond that, output changed in Word and
PowerPoint files, and in the formats read as HTML or Markdown: `.md`, `.html`,
`.epub`, e-mail, `.rtf`, `.odt`, `.odp`, the JSON family and `.pdf`. In `.doc`
and `.ppt` only `source` and section cuts changed. Spreadsheets and `.txt`
changed only where a chunk was too long. No text was lost in a changed file; HTML comments
and tag attributes that leaked into chunks are gone.

- **No chunk is over 6,000 characters**, in any format, mode or parameters. One
  huge table row, cell, line of code, page or window used to come out as a
  single chunk (1.1 million characters in one test file). It is now cut at a
  blank line, line, sentence or word, and each part of a table repeats its
  header rows. The parts share the chunk's metadata, and `metadata.blocks` is
  right for each. Spreadsheet chunkers given a larger `max_chunk_chars` keep it.
  PowerPoint windows are cut the same way instead of shortened, so `truncated`
  is always `false`.
- **Word and `.doc` sections and pages are no longer cut mid-word.**
- **Characters that look like markup are kept.** Citations `[12]`, `arr[0]`,
  `M*A*S*H`, `__init__`, `List<String>`, `<name>` and backslash paths came out
  of e-mails, JSON, RTF, OpenDocument, PDF and HTML with characters missing.
  Chunks now hold them as written, and markdown escapes them where a Markdown
  reader would otherwise swallow them.
- **A wrapped list item is one item.** A Markdown item typed over several
  lines was cut into an item and a paragraph; it now stays together, on one
  line. Lists give fewer, longer chunks.
- **HTML: a line break in the source is a space.** It no longer splits a
  heading, a list item or a table cell over two lines.
- **HTML: table values stay in their column.** Empty cells keep their place,
  `colspan` and `rowspan` are counted, and `<th>` and `<td>` keep their order.
  Columns with no text at all are left out.
- **HTML: `<` before a space or digit is text** (`3 < 4`), and a quoted
  attribute may contain `>`.
- **E-mail: a message with only an HTML body is read by the HTML reader**, so
  headings and table cells no longer run together. `text/enriched` and
  `text/richtext` bodies show their words, not their commands.
- **`.doc` / `.ppt`: `source` is the file's name** in all three SDKs. Python
  and Rust reported the path, JavaScript the name.
- **Word: no phantom spaces inside words or before punctuation.** Runs are
  joined as written, not with a space. `Hope this works .` → `Hope this
  works.`; `[ править ]` → `[править]`.
- **Word: a page break inside a paragraph separates the text on either side.**
  `BLA BLA` → `BLA` / `BLA` (`poi_saut_page.docx`).
- **Word: headings defined through styles are headings.** A paragraph whose
  style is based on a heading style, or is named like one, is now a heading
  in markdown and in chunk metadata: markdown `Test` → `# Test`, and
  `section_heading` `null` → `"Репортажи"`.
- **Word: list nesting and numbering.** Nested bullets indent in markdown
  (`- Text-based formats` → `  - Text-based formats`). Numbered lists use
  Word's own numbers, and `semantic` writes Word's marker.
- **Word: page numbers come from Word's saved layout.** When the file
  records where Word broke its pages, `page_number` follows Word
  (`all_round.docx`: 3 → 2) and `page_aware` groups by Word's pages.
  `page_break_type` is now `explicit`, `rendered` or `estimated`. Files
  without that record behave as before.
- **Word `document_metadata`.** The header/footer is the first section's
  default one (was the first `header*.xml` in the zip), and `image_count`
  counts the pictures the document uses (was every file under
  `word/media/`).
- **PowerPoint** — see the phantom-space, alt-text and placeholder entries
  under Fixed. `slide_title` and `section_heading` lose the same stray
  spaces, and `keyword_density` is recomputed from the corrected text.
- Where a change moves chunk boundaries, `chunk_index`, `total_chunks` and
  `paragraph_count` follow.

### Fixed
- **Word: the first footnote's text** was missing from `footnotes`.
- **Word: non-breaking hyphens and line breaks in cells** are kept:
  `555‑1234` came out as `5551234`.
- **Word: a cell marked as merged with nothing above it** lost its text.
- **CSV: a file whose every line starts with `#`** (a colour list) was read as
  comments only and came out empty.
- **PowerPoint image chunks: alt text is decoded.** `alt_text` came through
  with escapes such as `&#xA;` still in it. It is now decoded, with whitespace
  collapsed, as markdown already did (11 images, one test deck).
- **PowerPoint: "Content Placeholder N" is not alt text.** Markdown showed
  `[Image: Content Placeholder 6]` for a picture whose only name is
  PowerPoint's generic one. It now shows `[Image]`, as image chunks already
  did (3 test decks).
- **PowerPoint: no phantom spaces inside words.** A word split across
  formatting runs (`Ki` + `-Yung`) came out with a space inside it
  (`Ki -Yung`), and repeated spaces were kept. Runs are now joined as written;
  a line break is still one space. Markdown wraps emphasis around merged runs
  (`**Ki-Yung**`, not `**Ki** **-Yung**`). Affects 13 of 64 test decks.
- **Every image in a paragraph is returned.** Markdown, `section` and
  `semantic` looked only at a paragraph's first drawing, so a paragraph whose
  first picture was a `.wmf`/`.emf` returned no images at all, and later
  pictures in the same paragraph were dropped. All outputs now return the same
  images for the same file.
- **Pictures inside table cells appear in markdown**, after their table.
- **Image `alt_text` in `default` / `structural` image chunks** was empty
  whenever the paragraph also contained text; it now carries the alt text.
- **Escaped characters in Word attributes are decoded**: image alt text
  (`&#xA;`, `&quot;`, `&amp;`), comment authors, and URLs inside HYPERLINK
  fields. `[Image: …]` markers stay on one line.
- **Numbered sub-lists nest in markdown.** Children are indented to their
  parent's content column (3 spaces under `1. `), which CommonMark requires.

## [0.6.4] - 2026-09-12

### Added
- **`fit_tokens` holds its budget on every input.** The split ladder bottoms
  out at a character-level bisection sized by your own counter, so
  whitespace-free text (CJK, long URLs, base64, minified code) can no longer be
  emitted over budget as one run. Parts reassemble losslessly.
- **`counter` accepts the tokenizer you hold** — a tiktoken `Encoding`, a
  HuggingFace tokenizer, an encoding or model name, or a callable. Exported as
  `coerce_counter`.
- **`fit_tokens(..., overlap=)`** — an int or a fraction of the budget, within
  one engine chunk; overlapped parts still respect the budget.
- **`chunk_text(text)`** — chunk a bare string through the plain-text pipeline.

## [0.6.3] - 2026-08-18

### Added
- `fit_tokens(chunks, counter, budget, ...)` — re-fits `get_chunks` output to a
  token budget using **your** tokenizer (tiktoken, HuggingFace, any
  `Callable[[str], int]`). Guarantees no chunk exceeds the budget on all 36
  formats while keeping `content_type` and `metadata`, including the repeated
  table headers that make a retrieved row interpretable. Knobs: `min_tokens`,
  `merge`, `split`, `merge_metadata`, `oversize`, `respect_boundaries`.
  **Deliberately parity-exempt**: output depends on the counter you pass, so it
  is not part of the byte-identical cross-SDK contract. `js-chunks` ships the
  same helper as `fitTokens`.

### Changed
- `fit_tokens` now **rejects an unrecognised** `split` / `merge` /
  `merge_metadata` / `oversize` value instead of silently falling through to a
  default branch. A typo such as `split="sentances"` used to quietly select the
  hard whitespace split — a different chunking strategy, applied without
  complaint. A non-callable `counter` is rejected too.
- **Empty documents return `[]` instead of raising** for `.txt`, `.html` and
  `.md`. They now match `.docx`/`.ppt`/`.xlsx`, which always did this. A
  structurally invalid file still raises a typed exception carrying a remedy —
  e.g. a PDF with no text layer still tells you to pass `list_images`. Branch on
  `if not chunks:` for emptiness and on the exception for failure.
- **CSV/TSV `encoding` now defaults to `"auto"`** (was `"utf-8"`). UTF-8 is tried
  strictly first, so any file that already decoded is byte-identical; detection
  only runs where the old code raised. A latin-1 CSV now reads like a latin-1
  `.txt` instead of failing. Naming an encoding explicitly still forces it.
- `chunk_xlsx(mode="default")` is accepted. It always worked through
  `get_chunks`, and the engine's dispatch arm is `"row" | "default"` — only the
  Python validator and the error message disagreed.

### Fixed

- **HTML that is not UTF-8 now decodes** instead of raising `OSError` or
  returning mojibake. An HTML document is read using its own declared encoding:
  BOM, then valid UTF-8, then `<meta charset=…>`, then detection. A
  `windows-1251` or `iso-8859-6` page now chunks correctly. Valid UTF-8 always
  wins over a conflicting declaration, so nothing that already worked changes.
  Engine change — applies to all three SDKs.

- A malformed `.xls` could drive unbounded allocation and get the process
  OOM-killed — uncatchably, since it happened before any panic. Upgraded the
  spreadsheet reader; 9 of Apache POI's 15 fuzzer fixtures previously allocated
  >2 GB from inputs as small as 1,782 bytes. That upgrade also fixed four
  parsing defects: a custom number format now applied, stray carriage returns
  normalised out of cell text, an ODS column offset corrected, and one XLSB file
  that previously failed to open.
- Spreadsheet `semantic` mode had no size bound and could emit a
  2.9-million-character chunk; it now respects the documented 1,500-character
  cap, splitting at row boundaries.

## [0.6.2] - 2026-08-08

### Fixed
- **`stream_chunk_doc`, `stream_chunk_ppt` and `stream_chunk_docx` skipped
  argument validation.** `stream_chunk_doc` and `stream_chunk_ppt` ran no
  mode or numeric check at all, so a typo'd `mode` silently streamed
  *default-mode* chunks instead of raising — the quietest possible failure.
  `stream_chunk_docx` raised `NotImplementedError: Streaming for <mode> mode
  coming soon` (every mode streams; nothing was unimplemented) and checked only
  `window_size`. All three now run the same `_validate_*_options` their batch
  and bytes routes run, so an invalid mode or argument is a `ValueError`
  wherever you enter. **`stream_chunk_docx` no longer raises
  `NotImplementedError`** — catch `ValueError`. The identical bug was fixed for
  `stream_chunk_pptx` earlier and never propagated to its three siblings.
- **EPUB accepted invalid mode arguments and returned no chunks.**
  `get_chunks("book.epub", mode="sliding_window", window_size=100,
  overlap=100)` returned **0 chunks** where a valid call returns 1,440. The
  engine's EPUB facade never ran the shared argument check, and its per-chapter
  builder failures are deliberately swallowed (an image-only cover page must not
  abort a whole book), so a caller mistake became "this book is empty". Fixed in
  the engine: `ValueError`, with the same message every other format raises.
- **Spreadsheets silently accepted `paragraphs_per_page=0`.** The spreadsheet
  family paginates by `rows_per_chunk`, so `paragraphs_per_page` was dropped at
  the dispatch mapping site and never validated — while three docs pages promise
  it is rejected. `get_chunks("book.xlsx", mode="page_aware",
  paragraphs_per_page=0)` (and the bytes and streaming routes) now raise
  `ValueError`.

### Changed
- **One wording per rejection.** `chunkers/doc.py`, `chunkers/ppt.py` and
  `chunkers/docx.py` said `window_size must be > 0` (and doc/ppt also
  `sentences_per_chunk must be > 0`, `paragraphs_per_page must be > 0`) where
  the engine says `... must be greater than 0`; `chunkers/xlsx.py` said
  `window_size must be >= 1`. All now use the engine's verbatim strings, held in
  module-level constants shared by the batch, streaming and with-images entry
  points (the pattern `chunkers/pptx.py` already used). The exception **type** is
  unchanged (`ValueError`) — code matching on message *text* for these four
  formats must update. Branch on the exception type, not the message.
- **Python 3.9 compatibility (the declared floor was broken).** `import
  py_chunks` raised `TypeError: unsupported operand type(s) for |: 'type' and
  'NoneType'` on CPython 3.9 — 41 runtime-evaluated PEP 604 unions (`str |
  None` and friends) in function signatures across `_sources.py`,
  `chunkers/csv.py`, `chunkers/tsv.py`, `chunkers/pptx.py` and
  `chunkers/xlsx.py`. `from __future__ import annotations` is now present in
  all 22 package modules (and in the two test modules that had the same
  problem), so annotations are never evaluated at definition time. Verified by
  importing and running the cp39-abi3 wheel on CPython 3.9.6. `requires-python
  = ">=3.9"` and the 3.9 classifier are now true statements.

### Added
- `py_chunks.__version__`, read from the installed distribution metadata via
  `importlib.metadata`, so it cannot drift from what pip installed. Exported
  through `__all__`.
- A **Python 3.9 wheel-test job** in the release workflow (`test-linux-py39`),
  gating `publish` alongside the existing 3.11 job. The 3.11 job proves the
  stable ABI spans versions; the 3.9 job proves the Python sources contain no
  post-3.9 syntax — a class of breakage no other job in the matrix could see.

## [0.6.1] - 2026-08-08

### Added
- No-filesystem bytes API bound from the engine: `get_chunks_from_bytes`,
  `get_chunks_with_images_from_bytes`, `get_markdown_from_bytes`,
  `get_markdown_with_images_from_bytes`, `chunk_csv_from_bytes` and
  `csv_to_markdown_from_bytes` in `py_chunks._rust`. The Python
  bytes/file-object/upload/URL paths now call these directly instead of
  round-tripping through a temp file (output verified byte-identical).
- Type information: `py.typed` marker, complete `_rust.pyi` stub covering the
  whole compiled surface (222 names), and the `Typing :: Typed` classifier.
- Linux aarch64 wheels in the release workflow, plus a wheel-install test job
  (installs the built cp39-abi3 wheel on Python 3.11 and runs the
  corpus-independent test subset).
- `__all__` now exports every format module's `chunk_*`/`stream_chunk_*` pair
  (18 modules); README module list updated to match.
- This changelog.

### Changed
- Wheels are built against pyo3's `abi3-py39` stable ABI: one wheel per
  platform now covers CPython 3.9+ (previously cp313-only, so 3.9–3.12 users
  fell back to a source build).
- The GIL is released while the Rust engine parses and chunks
  (`Python::allow_threads` across all entry points, streaming constructors and
  iterator pulls) — a long parse no longer blocks other Python threads.
- `py_chunks/__init__.py` refactored: format routing tables and helpers moved
  to `py_chunks/_dispatch.py`, source-agnostic entry points to
  `py_chunks/_sources.py`; the twin 17-branch streaming ladders are now one
  table-driven router. Public API unchanged.
- Stale docstrings that listed 8–9 formats now describe the full 36-format
  surface.
- PyPI metadata: project URLs (homepage/docs/repository), full classifier set,
  and an accurate description.

### Fixed
- Two image test suites resolved fixtures relative to the working directory
  and silently skipped unless pytest ran from the repo root; they now use the
  same absolute fixture resolution as every other suite.
- 17 stale skip-reason strings referencing a nonexistent `tests/fixtures/`
  directory.
- Streaming-from-bytes no longer leaks its temp file when iterator
  construction fails (e.g. an invalid mode).
- Stale 0.4.x wheels removed from git tracking; `dist/` ignored and excluded
  from the crate archive.

## [0.6.0] - 2026-08-07

The consolidation release: the per-format Rust fork inside this package was
retired and every format now binds the single vendored `rs-chunks` engine
shared with `js-chunks` and the Rust crate.

### Changed
- All 17 format binding groups migrated onto the vendored engine
  (`crates/rs-chunks`); the PyO3 layer is generated by binding macros and
  contains no parsing logic of its own.
- The engine now owns PDF parsing; `structural` mode on PDF routes
  to the real structural pipeline instead of `default`.
- Streaming yields chunks lazily instead of pre-building every dict.
- Image names are identical across the Python/JS/Rust SDKs.
- Dropped the unused `pypdfium2` dependency — PDFium ships inside the wheel
  via `liteparse`.

### Added
- Dozens of ported format fixes ahead of the migration, including: .doc
  tables/list depth/breadcrumbs, .doc FIB/piece-table offsets,
  JSON `record_range` metadata, xlsx workbook repair and skipped-sheet
  reporting, email threading headers and mbox per-message
  metadata, eml charset-mismatch retry, msg legacyDN and
  image attachments, epub TOC/metadata, pptx SmartArt
  and embedded charts, docx multi-image and table-cell image
  extraction, txt encoding detection, markdown/html
  entity and structure fixes.

### Fixed
- Post-migration engine re-syncs: PDF subset-font decoding, column
  split, inline-image strip hardening, base-14 font metrics,
  whitespace measurement; ipynb ANSI stripping; msg
  RTF codepages; ODS named ranges; bounded over-long lines;
  normalised line endings.
- The pylint gate is real and the built `.so` is no longer tracked.
- Release packaging: the vendored engine ships the README its manifest names.

## [0.5.0] - 2026-07-28

### Added
- Seven new formats: `.eml`/`.mbox` (MIME email), `.odt`/`.odp`
  (OpenDocument), `.json`/`.jsonl`/`.ndjson` (record-per-chunk).
- Image extraction for the spreadsheet family and HTML.

### Changed
- PDF parsing rewritten on `liteparse` (vendored PDFium) — the previous PDF
  stack and its external binary resolution are gone.

## [0.4.7] - 2026-07-02

### Added
- Image extraction for legacy `.doc` and `.ppt` via MS-ODRAW BLIP records
  (JPEG/PNG).

## [0.4.6] - 2026-06-19

### Fixed
- README: PPT in the description, simplified XLSX/CSV quick start, `.pdf`
  listed under `list_images` support.

## [0.4.5] - 2026-06-17

Baseline for this changelog. Earlier history (0.1.x–0.4.4) predates it; see
git tags.

[Unreleased]: https://github.com/RanjanKudesia/py-chunks/compare/v0.8.3...HEAD
[0.6.2]: https://github.com/RanjanKudesia/py-chunks/compare/v0.6.1...v0.6.2
[0.6.1]: https://github.com/RanjanKudesia/py-chunks/compare/v0.6.0...v0.6.1
[0.6.0]: https://github.com/RanjanKudesia/py-chunks/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/RanjanKudesia/py-chunks/compare/v0.4.7...v0.5.0
[0.4.7]: https://github.com/RanjanKudesia/py-chunks/compare/v0.4.6...v0.4.7
[0.4.6]: https://github.com/RanjanKudesia/py-chunks/compare/v0.4.5...v0.4.6
[0.4.5]: https://github.com/RanjanKudesia/py-chunks/releases/tag/v0.4.5
