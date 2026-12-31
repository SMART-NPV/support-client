# SmartNPV support client

The Windows program SmartNPV's customers run to get remote support. It is [RustDesk](https://github.com/rustdesk/rustdesk) with our server, settings, name and icon. RustDesk is a product of Purslane Tech Pte. Ltd., which has no part in this one.

It only accepts connections, and only after the person at the computer approves each one. It isn't installed and has no password.

## How it stays up to date

There is no fork to merge. `Release` runs every night:

1. Finds the newest RustDesk release that has been out for 7 days.
2. Applies our changes to it (`overlay/apply.py`) and builds it, with the tool versions and the build steps from RustDesk's own workflow (`overlay/upstream.py`).
3. Signs it and publishes it as this repository's latest release, with its full source.

The program isn't installed, so a customer gets the latest version by downloading it:
`https://github.com/SMART-NPV/support-client/releases/latest/download/SmartNPV-Support.exe`

If a change no longer applies or the build fails, nothing is published and an issue is opened. The same run also checks our changes against the newest RustDesk release, so there is usually a week to fix them.

**A security fix that can't wait 7 days:** run `Release` by hand with the version.

## What we change

| Where | What |
|---|---|
| `config/client.json` | The server and the locked settings. The names are [RustDesk's](https://rustdesk.com/docs/en/self-host/client-configuration/advanced-settings/) |
| `config/server.pub` | The server's public key. Until it exists, only test builds are made |
| `branding/` | The icon |
| `overlay/apply.py` | Applies all of it to RustDesk's source, and turns off taking a server from the file's name |

## Signing

Azure Artifact Signing, with GitHub's OIDC token and no stored secret. It needs these repository variables: `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `SIGNING_ENDPOINT`, `SIGNING_ACCOUNT`, `SIGNING_PROFILE`. The federated credential's subject is `repo:SMART-NPV@25505925/support-client@1519325711:environment:signing` (GitHub puts the numeric ids in it, so a new repository with the same name can't sign), and its role is `Artifact Signing Certificate Profile Signer`.

Without them the workflow still builds, but publishes nothing.

## License

AGPL-3.0, like RustDesk (`LICENSE`).
