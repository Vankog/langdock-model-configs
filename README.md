# langdock-model-configs

[![Code license: GPL-3.0-or-later](https://img.shields.io/badge/code-GPL--3.0--or--later-blue)](LICENSE)
[![Documentation license: CC BY-SA 4.0](https://img.shields.io/badge/docs-CC%20BY--SA%204.0-lightgrey)](LICENSES/CC-BY-SA-4.0.txt)

A command-line tool for Langdock model configurations in VS Code. This first
version can create a keyless VS Code Provider Group from a saved Langdock
Model Catalog. This offline first-run path reads only the supplied file and
creates `chatLanguageModels.json` in an existing profile directory. It does
not fetch a catalog or verify authenticated model access.

## Set up from source

1. Get a clone of [the repository](https://github.com/Vankog/langdock-model-configs)
   or choose **Code → Download ZIP** and extract it. Find the directory
   containing `pyproject.toml` and `uv.lock`.

2. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) for
   Windows, macOS or Linux. The commands below were verified with uv 0.13.13.
   The project requires Python 3.15 or newer. uv can download a compatible
   interpreter when one is not already available.

3. From **any directory**, run the command below. Replace `SOURCE` (inside
   the quotes) with the absolute path to the directory you found in step 1.

   ```text
   uv sync --locked --no-dev --project "SOURCE"
   ```

First setup may need internet access to obtain Python or build dependencies.
`--locked` checks that the committed lock matches the project and refuses to
update it. `--no-dev` leaves out contributor tools such as pytest. You do not
need Git for the ZIP, a hook, a Langdock account or a VS Code installation.

## Run and verify

```text
uv run --offline --frozen --no-dev --project "SOURCE" langdock-model-configs --help
uv run --offline --frozen --no-dev --project "SOURCE" langdock-model-configs --version
```

Help describes the command and its options. The version line for this source
is `langdock-model-configs 0.1.0`, read from the installed package metadata.
Neither command needs network access or Git history after setup.

To create a Provider Group from a saved catalog, replace `CATALOG_FILE` and
`EXISTING_PROFILE_DIRECTORY` with absolute paths. The selected profile
directory must already exist and must not already contain
`chatLanguageModels.json`:

```text
uv run `
  --offline --frozen --no-dev --project "SOURCE" `
  langdock-model-configs sync `
  --catalog-file "CATALOG_FILE" `
  --profile-dir "EXISTING_PROFILE_DIRECTORY"
```

Add `--dry-run` to report the planned models and skipped-capability reasons
without writing a configuration or backup. The group is named `Langdock` by
default; use `--group-name` to choose another name and `--base-url` for a
different gateway base URL. The endpoint path
`/v1/copilot/chat/completions` is appended to that base URL.

This command reads only the specified saved catalog. It does not use a
Langdock credential, prompt for one or contact the gateway. The generated
Provider Group has no API key. To add one, open **Chat: Manage Language
Models**, right-click the new group and select **Update API Key**. Creating
configuration does not establish that the credential, account or model is
authorized for a conversation.

See the [glossary](GLOSSARY.md) for the project's language and the
[contributor guide](CONTRIBUTING.md) to develop or run tests.

## Licenses

Project code, including tests and build configuration, is licensed under the
[GNU General Public License, version 3](LICENSE), or (at your option) any
later version (`GPL-3.0-or-later`). It is distributed without any warranty.
The [GNU license text](https://www.gnu.org/licenses/gpl-3.0.txt) is reproduced
unchanged.

Original project documentation, including this README, the contributor and
agent guides, and the glossary, is licensed under [Creative Commons
Attribution-ShareAlike 4.0 International](LICENSES/CC-BY-SA-4.0.txt)
(`CC-BY-SA-4.0`; [official legal code](https://creativecommons.org/licenses/by-sa/4.0/legalcode)).
When sharing or adapting it, credit the langdock-model-configs contributors,
link the license, indicate changes and share adaptations under the same license.

These grants cover original project work, not third-party Model Catalog data,
model descriptions, trademarks, badges or license texts. Those retain their
respective rights and terms.
