<p align="center">
  <img src="assets/homebrew-tap-readme-hero.svg" width="960" alt="homebrew-tap - small tools, on tap. Homebrew formulae for my command-line tools, written by each stable release. Install with brew install.">
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-2EA043?style=flat-square" alt="License"></a>
  <a href="https://github.com/soakes/homebrew-tap"><img src="https://img.shields.io/badge/Homebrew-tap-FBB040?style=flat-square&logo=homebrew&logoColor=black" alt="Homebrew tap"></a>
  <a href="https://buymeacoffee.com/soakes"><img src="https://img.shields.io/badge/Buy%20Me%20a%20Coffee-support-FFDD00?style=flat-square&logo=buymeacoffee&logoColor=000000" alt="Buy Me a Coffee"></a>
</p>

---

My Homebrew tap: a formula for each of my small command-line tools, zquota, drydock and ansible-tools.

## Install

Install a formula by its full name, and Homebrew adds the tap as it goes:

```bash
brew install soakes/tap/zquota
```

Once the tap is there, you can install ansible-tools by its short name: `brew install ansible-tools`.

> Recent Homebrew won't install from a third-party tap until you trust it. If it refuses, run `brew trust soakes/tap` once and install again.

## Upgrade or remove

```bash
brew upgrade zquota
brew uninstall zquota
brew untap soakes/tap
```

drydock runs as a `brew services` job, so stop it with `brew services stop soakes/tap/drydock` before you uninstall it. `brew untap` takes away the tap and every formula in it, so only run it once you're done with all of them.

## Available formulae

| Formula | Description | Source |
|---|---|---|
| [`zquota`](Formula/zquota.rb) | Z.ai quota monitor with terminal and JSON output | [soakes/zquota](https://github.com/soakes/zquota) |
| [`drydock`](Formula/drydock.rb) | Prunes unused Docker images, build cache and volumes on a schedule | [soakes/drydock](https://github.com/soakes/drydock) |
| [`ansible-tools`](Formula/ansible-tools.rb) | View and set inline !vault values in Ansible YAML files | [soakes/ansible-tools](https://github.com/soakes/ansible-tools) |

## About this tap

The formulae follow each tool's stable releases, never its release candidates. If a tool misbehaves, open an issue in its own repository rather than here.

## License

Copyright © 2026 [Simon Oakes](https://github.com/soakes). Released under the [MIT License](LICENSE).

These are unofficial tools, not affiliated with, endorsed by or sponsored by Z.ai, Docker or Apple.
