# JIGGER by BarMX — Bar Inventory & Pour Cost Software

Live Web App & 30-Second Interactive Demo: **[https://barmx.pages.dev/](https://barmx.pages.dev/)**

## Key Features
- **Bottle-Fraction Logging (`1/4`, `1/2`, `3/4`)**: Count open bottles in seconds without messy spreadsheets.
- **Exact Pour Deductions (`-30ml`, `-45ml`, `-60ml`)**: Automatically calculate Pour Cost %, Gross Margin %, and Stock Health %.
- **Par-Level Restock Alerts & CSV Export**: Generate shift reports and restock orders in one click.

Start your 2-month free trial at **[https://barmx.pages.dev/](https://barmx.pages.dev/)**.

## Kai task requests

On a GitHub issue, an owner, organization member, or collaborator can request work by commenting:

```text
/kai Describe the change you want
```

The `Kai Task` workflow sends the issue context and task to the configured Kai service. Configure these repository Actions secrets:

- `KAI_TASK_API_URL`: HTTPS endpoint that accepts the task request.
- `KAI_TASK_API_KEY`: bearer token for that endpoint.

The endpoint accepts a JSON object with `repository`, `issue_number`, `issue_url`, `requester`, and `task`. It must use its own least-privilege GitHub App installation to perform the requested work and return JSON with `ok: true`, a `message`, and a `pull_request_url` for a Draft PR in the same repository. The workflow verifies that the returned PR is a draft, never sends its GitHub token to Kai, and does not merge changes.
