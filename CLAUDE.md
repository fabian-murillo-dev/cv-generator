# CV Generator

Multi-version CV system that generates role-specific resumes from a single base CV.

**This is a standalone, portable project.** It can be compressed and sent to others. Never save preferences, memory, or context outside this folder — all configuration and instructions must live inside the project directory.

## On Conversation Start

When a new conversation begins in this project, first ask the user:
1. **Who is this CV for?** (person's name -- this determines the folder under `CVs/`)

Then check if the person's folder exists under `CVs/`:

- **Exact match** (folder exists with that name): Treat as an existing person.
- **Fuzzy match** (a folder exists with a similar name, e.g. user says "Diego" and `CVs/DiegoMurillo/` exists): Ask the user to confirm whether that's the same person before proceeding. If yes, treat as existing. If no, treat as new.
- **No match** (no folder matches): Treat as a new person.

Then follow the appropriate path:

- **New person**:
  1. Ask the user to provide the base CV content (paste it or point to a file).
  2. Create `CVs/<PersonName>/` with `roles/` and `output/` subdirectories. Save the base CV as `CVs/<PersonName>/cv_base.md`.
  3. Ask which color palette they want (see "PDF Design & Palettes") and save it as `CVs/<PersonName>/style.yaml`.
  4. Then ask **what position they are applying to** (job title or paste a job description).
- **Existing person**:
  1. Read their `cv_base.md` and show a brief summary (name, current title, key skills) so the user can confirm it's the right person before proceeding.
  2. Then ask **what position they are applying to** (job title or paste a job description).

Once the base CV is in place and a position is provided:
- Generate a role `.yaml` config in `CVs/<PersonName>/roles/` based on the job position provided, including:
  - `match`: Your estimated match percentage between the candidate's profile and the job requirements (f.e. 50%)
  - `company`: Company name (extracted from the job posting)
  - `description`: A very short description of the position
  - `source`: Where the job posting was found (e.g., LinkedIn, Indeed, Craigslist, company website). Always ask the user. If the job description hints at a platform, confirm with the user rather than assuming.
  - `role`, `summary`, `include_tags`, `extra_skills`, `ats_keywords`: As described in "How It Works" below
  - `feedback`: General assessment of position fit
  - `strong_points`: List of candidate strengths relative to the position — each entry should explain WHY it's a strength and how it maps to a specific job requirement
  - `weak_points`: List of gaps or weaknesses relative to the position — each entry should note the severity (critical vs nice-to-have) and whether it's addressable
  - `review_notes`: Actionable suggestions for improving the application
  - `requirements_analysis`: List of key job requirements with match status. Each entry is a dict with `requirement` (what the job asks for), `status` ("met", "partial", or "unmet"), and `detail` (how the candidate does or doesn't meet it)
  - `overall_recommendation`: One-line recommendation — "Apply", "Apply with reservations", or "Consider skipping", with a brief reason
  - `deal_breakers`: List of critical gaps that could prevent getting the role (omit if none)
- Run `generate_cv.py --cv-dir CVs/<PersonName> <role_name>` to produce the tailored CV (this also adds an entry to `positions.md`).
- Run `export_pdf.py --cv-dir CVs/<PersonName> <role_name>` to produce the PDF.
- **Display the full detailed feedback directly in the chat response** using this format:
  - Match % with strength indicator and overall recommendation
  - Deal breakers (if any) — prominently displayed
  - Requirements analysis as a markdown table (Status | Requirement | Detail)
  - Strong points with explanation of why each maps to the JD
  - Weak points with severity labels (CRITICAL / MODERATE / MINOR)
  - Numbered action items
  - Generated file paths at the end
  - Do NOT summarize with a brief "Key takeaway" — show the full detail
- If the user decides not to apply (at any point), run `generate_cv.py --cv-dir CVs/<PersonName> --discard <role_name>` to mark the row as discarded. Don't delete the role config, output folder or tracker row unless asked.
- After the feedback, **offer a cover letter** for the same position (one line, e.g. "Want me to write a cover letter for this role?"). If the user accepts, follow "Cover Letters" below.

## Project Structure

```
generate_cv.py          # Reads base CV + role config, outputs tailored .md
export_pdf.py           # Converts output .md files (CVs and cover letters) to styled PDFs
CVs/                    # One folder per person
  ├── Sample/           # Example CV (tracked in git)
  │   ├── cv_base.md
  │   ├── positions.md
  │   ├── roles/
  │   └── output/
  └── <PersonName>/     # Real CVs (gitignored)
      ├── cv_base.md    # Person's master CV with tagged sections
      ├── positions.md  # Auto-generated tracker for all applied positions
      ├── style.yaml    # PDF color palette (e.g. `palette: forest`)
      ├── roles/        # Generated .yaml configs (one per job position)
      └── output/       # One numbered folder per application, in generation order
          └── <NNN>_<role_name>/   # e.g. 007_acme_full_stack/
              ├── cv_<role_name>.md / .pdf
              └── cover_<role_name>.md / .pdf   # optional cover letter
```

Each folder under `CVs/` is a self-contained CV project per person, with its own `cv_base.md`, `roles/`, and `output/`. Only `CVs/Sample/` is tracked in git -- all other person folders are gitignored.

Generated files are grouped per application in a numbered folder, `output/<NNN>_<role_name>/` (e.g. `007_acme_full_stack/`, same `<role_name>` as the role YAML), so the CV, cover letter and any other files for one application stay together and sort in the order they were generated. `generate_cv.py` assigns the next number when it creates an application; regenerating an existing role reuses its folder. Older layouts (flat `output/` files or unnumbered folders) are migrated automatically the next time either script runs: folders are numbered in `positions.md` row order and tracker links are updated.

## How It Works

1. `cv_base.md` contains the full CV. Skill groups and experience bullets are annotated with HTML comment tags like `<!-- tag:control_systems -->`.
2. When a job position is provided, a `.yaml` role config is generated in `roles/` containing:
   - `company`: Company name (used for position tracking)
   - `description`: Short description of the position (used for position tracking)
   - `match`: Estimated match percentage between the candidate and the position (f.e. 50%)
   - `source`: Where the job posting was found (e.g., LinkedIn, Indeed, company website)
   - `role`: Title to display on the CV
   - `summary`: Role-specific professional summary
   - `include_tags`: Which skill groups from the base to include
   - `extra_skills`: Additional skills not in the base (role-specific)
   - `ats_keywords`: Keywords embedded as an HTML comment for ATS parsing
   - `feedback`: General assessment of how well the candidate fits the position
   - `strong_points`: List of candidate strengths relative to the job requirements (with explanation of why and how it maps to the JD)
   - `weak_points`: List of gaps or weaknesses relative to the job requirements (with severity and whether addressable)
   - `review_notes`: Actionable suggestions for improving the application
   - `requirements_analysis`: Key job requirements mapped to candidate qualifications (each with `requirement`, `status`: met/partial/unmet, and `detail`)
   - `overall_recommendation`: One-line recommendation (Apply / Apply with reservations / Consider skipping)
   - `deal_breakers`: Critical gaps that could prevent getting the role (if any)
3. `generate_cv.py` assembles a tailored CV by filtering the base with the role config and adds an entry to `positions.md`.
4. `export_pdf.py` strips tag comments, renders to a clean PDF, and prints a feedback summary (match, strong/weak points, review notes) from the role config.

The `roles/` and `output/` folders start empty. Role configs are generated based on provided job positions, then used to produce tailored CVs.

## Usage

```bash
# Using the default CV directory (CVs/Sample)
python3 generate_cv.py --list
python3 generate_cv.py <role_name>
python3 export_pdf.py <role_name>
python3 export_pdf.py --all

# Using a custom CV directory
python3 generate_cv.py --cv-dir CVs/MyCV --list
python3 generate_cv.py --cv-dir CVs/MyCV <role_name>
python3 export_pdf.py --cv-dir CVs/MyCV <role_name>
python3 export_pdf.py --cv-dir CVs/MyCV --cover <role_name>   # cover letter
python3 generate_cv.py --cv-dir CVs/MyCV --discard <role_name> # mark as discarded in positions.md
```

## Adding a New CV

1. Create a new folder under `CVs/` (e.g. `CVs/MyCV/`)
2. Add your `cv_base.md` inside it
3. Generate role configs from job positions, then run the scripts

## Dependencies

```bash
pip install pyyaml fpdf2
```

## Available Tags in cv_base.md

Tags are fully custom per person -- each `cv_base.md` defines its own set. Read the person's `cv_base.md` to discover their available tags before generating a role config.

The `CVs/Sample/cv_base.md` uses these tags as an example:
- `instrumentation` -- process instrumentation design, P&IDs, instrument index, loop diagrams, hook-ups
- `control_systems` -- DCS, PLC, SCADA, SIS, HMI
- `calibration` -- calibration, HART/Fieldbus, smart transmitters
- `project_management` -- project execution, vendor evaluation, FAT/SAT, commissioning, documentation
- `software` -- SPI/INtools, AutoCAD, MATLAB, SAP PM
- `safety_compliance` -- functional safety, HAZOP, LOPA, SIL, IEC 61511

## PDF Design & Palettes

`export_pdf.py` renders every CV with the same layout: job/degree title in bold with dates right-aligned, company in the accent color with location in grey, core skills in two balanced columns, and section/job headings kept together with their first lines (never orphaned at the bottom of a page).

Colors come from a per-person palette set in `CVs/<PersonName>/style.yaml`:

```yaml
palette: forest
```

Available palettes (defined in `PALETTES` in `export_pdf.py`):
- `classic` -- navy blue, neutral (default when there's no `style.yaml`)
- `executive` -- graphite + deep navy, formal/conservative industries
- `forest` -- deep forest green, environmental/climate/outdoors
- `ocean` -- deep teal, fresh/modern/tech
- `tech` -- slate + electric indigo, software/startups/developer roles
- `burgundy` -- wine red, confident; finance/legal/hospitality
- `terracotta` -- burnt orange, warm/youthful/creative

The PDF uses core Helvetica, which only supports Latin-1: avoid em/en dashes (—, –), curly quotes and bullets (•) in `cv_base.md` and role configs. Use `-` and straight quotes instead (accented letters like á, é, ñ are fine).

## Cover Letters

Cover letters are optional and written by Claude, one per role, only when the user asks for one or accepts the offer.

1. Write the letter to `cover_<role_name>.md` inside the application's existing folder, `CVs/<PersonName>/output/<NNN>_<role_name>/` (created by `generate_cv.py`, next to the CV).
2. Run `export_pdf.py --cv-dir CVs/<PersonName> --cover <role_name>`. This renders the letter with the CV's header and palette, adds today's date and a `Re: <role> - <company>` line, writes `cover_<role_name>.pdf` in the same folder and links it in the **Cover** column of `positions.md`.
3. Show the letter text in the chat (so the user can paste it into a form) plus the file paths.

**File format:** only the letter itself, from the salutation to the signature name. One paragraph per line, blank line between paragraphs. No header, date, subject line or contact block (the PDF adds them). No Markdown headings or bullets.

**Writing guidelines:**
- Write in the language of the job posting (usually the same language as the CV).
- One page: about 250-400 words, 4-6 paragraphs.
- Address the company by name (e.g. "Dear Workstream Hiring Team,"); use a named person only if the posting gives one.
- Opening: the position, years of experience, and one specific, genuine reason this company or mission fits. No generic flattery.
- Body: 2-3 paragraphs that map the candidate's strongest, most relevant experience to the posting's top requirements (use the role YAML's `strong_points` and `requirements_analysis`). Name concrete systems, stacks and employers.
- Gaps: never claim skills or results that aren't in `cv_base.md`. Don't invent metrics, clients or scale. For a notable gap, either show adjacent experience honestly or, if it's an explicit requirement (e.g. a certification), state it plainly and say how it will be closed.
- Mention practical fit when the posting asks about it (location, hybrid schedule), but leave out work-permit or immigration details unless the user asks.
- Close with a short call to action and "Sincerely," followed by the person's full name.
- Same Latin-1 rule as the CV: plain `-` and straight quotes.

## Position Tracking

Each person's folder contains a `positions.md` file that tracks all generated CVs. It is auto-created and appended by `generate_cv.py`. Columns:
- **Date** -- when the CV was generated
- **Company** -- from the `company` field in the role YAML
- **Position** -- from the `role` field in the role YAML
- **Description** -- from the `description` field in the role YAML
- **Source** -- where the job posting was found (from the `source` field in the role YAML)
- **CV Sent / Replied / Interview** -- checkboxes, updated manually (`[ ]` → `[x]`)
- **Discarded** -- checkbox for applications the user decided not to pursue. Files and the row are kept as a record.
- **CV** -- link to the generated PDF
- **Cover** -- link to the cover letter PDF (`—` until one is exported with `--cover`)
- **Match** -- from the `match` field in the role YAML
