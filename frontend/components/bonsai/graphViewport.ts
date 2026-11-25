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

export function viewportForGrowthBatch(
  batch: { x: number; y: number; width: number; height: number },
  view: GraphViewport,
  canvas: { width: number; height: number },
): GraphViewport | null {
  const { width, height } = canvas;
  if (width <= 0 || height <= 0 || batch.width <= 0 || batch.height <= 0) return null;
  const left = view.x + batch.x * view.zoom;
  const top = view.y + batch.y * view.zoom;
  if (left >= 0 && top >= 0 && left + batch.width * view.zoom <= width &&
      top + batch.height * view.zoom <= height) return null;

  const pad = Math.min(20, width / 8, height / 8);
  const zoom = Math.max(0.1, Math.min(view.zoom, (width - 2 * pad) / batch.width, (height - 2 * pad) / batch.height));
  const shift = (offset: number, origin: number, span: number, size: number) => {
    const min = pad - origin * zoom;
    const max = size - pad - (origin + span) * zoom;
    return min > max ? (min + max) / 2 : Math.max(min, Math.min(max, offset));
  };
  return { x: shift(view.x, batch.x, batch.width, width), y: shift(view.y, batch.y, batch.height, height), zoom };
}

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
