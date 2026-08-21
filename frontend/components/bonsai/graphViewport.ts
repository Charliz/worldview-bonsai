export type GraphViewport = {
  x: number;
  y: number;
  zoom: number;
};

type FocusViewportInput = {
  nodePosition: { x: number; y: number };
  nodeWidth: number;
  nodeHeight: number;
  nodeDepth: number;
  viewportWidth: number;
  viewportHeight: number;
  zoom: number;
};

export function focusViewportForNode({
  nodePosition,
  nodeWidth,
  nodeHeight,
  nodeDepth,
  viewportWidth,
  viewportHeight,
  zoom,
}: FocusViewportInput): GraphViewport {
  const nodeCenterX = nodePosition.x + nodeWidth / 2;
  const nodeCenterY = nodePosition.y + nodeHeight / 2;
  const verticalAnchor = nodeDepth === 0 ? 0.25 : 0.4;

  return {
    x: viewportWidth / 2 - nodeCenterX * zoom,
    y: viewportHeight * verticalAnchor - nodeCenterY * zoom,
    zoom,
  };
}
