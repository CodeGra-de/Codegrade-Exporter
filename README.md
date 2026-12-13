# CodeGrade Exporter

Download a [CodeGrade](https://www.codegrade.com) assignment to your computer: its settings,
description, rubric, AutoTest, fixtures and template files.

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

Pick your university, log in, then choose a course, an assignment and what to export. You can only
export what your CodeGrade account has access to.

Every list is searchable. Start typing a name, part of one, or its initials. Accents don't matter
and small typos are fine. Press Esc to clear the search, and again to go back a step.

| Option | |
| --- | --- |
| `-t`, `--tenant NAME` | University to log in to |
| `-u`, `--username NAME` | CodeGrade username |
| `-o`, `--output DIR` | Where to create the export folder. Defaults to the current directory |
| `--host URL` | CodeGrade instance. Defaults to `https://app.codegra.de` |

### Logging in with single sign-on

The exporter logs in with a CodeGrade username and password. If you normally go through your
university's login page or an LMS such as Canvas, you first have to
[set a CodeGrade password](https://help.codegrade.com/faq/setting-up-a-password-for-my-account).

Your university and username are remembered for next time. Your password is not.

## Output

```
codegrade-export-week-1-loops-1234/
├── assignment.json
├── description.md
├── rubric.json
├── autotest.json
├── fixtures/
└── template/
```

Parts the assignment doesn't have are skipped. Exporting the same assignment again overwrites the
files in its folder.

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
