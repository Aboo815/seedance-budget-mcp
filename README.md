# Seedance Budget MCP

[中文](README.zh-CN.md)

Let Claude, Cursor or any MCP client price and generate Seedance videos without running past your budget.

| Tool | What it does | Paid |
| --- | --- | --- |
| `estimate_cost` | Prices Seedance 2.0, 2.5 and 2.6 clips | No, no key needed |
| `plan_shots` | Tells you whether 480p drafts really save money | No, no key needed |
| `start_video` | Submits one clip, only up to the amount you approved | Yes |
| `check_video` | Gets the status of a clip | No |
| `download_video` | Saves the finished clip | No |
| `spending_report` | Shows what you spent and what is left | No |

Try asking: *"I need 8 shots of 5 seconds and usually take 5 tries. What will that cost on Seedance 2.5, and should I draft at 480p first?"*

## Install

Needs Python 3.9+. There are no other dependencies.

**Claude Desktop:** download `seedance-budget-mcp.mcpb` from [Releases](https://github.com/Aboo815/seedance-budget-mcp/releases) and open it.

**Other clients:** clone this repository and add:

```json
{
  "mcpServers": {
    "seedance-budget": {
      "command": "python3",
      "args": ["/path/to/seedance-budget-mcp/server/main.py"],
      "env": { "PXROUTER_API_KEY": "your key", "SEEDANCE_BUDGET_USD": "3" }
    }
  }
}
```

Leave the key out if you only want estimates.

## How the budget works

- `start_video` refuses a clip that costs more than the amount you approved, or that would pass the total budget. The total is set in your client's settings, not by the model.
- A failed submit is never retried, because a lost reply may still be a paid task.
- Costs are estimates from the price table in `server/seedance.py`, checked on 22 December 2026. They do not replace your account's usage log.

## What to know first

- Videos are generated through [PxRouter](https://pricing.pxrouter.com/?utm_source=github&utm_medium=readme&utm_campaign=seedance_mcp)'s value line, a third-party channel and not official direct access. Test quality and speed on a small top-up. The minimum is $3.
- These models run through the API only. They do not work in PxRouter's web video console.
- Version 0.1.0 passes its tests against a mock API. It has not yet been checked with a paid generation.
- This project is made by people who work with PxRouter.

Prefer a skill? See [seedance-budget-skill](https://github.com/Aboo815/seedance-budget-skill). Want to see what retakes cost you? Print an [AI video receipt](https://pricing.pxrouter.com/tools/receipt/).

MIT licensed.
