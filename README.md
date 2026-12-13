# CodeGrade Exporter

Download [CodeGrade](https://www.codegrade.com) assignments to your computer, one at a time or a whole
course at once: settings, descriptions, rubrics, AutoTests, fixtures, template files and your own
submissions.

```
University  eind▏hoven University of Technology
› Eindhoven University of Technology

1/2519  ↑↓ move  tab complete  enter select  esc clear
```

## Install

You need Python 3.12 or newer. With [uv](https://docs.astral.sh/uv/getting-started/installation/):

```sh
uv tool install git+https://github.com/Wayrion/Codegrade-Exporter
```

Or with [pipx](https://pipx.pypa.io):

```sh
pipx install git+https://github.com/Wayrion/Codegrade-Exporter
```

## Use

```sh
codegrade-exporter
```

Pick your university, log in, then choose a course, an assignment and what to export. To export every
assignment in the course, choose "Whole course" at the top of the assignment list. You can only
export what your CodeGrade account has access to.

Every list is searchable. Start typing a name, part of one, or its initials. Accents don't matter
and small typos are fine. Press Esc to clear the search, and again to go back a step.

| Option | |
| --- | --- |
| `-t`, `--tenant NAME` | University to log in to |
| `-l`, `--login METHOD` | `browser`, `password` or `token` |
| `-u`, `--username NAME` | Username for logging in with a password |
| `-o`, `--output DIR` | Where to create the export folder. Defaults to the current directory |
| `--host URL` | CodeGrade instance. Defaults to `https://app.codegra.de` |

### Logging in

| Method | |
| --- | --- |
| Browser | Opens a browser window where you log in as you normally do, then continues in the terminal. Use this for single sign-on |
| Password | Asks for your CodeGrade username and password |
| Session token | Uses a token you copy from a browser where you are already logged in |

If you always open CodeGrade from Canvas, Brightspace or another LMS, choose Browser, go to your LMS
in the window that opens, and open any CodeGrade assignment there.

The browser method needs Chrome, Chromium, Edge, Brave or Vivaldi. It uses a temporary profile that
is deleted afterwards, so your own browser profile is never touched. If you only have Firefox or
Safari, use a session token. The exporter shows how to copy it.

Your university, username and login method are remembered for next time. Passwords and tokens are
not.

## Output

```
codegrade-export-week-1-loops-1234/
├── assignment.json
├── description.md
├── rubric.json
├── autotest.json
├── fixtures/
├── template/
└── submissions/
    └── 2026-03-09-1405-5678/
```

A whole course goes into one folder, `codegrade-export-<course>-<id>/`, with a folder like the one
above for each assignment.

Your latest submission is included by default. Select "Older attempts" to get the ones before it too.
Only your own submissions are exported, including those of your group.

Parts an assignment doesn't have are skipped. Exporting again overwrites the files in the
folder.

Check an export before you share it. Fixtures and `autotest.json` can contain solutions and hidden
tests.

## Development

```sh
git clone https://github.com/Wayrion/Codegrade-Exporter
cd Codegrade-Exporter
uv run codegrade-exporter
uv run pytest
uv run ruff check
```

This project is not affiliated with CodeGrade.

## License

[MIT](LICENSE)
