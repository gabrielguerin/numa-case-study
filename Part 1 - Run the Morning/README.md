# Part 1 – Run the Morning

The response source is [case-study.md](case-study.md). Its YAML metadata sets the title, candidate, language, A4 page size, readable font size and margins. The headings and Markdown tables organize the Eisenhower Matrix, ranked queue, dispositions and concise rationales, followed by the two messages and a brief AI-use note for PDF export.

Record new Part 1 exercise prompts verbatim in [prompts/](prompts/), following the [central prompt-log instructions](../prompts/README.md).

The brief limits the main response to two pages. Keep the table and messages concise, and inspect pagination before submission. The AI-use note is excluded from that two-page limit.

## PDF conversion

The Markdown uses standard Pandoc-compatible syntax. From this directory, with Pandoc and a XeLaTeX distribution installed, run:

```bash
pandoc case-study.md --pdf-engine=xelatex -o case-study.pdf
```

With a PDF viewer, confirm that the table remains readable, headings appear in order, and the main response fits within two pages. The resulting `case-study.pdf` is the document to submit separately. Gabriel will perform this conversion himself.

Status: revised response prepared following Gabriel's review of the initial draft. Final PDF pagination and review remain pending.
