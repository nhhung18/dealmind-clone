import type {
  Claim,
  NodeKind,
  ScenarioEdge,
  ScenarioNode,
  ScenarioTree,
  Tone,
  Topic,
  TreeLayout,
} from "./types";

export const NODE_WIDTH = 270;
export const NODE_HEIGHT = 150;
export const GAP_X = 140;
export const GAP_Y = 24;
export const PADDING = 48;

export interface NodeKindConfig {
  label: string;
  badgeClass: string;
  borderClass: string;
  headerBarClass: string;
  iconName:
    | "play"
    | "help-circle"
    | "check-circle"
    | "heart-handshake"
    | "git-branch"
    | "trophy"
    | "user-check"
    | "shield-alert";
}

export const NODE_KIND_MAP: Record<NodeKind, NodeKindConfig> = {
  root: {
    label: "Mở đầu",
    badgeClass: "bg-blue-soft text-blue border-blue-edge",
    borderClass: "border-blue",
    headerBarClass: "bg-blue",
    iconName: "play",
  },
  probe: {
    label: "Khai thác",
    badgeClass: "bg-blue-soft text-accent border-blue-edge",
    borderClass: "border-accent",
    headerBarClass: "bg-accent",
    iconName: "help-circle",
  },
  answer: {
    label: "Trả lời",
    badgeClass: "bg-ok-soft text-ok border-ok-edge",
    borderClass: "border-ok",
    headerBarClass: "bg-ok",
    iconName: "check-circle",
  },
  acknowledge: {
    label: "Ghi nhận",
    badgeClass: "bg-warn-soft text-warn border-warn-edge",
    borderClass: "border-warn",
    headerBarClass: "bg-warn",
    iconName: "heart-handshake",
  },
  reframe: {
    label: "Đặt lại vấn đề",
    badgeClass: "bg-slate-soft text-slate border-slate-edge",
    borderClass: "border-slate",
    headerBarClass: "bg-slate",
    iconName: "git-branch",
  },
  close: {
    label: "Chốt phiên",
    badgeClass: "bg-ok-soft text-ok border-ok-edge",
    borderClass: "border-ok",
    headerBarClass: "bg-ok",
    iconName: "trophy",
  },
  handoff: {
    label: "Chuyển chuyên viên",
    badgeClass: "bg-flag-soft text-flag border-flag-edge",
    borderClass: "border-flag",
    headerBarClass: "bg-flag",
    iconName: "user-check",
  },
  refuse: {
    label: "Từ chối khéo",
    badgeClass: "bg-flag-soft text-flag border-flag-edge",
    borderClass: "border-flag",
    headerBarClass: "bg-flag",
    iconName: "shield-alert",
  },
};

export const TONE_LABELS: Record<Tone, string> = {
  trung_tinh: "Trung tính",
  dong_cam: "Đồng cảm",
  tran_an: "Trấn an",
  quyet_doan: "Quyết đoán",
  than_trong: "Thận trọng",
  nhiet_tinh: "Nhiệt tình",
};

export const TOPIC_LABELS: Record<Topic, string> = {
  kham_pha_nhu_cau: "Khám phá nhu cầu",
  chi_tiet_san_pham: "Chi tiết sản phẩm",
  chinh_sach_gia: "Chính sách giá",
  tai_chinh_vay: "Tài chính & Vay",
  phap_ly: "Pháp lý",
  tien_do_ban_giao: "Tiến độ bàn giao",
  so_sanh_doi_thu: "So sánh đối thủ",
  thuong_luong: "Thương lượng",
  chot_sale: "Chốt sale",
};

/**
 * Replaces {{Cxxx}} slot placeholders in an utterance template with the actual claim text
 */
export function fillUtteranceTemplate(
  template: string,
  allowedClaims: string[],
  claims: Claim[]
): string {
  let output = template;
  for (const cid of allowedClaims) {
    const claim = claims.find((c) => c.id === cid);
    if (claim) {
      output = output.replaceAll(`{{${cid}}}`, claim.text);
    }
  }
  return output.replace(/\{\{[^}]+\}\}/g, "…");
}

/**
 * Truncate a string cleanly at word boundary
 */
export function truncate(str: string, maxLength: number): string {
  if (!str || str.length <= maxLength) return str || "";
  const cut = str.slice(0, maxLength);
  const lastSpace = cut.lastIndexOf(" ");
  return (lastSpace > 0 ? cut.slice(0, lastSpace) : cut) + "…";
}

/**
 * Computes tree layout coordinates using layered BFS positioning
 */
export function calculateTreeLayout(
  tree: ScenarioTree,
  collapsedSubtrees: Set<string>,
  expandedNodes: Set<string> = new Set()
): TreeLayout {
  const height = (id: string) => expandedNodes.has(id) ? 350 : NODE_HEIGHT;
  const rootId = tree.root || tree.nodes[0]?.id || "";
  const parentMap: Record<string, string> = {};
  const childrenMap: Record<string, string[]> = {};
  const depthMap: Record<string, number> = {};
  const seen = new Set<string>();
  const reachable = new Set<string>();
  const pending = [rootId];
  while (pending.length) {
    const id = pending.pop()!;
    if (reachable.has(id)) continue;
    reachable.add(id);
    pending.push(...tree.edges.filter(e => e.source === id).map(e => e.target));
  }

  for (const node of tree.nodes) {
    childrenMap[node.id] = [];
  }

  if (rootId) {
    seen.add(rootId);
    depthMap[rootId] = 0;
    const queue = [rootId];

    while (queue.length > 0) {
      const current = queue.shift()!;
      // If parent is collapsed, we don't traverse its children into the primary tree layout
      if (collapsedSubtrees.has(current)) {
        continue;
      }

      const outEdges = tree.edges.filter((e) => e.source === current);
      for (const edge of outEdges) {
        if (!(edge.target in childrenMap)) continue;
        if (!seen.has(edge.target)) {
          seen.add(edge.target);
          parentMap[edge.target] = current;
          depthMap[edge.target] = (depthMap[current] || 0) + 1;
          childrenMap[current].push(edge.target);
          queue.push(edge.target);
        }
      }
    }
  }

  // Calculate subtree heights and vertical positions
  const subtreeSizes: Record<string, number> = {};
  const positions: Record<string, { x: number; y: number }> = {};

  function measureSubtree(id: string): number {
    const children = childrenMap[id] || [];
    if (children.length === 0) {
      return (subtreeSizes[id] = height(id));
    }
    const childrenTotal =
      children.reduce((acc, cid) => acc + measureSubtree(cid), 0) +
      Math.max(0, children.length - 1) * GAP_Y;
    return (subtreeSizes[id] = Math.max(height(id), childrenTotal));
  }

  function placeSubtree(id: string, top: number) {
    const size = subtreeSizes[id] || NODE_HEIGHT;
    positions[id] = {
      x: PADDING + (depthMap[id] || 0) * (NODE_WIDTH + GAP_X),
      y: top + (size - height(id)) / 2,
    };

    const children = childrenMap[id] || [];
    if (children.length > 0) {
      const childrenTotal =
        children.reduce((acc, cid) => acc + (subtreeSizes[cid] || NODE_HEIGHT), 0) +
        Math.max(0, children.length - 1) * GAP_Y;
      let nextTop = top + (size - childrenTotal) / 2;
      for (const childId of children) {
        placeSubtree(childId, nextTop);
        nextTop += (subtreeSizes[childId] || NODE_HEIGHT) + GAP_Y;
      }
    }
  }

  if (rootId) {
    measureSubtree(rootId);
    placeSubtree(rootId, PADDING);
  }

  let maxY = rootId ? PADDING + (subtreeSizes[rootId] || NODE_HEIGHT) : PADDING;

  // Process orphaned nodes (nodes not reached from root)
  const orphans = new Set<string>();
  for (const node of tree.nodes) {
    if (!seen.has(node.id) && !reachable.has(node.id)) {
      orphans.add(node.id);
      depthMap[node.id] = 0;
      positions[node.id] = {
        x: PADDING,
        y: maxY + GAP_Y * 1.5,
      };
      maxY += height(node.id) + GAP_Y;
    }
  }

  const nodeCoordinates: Record<string, { x: number; y: number; width: number; height: number }> =
    {};

  for (const node of tree.nodes) {
    if (!seen.has(node.id) && reachable.has(node.id)) continue;
    const pos = positions[node.id] || { x: PADDING, y: PADDING };
    nodeCoordinates[node.id] = {
      x: tree.editor_positions?.[node.id]?.x ?? pos.x,
      y: tree.editor_positions?.[node.id]?.y ?? pos.y,
      width: NODE_WIDTH,
      height: height(node.id),
    };
  }

  const canvasWidth = Math.max(1200, ...Object.values(nodeCoordinates).map(p => p.x + p.width + PADDING));
  const canvasHeight = Math.max(800, ...Object.values(nodeCoordinates).map(p => p.y + p.height + PADDING));

  const spanEdges = new Set<string>(
    tree.edges
      .filter((e) => parentMap[e.target] === e.source && seen.has(e.target))
      .map((e) => e.id)
  );

  return {
    nodes: nodeCoordinates,
    canvasWidth,
    canvasHeight,
    parentMap,
    childrenMap,
    depthMap,
    orphans,
    spanEdges,
  };
}

/**
 * Computes SVG Cubic Bezier Curve for an edge
 */
export function generateEdgePath(
  source: { x: number; y: number; width: number; height: number },
  target: { x: number; y: number; width: number; height: number }
): {
  d: string;
  labelX: number;
  labelY: number;
} {
  const x1 = source.x + source.width;
  const y1 = source.y + source.height / 2;
  const x2 = target.x;
  const y2 = target.y + target.height / 2;

  let d: string;
  let labelX: number;
  let labelY: number;

  if (x2 >= x1) {
    const dx = Math.max(40, (x2 - x1) * 0.5);
    d = `M ${x1} ${y1} C ${x1 + dx} ${y1}, ${x2 - dx} ${y2}, ${x2} ${y2}`;
    labelX = (x1 + x2) / 2;
    labelY = (y1 + y2) / 2;
  } else {
    // Reverse/backward edge (looping or cross-tree)
    const curveOffset = 60;
    d = `M ${x1} ${y1} C ${x1 + curveOffset} ${y1}, ${x2 - curveOffset} ${y2}, ${x2} ${y2}`;
    labelX = (x1 + x2) / 2;
    labelY = (y1 + y2) / 2;
  }

  return { d, labelX, labelY };
}

/**
 * Validates tree structure and returns issues
 */
export function validateTree(tree: ScenarioTree): Array<{
  type: "orphan" | "dead_end" | "missing_claim" | "empty";
  nodeId: string;
  message: string;
}> {
  const issues: Array<{
    type: "orphan" | "dead_end" | "missing_claim" | "empty";
    nodeId: string;
    message: string;
  }> = [];

  const reachable = new Set<string>();
  if (tree.root) {
    const queue = [tree.root];
    reachable.add(tree.root);
    while (queue.length > 0) {
      const cur = queue.shift()!;
      const outgoing = tree.edges.filter((e) => e.source === cur);
      for (const e of outgoing) {
        if (!reachable.has(e.target)) {
          reachable.add(e.target);
          queue.push(e.target);
        }
      }
    }
  }

  const claimIds = new Set(tree.claims.map((c) => c.id));

  for (const node of tree.nodes) {
    // Orphan check
    if (node.id !== tree.root && !reachable.has(node.id)) {
      issues.push({
        type: "orphan",
        nodeId: node.id,
        message: `Bước "${node.title}" (${node.id}) mồ côi: không có nhánh dẫn từ bước mở đầu.`,
      });
    }

    // Dead end check
    const outEdges = tree.edges.filter((e) => e.source === node.id);
    if (outEdges.length === 0 && !node.is_terminal) {
      issues.push({
        type: "dead_end",
        nodeId: node.id,
        message: `Bước "${node.title}" (${node.id}) là nút cụt (không có nhánh đi tiếp và chưa đánh dấu là Nút kết).`,
      });
    }

    // Missing claims check
    for (const cid of node.allowed_claims) {
      if (!claimIds.has(cid)) {
        issues.push({
          type: "missing_claim",
          nodeId: node.id,
          message: `Bước "${node.title}" dùng mã dữ kiện ${cid} không tồn tại trong danh sách Claim.`,
        });
      }
    }
  }

  return issues;
}
