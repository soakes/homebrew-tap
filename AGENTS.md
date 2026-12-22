# Repository Guidelines

This is soakes' Homebrew tap (`soakes/tap`). Each tool has one formula in
`Formula/<tool>.rb`.

## Formulae

- Each tool's Publish Homebrew Formula workflow writes its whole formula here on
  stable tags, as `soakes-automation[bot]`, with a token from the
  soakes-automation GitHub App that only reaches this repository. That's why the
  App is installed here. ansible-tools commits through GitHub's
  `createCommitOnBranch` (its `github-commit.sh`), so GitHub signs it; zquota and
  drydock still push with git until their workflows get the same change. Each
  rebases and retries when another tool's formula landed first. Release
  candidates never update a formula.
- Change a formula in its tool's repository: zquota writes it in
  `.github/workflows/publish-homebrew-formula.yml`, drydock renders it with
  `scripts/release/render-formula.sh`, and ansible-tools with
  `scripts/release/render_formula.py`. This tap's copy is overwritten on each
  stable release.
- When a formula joins the tap, add its row to the README's formula table (the
  description matches the formula's `desc`), and add the tool to `TOOLS` in the
  banner generator with its mark copied from that tool's own banner, plus a keg
  for it in `KEG_XS`.
- Nobody commits as `soakes-automation[bot]` by hand.
- This repository has no workflows.

## Banner and social card

- `.github/scripts/build_readme_hero.py` writes
  `assets/homebrew-tap-readme-hero.svg` and `assets/homebrew-tap-social-card.png`.
  The scene is a keg cellar: a keg for each tool, piped to one tap that pours a
  glass as each install command is typed. Change the script, not the generated
  files, and rebuild with `uv run .github/scripts/build_readme_hero.py` (it
  needs `uv` and Chrome or Chromium; set `CHROME` if it isn't found). A rebuild
  with unchanged copy is byte-identical.
- If the headline's words change, measure them again with
  `uv run .github/scripts/measure_headline.py 44 800 -1.3 "<text>"` and update
  `ADVANCE`.
- GitHub has no API for the social preview, so the owner uploads the card under
  Settings, General, Social preview.

## README

The README is for people installing the tools: what the tap is, how to install
(with the `brew trust` note), try, upgrade and remove, the formula table, where
to report problems, and the licence. Keep maintenance and release steps here,
not in the README.

## Commits

Conventional Commit subjects (`docs:`, `chore:` and so on) with a short body.
