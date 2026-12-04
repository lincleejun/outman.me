---
name: share-page
description: Build, check and publish HTML pages (report, review, plan, explainer, diff, chart, dashboard) on share.outman.cc in the house style and hand back the link; list, search and download pages shared earlier. Use whenever a page is meant for someone else to open, or when asked what was shared before — never publish a static page to a third-party artifact host (collaborative or live-data work uses Claude Artifact types instead, see RULE.md).
---

# share-page

One CLI, `./share`, in this directory. Run it from the "Base directory for this skill" shown when
the skill loads (or prefix that path). Source of truth is `skills/share-page/` in the `outman.me`
repo; this directory is an installed copy — edit in the repo, push, then `git pull && scripts/install.sh`
on each machine. Never edit the copy.

## Use when

- A static HTML page is meant for someone else to open: report, review, plan, explainer, diff, chart or dashboard snapshot.
- The user says "share", "send them", "give me a link", "publish this", or asks for something viewable.
- The user asks what was shared before, wants an old page back, or wants to search past work.

Never use the Artifact tool or any third-party host for static pages meant for others. Exception: work
people keep editing together or that shows live data (Sheets, Docs, Slides, Data, Design, Whiteboards) uses a
Claude Artifact type, not this skill, until the user asks to move it here. The same rule is in `RULE.md`,
which `install.sh` writes into the global `~/.claude/CLAUDE.md` between markers.

## Build a page

Pages are copies of `template.html`. It carries the kit: the house style (dark by default, light toggle) and a
small script for the table of contents, sorting, filters, tabs, code, diagrams, math and footnotes. You write
content, not CSS.

1. `./share new <path>.html` copies the template. Change only: `<title>` (the page's name in history), the
   `.bar` title and meta (source such as `repo@sha`, date), everything inside `<main>`, the footer date.
   Keep the kit style block (`id="kit"`) and kit script block (`id="kit-js"`) byte-for-byte. The page style
   block (`id="page"`) is for layout only: grid columns, widths. Never a color, font, border, button or card.
2. Read `gallery.html`: every component rendered, with markup to copy. Then open the closest whole page:

   | The page is | Start from |
   | --- | --- |
   | numbers, results, A/B or judge comparisons | `examples/report.html` |
   | a code review, a bug and its fix | `examples/review.html` |
   | a plan, options, a decision to make | `examples/plan.html` |
   | how something works, architecture, lifecycle | `examples/explainer.html` |

3. Lay it out:
   - Conclusion first: the `h1` states the finding, not the topic. Then one `.callout` with the answer, then `.kpis`.
     When a mechanism or a ranking carries the answer, put one picture that sums it up on the first screen
     (`figure.replay`, `.hbars`, `figure.dia`). After that one `section.sec` per question, each with `id` and `data-toc`
     (the left rail builds itself).
   - Each `h2` states its section's point ("缓存命中率 94%，未命中多在冷启动"), not a label ("缓存"); `small` holds the scope.
   - `.eyebrow` is optional: use it only for a real source (run id, repo path), never as decoration.
   - It must read at 400px wide with no sideways page scroll: wide tables in `.tbl`, wide drawings in `figure.dia` or `.fr`.
   - Pick the component by the shape of the information:

     | Shape | Component |
     | --- | --- |
     | items compared on several columns | `.tbl` table, `th[data-sort]`, `td.num`, filters `.chips[data-filter]` |
     | ranked numbers; a ceiling or baseline | `.hbars` with `i[data-n]`; `data-ref` line, `.base` row |
     | a difference with a confidence interval | `.ci` (table rows or inside a `.kpi`) |
     | a matrix of scores | `td.div` (good/bad around a midpoint), `td.heat`, `td.na` for no data |
     | A vs B pairs | `.split`, `.vd`, `.dots`, `.media` for video |
     | a procedure / a history | `ol.steps` / `ol.timeline` |
     | status of checks / rules to follow | `ul.checks` / `ul.rules` (要 / 不要) |
     | options to choose from | `.options` with `.rec` on the one you suggest |
     | metadata, settings | `dl.kv` |
     | real code / a change | `figure.code` with `data-ln` `data-hl` / `pre.diff` |
     | flow, sequence, state, data model, schedule | `figure.dia` + `pre.mermaid` |
     | events in order: a request path, a state machine, a retry loop | `figure.replay` (hand-drawn SVG + step captions + Play) |
     | a formula / where a fact comes from | `.math` / `.cite[data-src]` or `.src` |

   - Colors have fixed meanings: `.a/.b/.t` only for the two arms of a pair and a tie; `.g1–.g4` for neutral
     groups (data splits, cohorts, series); `ok/warn/err` for status; accent (`.hot`) for the one thing to look at.
   - Fold long material (raw quotes, logs, full tables) into `details.fold`. Put quotes, foreign-language data
     and logs in `<q>` or under `data-ste="off"`, so the writing check skips them.
   - Do not invent numbers. Label illustrative data 示例数据. Give every number a source.
   - Replay (`figure.replay`, gallery 回放图): use it when the order is the point. Mermaid output cannot be stepped.
     Draw the SVG by hand with a `viewBox`; color only through the kit classes (`.nd .ed .tok .co .at .vals`), no `fill`.
     4–12 steps, one event each, something visibly changes each step; the caption says what happened and why.
     It opens on the last step (the whole picture) and prints that way. Copy the gallery example and edit coordinates.
   - Mermaid: escape `<` and `>` in the source. No back edges across subgraphs (use a dashed `-.->` to a node
     outside it, or say it in the caption). At most 12 nodes per diagram; ER at most 6 relations, short labels.
   - Write in the user's language. One fact per sentence: at most 45 汉字 or 25 English words (steps 35 / 20),
     at most 6 sentences per paragraph, no filler (进行优化 → 优化, 赋能, 闭环, 综上所述, utilize → use).
4. `./share check <page.html>` prints `L<line> [rule] message | text`. Fix the warnings and check again, at most
   two rounds; then keep the page and tell the user what is left. It warns, it never blocks.
5. Open the file in a browser to look at it. `file://` works; fonts, mermaid, highlight.js and KaTeX load from
   jsdelivr only when the page uses them, and offline the page shows their source text.

HTML the user hands you, or a page that must not use the kit, is published as it is; ignore the kit warnings.

## Publish

1. `./share publish <page.html> [title]` runs the check (warnings on stderr), swaps the draft footer
   (`本地草稿 · 未发布`) for the published one with today's date, and uploads. The title defaults to `<title>`.
2. Reply with the printed `https://share.outman.cc/share/<id>` link. Say it expires 90 days after publishing.
   Ids are content hashes: the same bytes give the same link.

Auth is the user's GitHub login: the CLI sends `gh auth token`, and the worker only accepts tokens of its
`SHARE_OWNER`. "not logged in to GitHub" means run `gh auth login`. A failed upload prints
`publish failed: <reason>`: `unauthorized: not owner` means the gh account is not the owner named in
`share/wrangler.toml`; `empty or >4MB` means the page is too large. There is no key to configure on the machine.

## History

| Command | Does |
| --- | --- |
| `./share list [pattern]` | Everything, newest first: date · id · title · `live`/`archive`. Pattern filters title, id or date (`2026-08`). |
| `./share get <id> [out]` | Download by id. Live first, then archive. Re-share an old page with `publish` afterwards. |
| `./share grep <pattern>` | Full-text search inside archived pages. |
| `./share sync` | Clone/pull the archive to `~/.cache/outman/share-archive`. The others call it when needed. |

Where things are: live pages (≤90 days) on share.outman.cc; older ones in the private repo
`lincleejun/share-archive` as `YYYY-MM/<id>.html` + `index.jsonl` (moved weekly after 30 days,
pruned from the tree after 90, still in git history: `git -C ~/.cache/outman/share-archive log --all -- '*<id>*'`).
Archive commands need `gh` logged in as the repo owner.
