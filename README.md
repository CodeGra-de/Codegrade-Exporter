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

This installs the newest code. For a fixed version, add a
[tag](https://github.com/Wayrion/Codegrade-Exporter/tags) to the end of the address, like `@v0.6.0`.

If your terminal can't find `codegrade-exporter` afterwards, run `uv tool update-shell` or
`pipx ensurepath` and open a new terminal.

To update, run `uv tool upgrade codegrade-exporter` or `pipx upgrade codegrade-exporter`. To remove
it, use `uninstall` instead of `upgrade`.

## Use

```sh
codegrade-exporter
```

1. Pick your university and log in.
2. Pick a course.
3. Pick an assignment, or "Whole course" at the top of the list to export all of them.
4. Choose what to export and press Enter.

In the first three steps you can search: type a name, part of one, or its initials. Accents don't
matter and small typos are fine. Tab completes the name. Esc clears the search, and pressing it again
goes back a step.

### What you can export

| Item | Saved as |
| --- | --- |
| Settings | `assignment.json`, with deadlines, limits and other options |
| Description | `description.md`, `.html` or `.pdf` |
| Rubric | `rubric.json` |
| AutoTest | `autotest.json`, with setup scripts, steps and weights |
| Fixtures | `fixtures/`, the files uploaded to the AutoTest |
| Template | `template/`, the starter files given to students |
| My submission | `submissions/`, the files you last handed in |
| Older attempts | `submissions/`, everything you handed in before that. Off by default |

Space turns an item on or off, and `a` turns all of them on or off. To get only the original
template, press `a`, move to Template, and press Space.

You can only export what your account has access to. Students often can't see the rubric, AutoTest or
fixtures. Submissions are always your own or your group's, never those of other students.

### Options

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

Your university, username and login method are remembered for next time, in
`~/.config/codegrade-exporter` or, on Windows, `%APPDATA%\codegrade-exporter`. Passwords and tokens
are never saved.

The exporter logs out when it closes. With a session token it doesn't, because that would also log
you out in the browser you copied it from.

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

Each submission has its own folder, named after when it was handed in and its id.

Items an assignment doesn't have are skipped. If one fails to download, the rest are still exported.
Exporting again overwrites the files in the folder.

Check an export before you share it. Fixtures and `autotest.json` can contain solutions and hidden
tests.

## Development

You need [uv](https://docs.astral.sh/uv/getting-started/installation/).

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
