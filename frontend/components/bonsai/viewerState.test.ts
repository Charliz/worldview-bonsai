import { describe, expect, it } from "vitest";
import {
  escapeTarget,
  initialBonsaiViewerState,
  reduceBonsaiViewerState,
} from "./viewerState";

describe("expanded Bonsai viewer state", () => {
  it("opens the Inspector after a node selection and closes only the drawer first", () => {
    const selected = reduceBonsaiViewerState(initialBonsaiViewerState, {
      type: "node_selected",
    });

    expect(selected.inspectorOpen).toBe(true);
    expect(escapeTarget(selected)).toBe("inspector");

    const drawerClosed = reduceBonsaiViewerState(selected, {
      type: "close_inspector",
    });
    expect(drawerClosed.inspectorOpen).toBe(false);
    expect(escapeTarget(drawerClosed)).toBe("viewer");
  });

  it("allows the Inspector to reopen for the currently selected node", () => {
    const reopened = reduceBonsaiViewerState(initialBonsaiViewerState, {
      type: "open_inspector",
    });

    expect(reopened.inspectorOpen).toBe(true);
  });
});
