export type BonsaiViewerState = {
  inspectorOpen: boolean;
};

export type BonsaiViewerAction =
  | { type: "node_selected" }
  | { type: "open_inspector" }
  | { type: "close_inspector" };

export const initialBonsaiViewerState: BonsaiViewerState = {
  inspectorOpen: false,
};

export function reduceBonsaiViewerState(
  state: BonsaiViewerState,
  action: BonsaiViewerAction,
): BonsaiViewerState {
  if (action.type === "node_selected" || action.type === "open_inspector") {
    return { inspectorOpen: true };
  }
  if (action.type === "close_inspector") {
    return { inspectorOpen: false };
  }
  return state;
}

export function escapeTarget(state: BonsaiViewerState): "inspector" | "viewer" {
  return state.inspectorOpen ? "inspector" : "viewer";
}
