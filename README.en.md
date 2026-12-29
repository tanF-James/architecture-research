# Case Atlas · A workspace for architectural precedent research

**[简体中文](README.md)　·　[English](README.en.md)　·　[日本語](README.ja.md)**

**Organize evidence by project. Find it again by design question.** Case Atlas (筑迹) keeps photographs, drawings, sources, reading notes and reports together on your computer. Start a new commission with the evidence you already collected.

[Quick start](#quick-start) · [Features](#features) · [Connect Codex](#connect-codex) · [Architecture](#architecture) · [Contribute](#contribute) · [Detailed guide in Chinese](GUIDE.zh-CN.md)

**[Download for Windows x64 · 1.2.0](https://github.com/tanF-James/architecture-research/releases/download/v1.2.0/CaseAtlas-Setup-1.2.0-x64.exe)**　·　[SHA-256](https://github.com/tanF-James/architecture-research/releases/download/v1.2.0/CaseAtlas-Setup-1.2.0-x64.sha256)　·　[Release notes](https://github.com/tanF-James/architecture-research/releases/tag/v1.2.0)　·　[MIT](LICENSE)

![Offline library with architectural photographs, the second-floor plan of Robie House and a window detail, each linked to its study](docs/images/local.png)

*1. The local library. Each thumbnail links back to the project and question that prompted someone to save it. [Image credits](studio/samples/sources.json)*

## Why we built Case Atlas

A project folder works well when you remember a filename. Months later, you may remember only a question. Which entrance felt generous even though its forecourt was small? Was it the changing level, the view through the doorway, or the way the lobby opened up? A folder full of images rarely preserves that reasoning.

Consider a waterfront museum. You want visitors to see the entrance from the plaza but discover the full view of the water only after they enter. A study of a hotel drop-off and lobby may hold the best clue. Searching only for museums would miss it.

| Keep with the project | What to record | How to reuse it |
| --- | --- | --- |
| Design question | Where does the sense of openness begin? | Search by spatial relationship without knowing the former project name |
| Evidence and interpretation | The published route descends, crosses a foyer, then rises. The sightline still needs a section | Return to the drawing and distinguish a reported fact from a hypothesis |
| Open question | Could that sequence accommodate a school group waiting for screening? | Reference the hotel study from the museum and test the new constraint |

The goal is to reuse more of the work that goes into reading a precedent. The walkthrough demonstrates the workflow. Long-term reuse rates have yet to be measured.

## How it compares

The comparison follows tasks an architect might perform during a study. Links describe each product in its own terms. The table makes no assumptions about untested features or subscription tiers.

| Task | A useful tool and its strengths | Where Case Atlas helps |
| --- | --- | --- |
| Find comparable buildings | [ArchEyes Precedent Finder](https://archeyes.com/precedent-finder/) filters by program, structure and site, with side-by-side comparisons | Keep the question, selection criteria and history of successive shortlists together |
| Check a drawing | [Roark](https://roark.archi/plans/libraries) connects a drawing to photographs, authorship and sources | Record a sheet number, reading status and uncertainties, then retrieve those notes from another project |
| Organize a visual collection | [Eagle](https://en.eagle.cool/blog/post/folders-or-tags) uses folders and tags to browse and search assets | Drop drawings into a folder tied to a project, topic, accepted case and drawing type |
| Follow changes online | [Inoreader](https://www.inoreader.com/help/pro/web-feeds/should-i-use-web-feeds-or-track-changes) tracks new links and changes to a page area | Review new leads separately from changes to an existing source and decide whether a finding needs revision |

The distinguishing workflow is the handoff between projects. Start with a museum question, check a hotel source, and file the resulting comparison in the museum project while retaining both source links.

## Quick start

### 1. Open the demo library

#### Install on Windows

The Windows installer includes Python. Before upgrading, check the data location in Local files, stop the local service and back up the folder. The installer is unsigned.

- **Personal projects**　Open **筑迹** on the desktop. The workspace opens in your browser. A new library starts offline.
- **Follow the walkthrough**　Open **筑迹 · 示例库** in the Start menu. Choose 滨水博物馆 → 前广场与入馆, then Search research → Hotel forecourt to museum. Continue at step 2 below. The demo saves changes separately from your projects.
- **Interface language**　Select English, Japanese or Simplified Chinese below the logo. The browser remembers your choice. Original records and export templates retain their language.

![Language selector and Search research in the three versions of the sidebar](docs/images/languages.png)

#### Run from source

Use Python 3.11 or later and a modern browser. The workspace runs on the Python standard library. No model account, package installation or frontend build is needed. On Windows, extract the source and double-click [studio-demo.cmd](studio-demo.cmd), or run the following commands with Git installed.

```powershell
git clone https://github.com/tanF-James/architecture-research.git
cd architecture-research
python -X utf8 -B -m studio --demo
```

| Purpose | Command | Default address | Data directory |
| --- | --- | --- | --- |
| Try the hospital, hotel and museum studies | `python -X utf8 -B -m studio --demo` | [Demo](http://127.0.0.1:8786/) | `.state/showcase/` |
| Start your own projects | `python -X utf8 -B -m studio` or [studio.cmd](studio.cmd) | [Personal](http://127.0.0.1:8784/) | `.state/studio/` |

These addresses and paths apply to the source version. The walkthrough includes the Chinese labels shown in the screenshots. Choose Go offline in Local files (本地资料), then open Projects & topics (项目与课题) and select Add offline examples (添加离线示例). This adds six fictional briefs and the eight sourced images in Figure 1. All screenshots use an isolated demo library.

![Project list filtered by building type with the waterfront museum expanded to reveal its entrance study](docs/images/projects.png)

*2. Expand the waterfront museum (示例 · 滨水博物馆) and select Entrance plaza and arrival (前广场与入馆).*

### 2. Choose the destination before searching

Check that the museum topic appears in the top bar. Open Search research (问研究库), keep All projects (所有项目) selected and click Hotel forecourt to museum (从酒店前庭到博物馆). Alternatively, paste the following Chinese question and choose Search (查找旧研究).

> 博物馆前广场怎样获得开阔感？之前酒店前庭与前厅是如何衔接的？

This asks how to make the museum plaza feel spacious and how a previous hotel connected its forecourt and foyer. Use the Chinese text to reproduce the example with the local vocabulary.

![Two topics matched. The first result highlights a circulation note from the lakeside hotel and links to its source](docs/images/recall.png)

*3. The demo returns two topics. Locate evidence (定位资料) opens the supporting material. View record (查看原档案) takes you to the original case.*

The [Tangshan hotel account](https://www.archiposition.com/items/700ccd79e0) describes a descent through the forecourt, a circular foyer and a climb to the lobby. The [museum and park account](https://www.archiposition.com/items/20240809112237) describes a partially underground entrance and a separate outdoor route. Try sketching a visible museum door with a delayed view of the water. Test queues in plan and sightlines in section before adopting it.

### 3. Compare two cases

Choose Generate output (生成成果) and Case comparison (案例对比). Check the hotel and museum records, select the Word option naming the museum, and click Save to project (保存到项目). The label 仅文字 means there are no local images to embed. Registered external drawings can still appear in the link index.

![Output dialog with both cases checked, case comparison selected and the museum named as the destination](docs/images/selection.png)

*4. Check the green destination hint before saving. One output may include up to 12 accepted cases.*

### 4. Find the original report

Saving opens Project outputs (项目成果). To return later, select any topic in the museum project and open the same sidebar entry. Follow Research sources (研究来源) back to each record. On Windows, Open containing folder (打开所在文件夹) reveals the original file. Copy path (复制路径) and Download Word (下载 Word) are also available.

![Project outputs showing a report summary, links to both source projects, local path and file controls](docs/images/reports.png)

*5. This example has a custom title. Browser-generated reports use their template title by default. The drive and identifiers vary by installation.*

> **Where the report lives.** Saved Word files are under `<data directory>/研究成果/<project name>【project ID】/`. Repeat saves create separate files. If you chose a download-only option, look in the destination chosen by your browser.

## Features

### Project organization and repeatable selection

- **Projects and topics.** Use categories such as public buildings, housing, offices or industry. A hospital can host separate studies of ambulance arrival, waiting courtyards and staff circulation. Each topic keeps its question, notes, sources and accepted cases.
- **Selection rounds.** Under Discover cases (发现案例), start a new batch (新建批次) for the next review. Revisit a previous shortlist, defer a decision or accept a case directly. Restore dismissed candidates from 已移除. All rounds use the same topic library.
- **Architectural sources.** Search the local index and accessible public pages from [ArchDaily](https://www.archdaily.com/), [gooood](https://www.gooood.cn/) and [Archiposition](https://www.archiposition.com/). Filter by photographs, plans, sections and site plans. Coverage varies with network access, publisher restrictions and optional Brave Search. Check the drawing against its original caption.

### Reading drawings offline

In Local files (本地资料), open the Robie House second-floor plan. Zoom in on the stair, fireplace and living room. Record what the plan shows and what a section would need to confirm. Search a phrase from your note to find the drawing again.

![Robie House second-floor plan with source, reading status and a field for observations](docs/images/plan.png)

*6. A sheet from the Historic American Buildings Survey (HABS). Use the preview for orientation and check the original scale before measuring.*

| Method | Use it for | Behavior |
| --- | --- | --- |
| Add case (添加案例) or Add material (补充资料) | A few images | Select, paste or drop JPG, PNG or WebP. Adjust title and type per file. Up to 20 images per batch, 20 MB each, 60 MB total |
| Folder sync (文件夹同步) | Repeated imports from a file manager | Enable the drop folder, then follow project / topic / accepted case / image type. The service checks about every eight seconds and copies stable files after two scans. Removing the source keeps the library copy |
| Add file (添加文件) | Briefs, models or drawings | Up to 100 MB per file. Preview PDF, TXT and Markdown. Download other supported formats for their native applications |

Offline mode pauses network searches, source checks, remote previews and model requests by the workspace. Local notes, search, imports and output templates remain available. A remote link alone cannot supply an offline image. [Folder guide in Chinese](docs/folder-sync.md)

### Source history and outputs

While running online, the service can repeat a search weekly and check a registered static page daily. Successful checks compare the text with the preceding snapshot. A failed request preserves the last good copy. In Updates (更新动态), review the difference and accept a change or retain the previous interpretation. Drawing indexes are refreshed separately.

Compare (对比研究) displays up to six cases side by side. The output picker accepts 1–12 cases across topics for a study report, comparison or drawing atlas. Choose editable Word or a self-contained HTML page for offline reading and printing. Templates assemble recorded facts and notes. A researcher or Codex can supply additional analysis. [Output specification in Chinese](docs/deliverables.md)

## Connect Codex

The optional [research skill](.agents/skills/atlas-research/SKILL.md) describes how to verify evidence and select the correct destination. A local [Model Context Protocol (MCP) server](studio/bridge.py) exposes lookup and save tools.

With the Codex CLI installed and the demo service running, open another PowerShell at the repository root. Register once. For an existing connection, run the last line first to inspect it.

```powershell
$python = (Get-Command python).Source
$bridge = (Resolve-Path -LiteralPath studio/bridge.py).Path
codex mcp add case-atlas -- $python -X utf8 -B $bridge --port 8786 --allow-save
codex mcp get case-atlas --json
```

- Use `8784` for the personal library. Omit `--allow-save` for read-only access. The configured port determines the library, regardless of the browser tab in front.
- Start a new Codex conversation in this checkout. Try “Use `$atlas-research` to find one case with circulation notes from 滨水博物馆 and one from 湖滨宾馆. Show sources first and wait before saving.” Then ask “Compare the two cases and save a Word report to 滨水博物馆 / 前广场与入馆. Give me the report page and local path.”
- `atlas_lookup` returns topic IDs, case IDs or snippets. `atlas_save_report` creates a Word file in the target project and returns `view`, `location` and `link`. If the response is interrupted, check Project outputs before retrying. Remove the connection with `codex mcp remove case-atlas`.
- For new leads, see the [web research and scheduling guide](docs/codex-research.md). Users decide which candidates to admit. See the [connection and token measurements](docs/codex-connection.md) for experiment conditions. Both notes are in Chinese.

## Architecture

```mermaid
flowchart LR
    UI["Browser workspace"] -->|HTTP| S["Local Python service"]
    C["Codex and project skill"] -->|MCP stdio| B["bridge.py"]
    B -->|HTTP| S
    S --> R["Selection, retrieval and reports"]
    S --> W["Source checks and image imports"]
    R --> D[("Project and topic JSON, media and reports")]
    W --> D
    W --> H[("SQLite snapshots and differences")]
    S -.-> X["Optional publishers and model services"]
```

| Component | Entry points | Responsibility |
| --- | --- | --- |
| Interface and service | [static](studio/static/) · [__main__.py](studio/__main__.py) · [service.py](studio/service.py) | Plain HTML, CSS and JavaScript, a loopback server and coordinated writes |
| Discovery and monitoring | [discovery.py](studio/discovery.py) · [plates.py](studio/plates.py) · [monitor.py](monitor.py) | Search terms, caption parsing, attribution and periodic text checks |
| Retrieval | [memory.py](studio/memory.py) · [workbench.py](studio/workbench.py) | Local vocabulary, synonyms and phrase matching with links to records. Title-only hits need review |
| Files and publishing | [folder_sync.py](studio/folder_sync.py) · [portfolio.py](studio/portfolio.py) · [deliverables.py](studio/deliverables.py) | Import stable files, associate them with projects, generate Word or HTML |
| Optional models | [models.py](studio/models.py) | Configure local Ollama or OpenAI to suggest queries and summarize text evidence |

**Backup.** `designs.json` holds project and file registrations. Topic directories hold `project.json`, `images/` and SQLite history. Stop the service with Ctrl+C in the launching terminal and copy the entire data directory. Closing the browser leaves the service running. Keep registered filenames intact.

**Privacy.** Searches send queries to providers. External previews request images from publishers. Codex or a remote model may receive questions and retrieved excerpts. The workspace offline switch affects its own requests only. Review notes, image metadata and permissions before sharing outputs.

## Contribute

[Report an issue](https://github.com/tanF-James/architecture-research/issues) or open a pull request. A useful example is a query about lobby sightlines that returned a match on a hotel name alone.

1. Include the library type, OS, Python version, query, expected result and actual result. Reproduce the issue with fictional data. Remove client information, credentials and personal paths.
2. For retrieval changes, add both a relevant and an irrelevant example. For drawing classification, include a source, caption, expected type and redistributable fixture. For publishing, check the destination, older files and source projects.
3. Run these checks from the root. The UI tests use the built-in Node.js test runner. Update the affected screenshots and all three guides when changing the workflow.

```powershell
python -X utf8 -B -m unittest discover -s tests
node --test tests/test_inbox_ui.cjs tests/test_navigation.cjs
git diff --check
```

[Retrieval evaluation](docs/knowledge.md) · [Three research walkthroughs](docs/research/README.md) · [Original command-line guide](projects/README.md) (Chinese)

## References and credits

- [Architectural Research Skill](https://github.com/light24-arch/architectural-research-skill) informed question-led precedent selection, human review and extending earlier studies.
- [PM Skills](https://github.com/phuryn/pm-skills) and [Knowledge Work Plugins](https://github.com/anthropics/knowledge-work-plugins) informed the task-based comparison. These are methodological references and require no installation.
- [Hospital](docs/research/hospital.md), [hotel](docs/research/hotel.md) and [museum](docs/research/museum.md) notes link to publications and list open questions. The [sample manifest](studio/samples/sources.json) links each local image to its Wikimedia Commons record.

**Licensing.** The code is available under the [MIT License](LICENSE). Photographs, drawings and articles retain their individual rights statements. See the [image sources](studio/samples/sources.json). Keep personal research libraries, restricted drawings and credentials out of contributions.
