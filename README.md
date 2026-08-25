# TNE30024 Portfolio Assessment Tools

A three-program Python toolkit that replaces the Excel portfolio spreadsheet.
All subject-specific numbers live in a single TOML file — the Python code
never needs to change when you reuse the tool for a different semester or
a different subject entirely.

---

## Files at a Glance

| File | Lines | Role |
|------|------:|------|
| `tne30024.toml` | — | **Rubric** — every number from the spreadsheet. Edit each semester. |
| `portfolio_lib.py` | 690 | **Shared library** — config loader, calculator, Canvas API client |
| `staff_tool.py` | 415 | **Staff program** — download → calculate → export CSV → optional Canvas push |
| `student_tool.py` | 563 | **Student program** — download own grades + what-if GUI |
| `requirements.txt` | — | Python package dependencies |

---

## Installation

### 1 · Python version

Python **3.10 or later** is required.  
Python **3.11+** is recommended (includes `tomllib` in the standard library).

```bash
python --version    # should be 3.10+
```

### 2 · Install dependencies

```bash
pip install -r requirements.txt
```

On Linux, tkinter (used by the student GUI) may need a system package:

```bash
# Ubuntu / Debian
sudo apt install python3-tk

# Fedora / RHEL
sudo dnf install python3-tkinter
```

### 3 · Get a Canvas API Token

> **Canvas → Account (avatar, top-left) → Settings → + New Access Token**

- **Staff token**: use a teacher or TA account — needed to read all students
  and (optionally) write grades back.
- **Student token**: a personal student account — can only read own grades.

---

## Staff Program

### Basic usage

```bash
python staff_tool.py \
    --toml      tne30024.toml \
    --token     YOUR_CANVAS_TOKEN \
    --course-id 123456
```

This will:
1. Fetch all active student enrolments from Canvas
2. Bulk-download every submission in one paginated API call
3. Run the portfolio calculator for each student
4. Write two CSV files to the current directory

### All options

| Flag | Default | Description |
|------|---------|-------------|
| `--toml FILE` | `tne30024.toml` | Rubric TOML file |
| `--token TOKEN` | *(required)* | Canvas API token |
| `--course-id ID` | *(required)* | Canvas course ID (integer in the course URL) |
| `--output-dir DIR` | `.` (current dir) | Where to write the two CSVs |
| `--push` | off | Also POST calculated grades back to Canvas |
| `--dry-run` | off | With `--push`: calculate but **don't** write to Canvas |
| `--comments FILE` | off | CSV with extra per-student comments (`student_id, comment`) |
| `--log-level` | `INFO` | `DEBUG` \| `INFO` \| `WARNING` \| `ERROR` |

### Example — custom output directory + push

```bash
python staff_tool.py \
    --toml      tne30024.toml \
    --token     abc123 \
    --course-id 99999 \
    --output-dir ./week12_results \
    --push \
    --dry-run
```

### Output files

#### `results_YYYYMMDD_HHMMSS.csv`  ← matches the **Results** spreadsheet tab

| Column | Description |
|--------|-------------|
| Student Name | Sortable name from Canvas (Last, First) |
| Student ID | SIS User ID |
| Base | Base mark (50 / 60 / 70 / 80, or 0–45 for N) |
| Bonus | Bonus marks (0–15) |
| Total | Base + Bonus |
| Grade | N / P / C / D / HD |
| Freespin Used | Y if the freespin improved the result |
| Freespin Task | Which task was dropped by the freespin |
| Summary | e.g. `Oral 1-3(C) Oral 4-7(D) Test 1(HD) Test 2(D) Project(HD++) Pres(D)` |
| Comments | From optional `--comments` CSV |

#### `upload_YYYYMMDD_HHMMSS.csv`  ← matches the **To Canvas** tab

Canvas Gradebook Import format. Import via **Canvas → Grades → Import**.

```
Student,ID,SIS User ID,SIS Login ID,Section,Portfolio Base (685710),Portfolio Bonus (685711)
Ahangamage...,453502,104855851,104855851,,70,0
Alam...,389120,103810105,103810105,,80,0
```

### Terminal summary (printed after each run)

```
========================================================
  Portfolio Results — 25 Aug 2026 10:30
  Students: 87
========================================================
  HD     23  ███████████████████████
  D      31  ███████████████████████████████
  C      15  ███████████████
  P       9  █████████
  N       9  █████████
========================================================
```

---

## Student Program (GUI)

### Usage

```bash
python student_tool.py --toml tne30024.toml
```

Pre-fill the connection fields from the command line:

```bash
python student_tool.py \
    --toml      tne30024.toml \
    --token     YOUR_PERSONAL_TOKEN \
    --course-id 123456
```

### All options

| Flag | Default | Description |
|------|---------|-------------|
| `--toml FILE` | `tne30024.toml` | Rubric TOML file |
| `--token TOKEN` | *(empty)* | Pre-fills the token field in the GUI |
| `--course-id ID` | *(from TOML)* | Pre-fills the course ID field |
| `--url URL` | *(from TOML)* | Override Canvas URL |
| `--log-level` | `WARNING` | Verbosity |

### GUI tabs

**⬇ Fetch My Grades** — Enter your Canvas URL, Course ID, and API Token, then
click the button. The download runs in a background thread so the UI stays
responsive.

---

**📋 Current Grades tab**

A colour-coded table of every assessment showing:
- Your current Canvas score
- Portfolio grade label (X ✔ C D HD HD+ HD++)
- Whether this task was dropped by your freespin (⚡)

Grade colour key:

| Colour | Grade |
|--------|-------|
| 🔴 Red | X — not submitted |
| ⬜ White | ✔ — pass |
| 🟡 Yellow | C — Credit |
| 🟢 Green | D — Distinction |
| 🔵 Light blue | HD |
| 🔵 Mid blue | HD+ |
| 🔵 Dark blue | HD++ |

---

**🎲 What-If tab**

A dropdown for every assessment. Change any grade and the portfolio result
updates instantly. Use this to answer questions like:

- *"If I get HD++ on the project, will I achieve a D overall?"*
- *"What's the highest bonus I could still earn?"*
- *"Does doing Lab 7D actually help me?"*

The result line shows: `Base: 70   Bonus: 8   Total: 78   Grade: D (Freespin applied)`

---

**📊 Summary tab**

A plain-text side-by-side comparison:

```
========================================================
  TNE30024 Networking 1  —  2026-S1
  Student: Forster, Alexander  (104563012)
========================================================

  SCENARIO                   BASE   BONUS   TOTAL  GRADE
  ──────────────────────────────────────────────────────
  Current                      80      11      91     HD
  Best Possible (all max)      80      15      95     HD
  Min Pass (all ✔)             50       8      58      P
```

---

## Grade Scale

All internal scores use integers 0–6:

| Score | Label | Meaning |
|-------|-------|---------|
| 0 | **X** | Not submitted / failed task |
| 1 | **✔** | Pass-level completion |
| 2 | **C** | Credit |
| 3 | **D** | Distinction |
| 4 | **HD** | High Distinction |
| 5 | **HD+** | High Distinction + |
| 6 | **HD++** | High Distinction ++ |

---

## How the Calculator Works

### 1 · Per-task Base Eligibility

Each task maps its grade score to an **eligibility level** (0–4):

| Level | Meaning |
|-------|---------|
| 0 | Fail — blocks all pass grades |
| 1 | P eligible (50) |
| 2 | C eligible (60) |
| 3 | D eligible (70) |
| 4 | HD eligible (80) |

Example — Lab 5C:
```
base_eligibility = [1, 4, 4, 4, 4, 4, 4]
# Score 0 (X)  → eligibility 1  (can still pass without doing it)
# Score 1 (✔)  → eligibility 4  (HD eligible)
```

Example — Test 1 (graded 0–6):
```
base_eligibility = [0, 1, 2, 3, 4, 4, 4]
# Score 0 → fail    Score 1 → P    Score 2 → C
# Score 3 → D       Score 4+ → HD
```

The **effective base eligibility** is the minimum across all tasks.

### 2 · Freespin

One worst task from the **freespin-eligible pool** (labs, orals, tests) is
dropped. **Project and Presentation cannot be freespun.**

```
freespin_base = MIN( SMALL(labs+orals+tests, 2),  MIN(project, presentation) )
```

If any task has eligibility = 0, the freespin base is also 0 (fail always wins).

### 3 · Base Mark

| Eligibility | Mark | Grade |
|-------------|------|-------|
| 0 | Computed from `fail_points` (0–45) | N |
| 1 | 50 | P |
| 2 | 60 | C |
| 3 | 70 | D |
| 4 | 80 | HD |

**Fail mark**: each task contributes `fail_points[score]` points.
All tasks completed at ✔ level totals 50 points → maps to the highest fail
band (45N). This gives failing students a meaningful score reflecting effort.

### 4 · Bonus Marks (0–15)

Bonus points are calculated from the band that matches the student's base grade.
The formula (exact match of the Excel spreadsheet):

```
if points > threshold:
    bonus = min(max_bonus, 10 + round(scaling × (points − threshold) / threshold))
else:
    bonus = max(0, round(scaling × points / threshold))
```

Where `scaling = 9` and thresholds are `P=23`, `C=20`, `D=10`.

For **HD base**: bonus = direct sum of `hd_bonus` values, clamped to 0–15
(no scaling formula applies at the HD level).

Negative values in bonus arrays are **freespin penalties** — a student who
needed the freespin to reach a grade band has reduced bonus at that level.

---

## Adapting the TOML for Another Subject

No Python files need to change. Copy the TOML:

```bash
cp tne30024.toml mysubject.toml
```

Then edit:
1. `[subject]` — name, code, term
2. `[canvas]` — base_url, course_id, assignment names for upload
3. `[grading]` — base marks, fail bands
4. `[bonus]` — scaling, max, thresholds
5. `[[assessments]]` — redefine all tasks

Run with:
```bash
python staff_tool.py --toml mysubject.toml --token TOKEN --course-id ID
python student_tool.py --toml mysubject.toml
```

### TOML assessment entry reference

```toml
[[assessments]]
name              = "test_1"            # internal key (stable, no spaces)
display           = "Test 1"            # shown in output and GUI
canvas_column     = "Test 1 - Portfolio Grade"  # Canvas assignment name (ID stripped)
graded            = true               # false = binary 0/1; true = 0-6 grade
in_summary        = true               # include in Results "Summary" column
freespin_eligible = true               # can this task be dropped by the freespin?

# 7-element arrays: index = grade score (0=X, 1=✔, 2=C, 3=D, 4=HD, 5=HD+, 6=HD++)
base_eligibility  = [0, 1, 2, 3, 4, 4, 4]
fail_points       = [0, 7, 10, 12, 15, 18, 18]
pass_bonus        = [0, 0, 4, 6, 9, 12, 12]
credit_bonus      = [0, -3, 0, 4, 8, 12, 12]   # negative = freespin penalty
distinction_bonus = [0, -5, -3, 0, 2, 4, 4]
hd_bonus          = [0, -6, -4, -2, 0, 4, 4]
```

### Reading bonus tables from a spreadsheet

Given this layout (from the "Bonus Lookup Tables" sheet):

```
            Default  1    2    3    4    5    6
Test 1 (P)    0           4    6    9   12
```

Rules: `Default` → score 0; blank → 0; fill forward for unlisted scores.

→ `pass_bonus = [0, 0, 4, 6, 9, 12, 12]`

---

## Finding Your Canvas Course ID

The course ID is the number in the Canvas URL when you are on the course page:

```
https://swinburne.instructure.com/courses/123456
                                            ^^^^^^
                                         course_id = 123456
```
