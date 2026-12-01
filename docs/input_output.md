# Inputs and outputs

The CLI accepts a LaTeX directory or main file, a DOCX document, or a text-searchable PDF. Optional evidence and venue information enter the review context. Section selectors match LaTeX or Word headings, or PDF page labels such as `Page 2`.

Each review writes the profile, findings, summary, validation results, and a LaTeX project ZIP. When compilation works, it also produces annotated and comments-off PDFs. PDF and Word inputs additionally receive annotated native copies. Their generated LaTeX projects contain extracted text renditions. See the [command-line guide](cli.md) for commands and format limitations.
