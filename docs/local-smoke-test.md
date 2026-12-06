# Local Smoke Test

Use the [quickstart](../README.md#quickstart) to start Bonsai. This check runs one Cultivator Grow against the gateway, using the configured model. It does not generate a full debate or modify an existing tree.

From the repository root:

```sh
python3 scripts/smoke_cultivator.py
```

The script reads `ADMIN_KEY` from the shell or root `.env`. It creates a fresh session and tree, starts Grow, and polls the tree’s `growth_operation`. On success, it confirms that the three reserved children were added and both NPCs evaluated each one:

```text
PASS: three children added and evaluated by both NPCs.
```

A failed operation, invalid result, or timeout exits nonzero and prints a reason. For a different local port or polling deadline, pass `--base-url` or `--timeout-seconds`. Grow may incur model charges.

## UI Check

1. In **Cultivate**, plant a seed and grow it. The original tree should stay visible while Grow runs. When it finishes, click **Apply Worldviews** and inspect a child’s decisions.
2. Switch to the Cambridge and Heidelberg lenses, then open the Worldview map. Check that the Inspector follows the node or point you select.
3. In **Experiment**, run a small node budget. Confirm the growth sequence reflects the policy’s choices and the completed run reports why it stopped.
