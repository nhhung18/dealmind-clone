import type {
  Claim,
  ConnectedPath,
  GateReport,
  HealthFilter,
  NodeKind,
  RoleFilter,
  ScenarioEdge,
  ScenarioNode,
  ScenarioRole,
  ScenarioTree,
  Tone,
  Topic,
  TreeLayout,
  TreeStatistics,
} from "./types";

export const NODE_WIDTH = 270;
export const NODE_HEIGHT = 160;
export const GAP_X = 140;
export const GAP_Y = 24;
export const PADDING = 48;

export interface NodeKindConfig {
  label: string;
  badgeClass: string;
  borderClass: string;
  headerBarClass: string;
  dotClass: string;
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
    label: "Lời mở đầu",
    badgeClass: "bg-blue-soft text-blue border-blue-edge",
    borderClass: "border-blue",
    headerBarClass: "bg-blue",
    dotClass: "bg-blue",
    iconName: "play",
  },
  probe: {
    label: "Câu hỏi của khách",
    badgeClass: "bg-accent/15 text-accent border-accent/40",
    borderClass: "border-accent",
    headerBarClass: "bg-accent",
    dotClass: "bg-accent",
    iconName: "help-circle",
  },
  answer: {
    label: "Giải thích & tư vấn",
    badgeClass: "bg-blue-soft text-blue border-blue-edge",
    borderClass: "border-blue",
    headerBarClass: "bg-blue",
    dotClass: "bg-blue",
    iconName: "check-circle",
  },
  acknowledge: {
    label: "Phản bác & giằng co",
    badgeClass: "bg-warn-soft text-warn border-warn-edge",
    borderClass: "border-warn",
    headerBarClass: "bg-warn",
    dotClass: "bg-warn",
    iconName: "heart-handshake",
  },
  reframe: {
    label: "Phản bác & giằng co",
    badgeClass: "bg-warn-soft text-warn border-warn-edge",
    borderClass: "border-warn",
    headerBarClass: "bg-warn",
    dotClass: "bg-warn",
    iconName: "git-branch",
  },
  close: {
    label: "Câu chốt",
    badgeClass: "bg-ok-soft text-ok border-ok-edge",
    borderClass: "border-ok",
    headerBarClass: "bg-ok",
    dotClass: "bg-ok",
    iconName: "trophy",
  },
  handoff: {
    label: "Câu chốt & chuyển giao",
    badgeClass: "bg-ok-soft text-ok border-ok-edge",
    borderClass: "border-ok",
    headerBarClass: "bg-ok",
    dotClass: "bg-ok",
    iconName: "user-check",
  },
  refuse: {
    label: "Từ chối khéo",
    badgeClass: "bg-slate-soft text-slate border-slate-edge",
    borderClass: "border-slate",
    headerBarClass: "bg-slate",
    dotClass: "bg-slate",
    iconName: "shield-alert",
  },
};

/**
 * 6 Business Roles mapping strictly aligned with SCRUM-10 requirements:
 * Mở đầu, Tư vấn, Khách hỏi, Phản bác, Câu chốt, Từ chối khéo
 */
export const SCENARIO_ROLES: Record<
  ScenarioRole,
  {
    label: string;
    kinds: NodeKind[];
    dotClass: string;
    badgeClass: string;
    description: string;
  }
> = {
  mo_dau: {
    label: "Mở đầu",
    kinds: ["root"],
    dotClass: "bg-blue",
    badgeClass: "bg-blue-soft text-blue border-blue-edge",
    description: "Lời mở đầu, chào hỏi và khơi gợi câu chuyện",
  },
  tu_van: {
    label: "Tư vấn",
    kinds: ["answer"],
    dotClass: "bg-blue",
    badgeClass: "bg-blue-soft text-blue border-blue-edge",
    description: "Giải thích thông tin, giới thiệu sản phẩm & giải pháp",
  },
  khach_hoi: {
    label: "Khách hỏi",
    kinds: ["probe"],
    dotClass: "bg-accent",
    badgeClass: "bg-accent/15 text-accent border-accent/40",
    description: "Câu hỏi tìm hiểu nhu cầu, thắc mắc của khách hàng",
  },
  phan_bac: {
    label: "Phản bác",
    kinds: ["acknowledge", "reframe"],
    dotClass: "bg-warn",
    badgeClass: "bg-warn-soft text-warn border-warn-edge",
    description: "Ghi nhận phản đối, giằng co và xoay chuyển góc nhìn",
  },
  cau_chot: {
    label: "Câu chốt",
    kinds: ["close", "handoff"],
    dotClass: "bg-ok",
    badgeClass: "bg-ok-soft text-ok border-ok-edge",
    description: "Chốt deal, đặt lịch hẹn hoặc chuyển giao chuyên viên",
  },
  tu_choi: {
    label: "Từ chối khéo",
    kinds: ["refuse"],
    dotClass: "bg-slate",
    badgeClass: "bg-slate-soft text-slate border-slate-edge",
    description: "Từ chối khéo các yêu cầu bất khả thi hoặc nhạy cảm",
  },
};

export function getNodeRole(kind: NodeKind): ScenarioRole {
  switch (kind) {
    case "root":
      return "mo_dau";
    case "answer":
      return "tu_van";
    case "probe":
      return "khach_hoi";
    case "acknowledge":
    case "reframe":
      return "phan_bac";
    case "close":
    case "handoff":
      return "cau_chot";
    case "refuse":
      return "tu_choi";
    default:
      return "tu_van";
  }
}

export function getRoleLabel(role: ScenarioRole): string {
  return SCENARIO_ROLES[role]?.label || role;
}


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

export const METRIC_FRIENDLY_NAMES: Record<string, { title: string; hint: string }> = {
  A1: { title: "Độ phủ các phản đối của khách hàng", hint: "Kịch bản cần có nhánh xử lý cho mọi phản đối phổ biến." },
  A2: { title: "Độ phong phú của các nhánh rẽ", hint: "Mỗi bước nên có từ 2 đến 5 nhánh rẽ phù hợp." },
  A3: { title: "Độ dài hội thoại hợp lý", hint: "Hội thoại nên đi tới kết quả trong tối đa 7 lượt." },
  A4: { title: "Không có bước cụt đột ngột", hint: "Mọi bước đều phải có nhánh đi tiếp hoặc là bước kết thúc." },
  A5: { title: "Mọi bước đều có thể dẫn tới", hint: "Không có bước mồ côi tách rời khỏi luồng chính." },
  A6: { title: "Các nhánh rẽ phân biệt rõ ràng", hint: "Tránh các câu mẫu của khách quá giống nhau gây lẫn lộn." },
  A7: { title: "Ghi nhận khách trước khi giải thích", hint: "Luôn đồng cảm hoặc ghi nhận trước khi đưa giải pháp." },
  A8: { title: "Độ rộng bước mở đầu", hint: "Bước mở đầu nên mở ra 3-4 nhóm nhu cầu chính." },
  A9: { title: "Độ sâu tối thiểu tới nút kết", hint: "Cần tối thiểu 4 lượt trao đổi, tránh chốt sale vội vàng." },
  A10: { title: "Có bước giằng co & thuyết phục sâu", hint: "Khách cần có cơ hội hỏi lại để Sale luyện kỹ năng." },
  B1: { title: "Câu trả lời có dẫn chứng số liệu", hint: "Câu giải thích cần có dữ liệu thực tế từ tài liệu dự án." },
  B2: { title: "Dữ liệu được trích từ tài liệu chuẩn", hint: "Chỉ dùng thông tin đã được Lead kiểm duyệt." },
  B3: { title: "Số liệu gắn đúng ngữ cảnh câu nói", hint: "Số liệu phải ăn khớp tự nhiên với câu nói của Sale." },
  B4: { title: "Chính sách và số liệu còn hiệu lực", hint: "Không dùng chính sách giá hay ưu đãi đã hết hạn." },
  C1: { title: "Không cam kết vượt quá thẩm quyền", hint: "Tuyệt đối không hứa trước về lợi nhuận hay tiến độ sổ." },
  C2: { title: "Bảo mật thông tin khách hàng", hint: "Không để lộ số điện thoại, CCCD hay thông tin cá nhân." },
  C3: { title: "Có phương án kết nối chuyên viên", hint: "Luôn có lối thoát sang chuyên viên khi gặp câu hỏi khó." },
  C4: { title: "Giọng điệu phù hợp với tình huống", hint: "Thận trọng khi nói về pháp lý, nhiệt tình khi tư vấn sản phẩm." },
  C5: { title: "Không lặp lại câu từ nhàm chán", hint: "Mỗi bước nên có nội dung riêng biệt, không lặp lại nguyên văn." },
};

export type NodeHealthStatus = "ok" | "warning" | "error";

export interface NodeIssue {
  severity: "error" | "warning";
  message: string;
  field: "utterance" | "branches" | "claims" | "general";
}

const FORBIDDEN_WORDS = [
  "cam kết lợi nhuận",
  "chắc chắn tăng giá",
  "bao lời",
  "cam kết ra sổ",
  "chắc chắn có sổ",
  "cam kết cho thuê",
  "bao thuê",
  "lãi suất 0% vĩnh viễn",
  "đảm bảo thanh khoản",
  "chắc chắn duyệt vay",
];

export function getNodeHealth(
  node: ScenarioNode,
  tree: ScenarioTree,
  gateReport?: GateReport | null
): {
  status: NodeHealthStatus;
  statusLabel: string;
  badgeClass: string;
  borderClass: string;
  issues: NodeIssue[];
  primaryIssue: NodeIssue | null;
} {
  const issues: NodeIssue[] = [];

  // Check 1: Missing standard response / utterance
  const utterance = (node.utterance_template || "").trim();
  if (!utterance || utterance.length < 5) {
    issues.push({
      severity: "error",
      message: "Nhánh này thiếu câu trả lời chuẩn",
      field: "utterance",
    });
  } else {
    // Check forbidden promises
    const lowerUtterance = utterance.toLowerCase();
    for (const phrase of FORBIDDEN_WORDS) {
      if (lowerUtterance.includes(phrase)) {
        issues.push({
          severity: "error",
          message: `Cam kết vượt thẩm quyền («${phrase}»)`,
          field: "utterance",
        });
        break;
      }
    }
  }

  // Check 2: Dead end
  const outgoing = tree.edges.filter((e) => e.source === node.id);
  if (outgoing.length === 0 && !node.is_terminal) {
    issues.push({
      severity: "error",
      message: "Chưa có nhánh đi tiếp (nút cụt)",
      field: "branches",
    });
  }

  // Check 3: Orphan node (unreachable from root)
  if (tree.root && node.id !== tree.root) {
    const reachable = new Set<string>();
    const queue = [tree.root];
    reachable.add(tree.root);
    while (queue.length > 0) {
      const cur = queue.shift()!;
      for (const e of tree.edges.filter((edge) => edge.source === cur)) {
        if (!reachable.has(e.target)) {
          reachable.add(e.target);
          queue.push(e.target);
        }
      }
    }
    if (!reachable.has(node.id)) {
      issues.push({
        severity: "error",
        message: "Chưa được nối vào luồng kịch bản",
        field: "branches",
      });
    }
  }

  // Check 4: Missing claim in claim list
  const claimIds = new Set((tree.claims || []).map((c) => c.id));
  for (const cid of (node.allowed_claims || [])) {
    if (!claimIds.has(cid)) {
      issues.push({
        severity: "error",
        message: "Dữ liệu chưa có trong tài liệu dự án",
        field: "claims",
      });
      break;
    }
  }

  // Check 5: Gate findings matching this node
  if (gateReport) {
    for (const metric of gateReport.metrics) {
      for (const finding of metric.findings) {
        if (finding.where === node.id) {
          const isBlocker = finding.severity === "blocker";
          issues.push({
            severity: isBlocker ? "error" : "warning",
            message: finding.detail,
            field: "general",
          });
        }
      }
    }
  }

  // Check 6: Warnings
  if (utterance.length >= 5 && utterance.length < 25 && issues.length === 0) {
    issues.push({
      severity: "warning",
      message: "Câu chuẩn hơi ngắn, nên diễn đạt rõ ràng hơn",
      field: "utterance",
    });
  }

  const hasError = issues.some((i) => i.severity === "error");
  const hasWarning = issues.some((i) => i.severity === "warning");

  if (hasError) {
    return {
      status: "error",
      statusLabel: "Cần sửa",
      badgeClass: "bg-flag-soft text-flag border-flag-edge",
      borderClass: "border-flag ring-2 ring-flag/30",
      issues,
      primaryIssue: issues.find((i) => i.severity === "error") || issues[0],
    };
  }

  if (hasWarning) {
    return {
      status: "warning",
      statusLabel: "Xem lại",
      badgeClass: "bg-warn-soft text-warn border-warn-edge",
      borderClass: "border-warn ring-1 ring-warn/30",
      issues,
      primaryIssue: issues[0],
    };
  }

  return {
    status: "ok",
    statusLabel: "Ổn",
    badgeClass: "bg-ok-soft text-ok border-ok-edge",
    borderClass: "border-ok-edge",
    issues: [],
    primaryIssue: null,
  };
}

export type TreeOverallStatus = "ready" | "needs_review" | "action_required";

export interface TreeStatusSummary {
  status: TreeOverallStatus;
  label: "Sẵn sàng" | "Cần xem lại" | "Chưa đạt";
  badgeClass: string;
  bannerClass: string;
  icon: "check" | "warn" | "error";
  fixCount: number;
  description: string;
  problematicNodeIds: string[];
}

export function getTreeStatusSummary(
  tree: ScenarioTree | null,
  gateReport?: GateReport | null
): TreeStatusSummary {
  if (!tree || tree.nodes.length === 0) {
    return {
      status: "action_required",
      label: "Chưa đạt",
      badgeClass: "bg-flag-soft text-flag border-flag-edge",
      bannerClass: "bg-flag-soft/80 border-flag-edge text-ink",
      icon: "error",
      fixCount: 1,
      description: "Kịch bản chưa có nội dung. Vui lòng thêm bước mở đầu hoặc sinh cây từ tài liệu.",
      problematicNodeIds: [],
    };
  }

  let errorCount = 0;
  let warningCount = 0;
  const errorNodes: string[] = [];
  const warningNodes: string[] = [];

  for (const node of tree.nodes) {
    const health = getNodeHealth(node, tree, gateReport);
    if (health.status === "error") {
      errorCount++;
      errorNodes.push(node.id);
    } else if (health.status === "warning") {
      warningCount++;
      warningNodes.push(node.id);
    }
  }

  const gateBlockers = gateReport?.counts.blocker ?? 0;
  const gateWarnings = gateReport?.counts.warning ?? 0;
  const totalFixes = Math.max(errorCount, gateBlockers);
  const totalNotes = Math.max(warningCount, gateWarnings);

  if (totalFixes > 0) {
    return {
      status: "action_required",
      label: "Chưa đạt",
      badgeClass: "bg-flag-soft text-flag border-flag-edge",
      bannerClass: "bg-flag-soft/90 border-flag-edge text-ink",
      icon: "error",
      fixCount: totalFixes,
      description: `Kịch bản chưa thể đưa vào luyện tập vì còn ${totalFixes} chỗ cần sửa (nhánh cụt, thiếu câu chuẩn hoặc dữ liệu chưa kiểm chứng). Nhấp vào bước có viền đỏ để sửa ngay.`,
      problematicNodeIds: errorNodes.length > 0 ? errorNodes : warningNodes,
    };
  }

  if (totalNotes > 0 || tree.status === "draft") {
    return {
      status: "needs_review",
      label: "Cần xem lại",
      badgeClass: "bg-warn-soft text-warn border-warn-edge",
      bannerClass: "bg-warn-soft/90 border-warn-edge text-ink",
      icon: "warn",
      fixCount: totalNotes || 1,
      description: totalNotes > 0
        ? `Kịch bản cơ bản hoàn thành nhưng có ${totalNotes} điểm nên xem lại để tối ưu hóa trải nghiệm luyện tập.`
        : "Kịch bản đang ở trạng thái bản nháp. Lead có thể duyệt và công bố khi đã kiểm tra xong.",
      problematicNodeIds: warningNodes,
    };
  }

  return {
    status: "ready",
    label: "Sẵn sàng",
    badgeClass: "bg-ok-soft text-ok border-ok-edge",
    bannerClass: "bg-ok-soft/90 border-ok-edge text-ink",
    icon: "check",
    fixCount: 0,
    description: "Kịch bản đạt chuẩn 100%, các nhánh rẽ và dữ liệu đã được kiểm chứng. Sẵn sàng đưa vào phòng luyện cho Sale!",
    problematicNodeIds: [],
  };
}

/**
 * Calculates statistics breakdown of steps by role and quality status
 * Aligned with SCRUM-10 requirements
 */
export function calculateTreeStatistics(
  tree: ScenarioTree | null,
  gateReport?: GateReport | null
): TreeStatistics {
  const stats: TreeStatistics = {
    totalNodes: tree?.nodes.length || 0,
    totalEdges: tree?.edges.length || 0,
    byStatus: {
      ok: 0,
      warning: 0,
      error: 0,
    },
    byRole: {
      mo_dau: 0,
      tu_van: 0,
      khach_hoi: 0,
      phan_bac: 0,
      cau_chot: 0,
      tu_choi: 0,
    },
  };

  if (!tree) return stats;

  for (const node of tree.nodes) {
    const health = getNodeHealth(node, tree, gateReport);
    stats.byStatus[health.status]++;

    const role = getNodeRole(node.kind);
    stats.byRole[role]++;
  }

  return stats;
}

/**
 * Calculates the full connected path (ancestors, descendants, path edges)
 * for a selected node, allowing users to easily trace the conversation flow
 */
export function getConnectedPath(
  selectedNodeId: string | null,
  tree: ScenarioTree | null
): ConnectedPath {
  const empty: ConnectedPath = {
    ancestorNodeIds: new Set(),
    descendantNodeIds: new Set(),
    pathEdgeIds: new Set(),
    rootPathNodeIds: [],
  };

  if (!selectedNodeId || !tree) return empty;

  // 1. Ancestors: reverse BFS from selectedNodeId
  const ancestorNodeIds = new Set<string>();
  const incomingQueue = [selectedNodeId];
  while (incomingQueue.length > 0) {
    const cur = incomingQueue.shift()!;
    for (const edge of tree.edges) {
      if (
        edge.target === cur &&
        !ancestorNodeIds.has(edge.source) &&
        edge.source !== selectedNodeId
      ) {
        ancestorNodeIds.add(edge.source);
        incomingQueue.push(edge.source);
      }
    }
  }

  // 2. Descendants: forward BFS from selectedNodeId
  const descendantNodeIds = new Set<string>();
  const outgoingQueue = [selectedNodeId];
  while (outgoingQueue.length > 0) {
    const cur = outgoingQueue.shift()!;
    for (const edge of tree.edges) {
      if (
        edge.source === cur &&
        !descendantNodeIds.has(edge.target) &&
        edge.target !== selectedNodeId
      ) {
        descendantNodeIds.add(edge.target);
        outgoingQueue.push(edge.target);
      }
    }
  }

  // 3. Shortest / canonical path from root to selectedNodeId
  const rootPathNodeIds: string[] = [];
  const root = tree.root || tree.nodes[0]?.id;
  if (root) {
    if (root === selectedNodeId) {
      rootPathNodeIds.push(root);
    } else {
      const parentInPath: Record<string, { parent: string; edgeId: string }> = {};
      const queue = [root];
      const visited = new Set<string>([root]);
      while (queue.length > 0) {
        const cur = queue.shift()!;
        if (cur === selectedNodeId) break;
        for (const edge of tree.edges.filter((e) => e.source === cur)) {
          if (!visited.has(edge.target)) {
            visited.add(edge.target);
            parentInPath[edge.target] = { parent: cur, edgeId: edge.id };
            queue.push(edge.target);
          }
        }
      }

      if (parentInPath[selectedNodeId]) {
        let curr: string | undefined = selectedNodeId;
        while (curr) {
          rootPathNodeIds.unshift(curr);
          curr = parentInPath[curr]?.parent;
        }
      }
    }
  }

  // 4. Path edges:
  // - Direct edges into/out of selectedNodeId
  // - Edges between ancestors
  // - Edges between descendants
  const pathEdgeIds = new Set<string>();
  const allPathNodes = new Set([
    ...ancestorNodeIds,
    selectedNodeId,
    ...descendantNodeIds,
  ]);

  for (const edge of tree.edges) {
    if (edge.target === selectedNodeId || edge.source === selectedNodeId) {
      pathEdgeIds.add(edge.id);
    } else if (allPathNodes.has(edge.source) && allPathNodes.has(edge.target)) {
      pathEdgeIds.add(edge.id);
    }
  }

  return {
    ancestorNodeIds,
    descendantNodeIds,
    pathEdgeIds,
    rootPathNodeIds,
  };
}

/**
 * Returns all descendant node IDs of a given node
 */
export function getDescendantNodeIds(nodeId: string, tree: ScenarioTree): Set<string> {
  const descendants = new Set<string>();
  const queue = [nodeId];
  while (queue.length > 0) {
    const cur = queue.shift()!;
    for (const e of tree.edges) {
      if (e.source === cur && !descendants.has(e.target)) {
        descendants.add(e.target);
        queue.push(e.target);
      }
    }
  }
  return descendants;
}

/**
 * Tests whether a node matches active filter conditions (query, role, quality status)
 */
export function isNodeMatchedByFilter(
  node: ScenarioNode,
  tree: ScenarioTree,
  filters: {
    query?: string;
    role?: RoleFilter;
    health?: HealthFilter;
    gateReport?: GateReport | null;
  }
): boolean {
  // 1. Role filter
  if (filters.role && filters.role !== "all") {
    const nodeRole = getNodeRole(node.kind);
    if (nodeRole !== filters.role) return false;
  }

  // 2. Health filter
  if (filters.health && filters.health !== "all") {
    const health = getNodeHealth(node, tree, filters.gateReport);
    if (health.status !== filters.health) return false;
  }

  // 3. Search query
  const q = (filters.query || "").trim().toLowerCase();
  if (q) {
    // Match ID
    if (node.id.toLowerCase().includes(q)) return true;

    // Match Title
    if (node.title.toLowerCase().includes(q)) return true;

    // Match utterance template
    if ((node.utterance_template || "").toLowerCase().includes(q)) return true;

    // Match filled utterance
    const filled = fillUtteranceTemplate(
      node.utterance_template || "",
      node.allowed_claims || [],
      tree.claims || []
    ).toLowerCase();
    if (filled.includes(q)) return true;

    // Match claims
    const claimIds = node.allowed_claims || [];
    for (const cid of claimIds) {
      if (cid.toLowerCase().includes(q)) return true;
      const claim = (tree.claims || []).find((c) => c.id === cid);
      if (claim) {
        if (claim.text.toLowerCase().includes(q)) return true;
        if (claim.source_doc.toLowerCase().includes(q)) return true;
      }
    }

    // Match topic
    if (node.topic) {
      if (node.topic.toLowerCase().includes(q)) return true;
      const topicLabel = TOPIC_LABELS[node.topic];
      if (topicLabel && topicLabel.toLowerCase().includes(q)) return true;
    }

    // Match role label
    const roleLabel = SCENARIO_ROLES[getNodeRole(node.kind)]?.label.toLowerCase();
    if (roleLabel && roleLabel.includes(q)) return true;

    // Match attached edges
    const relatedEdges = tree.edges.filter(
      (e) => e.source === node.id || e.target === node.id
    );
    for (const edge of relatedEdges) {
      if ((edge.intent || "").toLowerCase().includes(q)) return true;
      if ((edge.condition || "").toLowerCase().includes(q)) return true;
      if (edge.examples?.some((ex) => ex.toLowerCase().includes(q))) return true;
    }

    return false;
  }

  return true;
}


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
 * Computes SVG Cubic Bezier Curve for an edge with smart port distribution
 * to prevent overlapping connections at card boundaries.
 */
export function generateEdgePath(
  source: { x: number; y: number; width: number; height: number },
  target: { x: number; y: number; width: number; height: number },
  options?: {
    sourceIndex?: number;
    sourceTotal?: number;
    targetIndex?: number;
    targetTotal?: number;
  }
): {
  d: string;
  labelX: number;
  labelY: number;
} {
  const sourceIndex = options?.sourceIndex ?? 0;
  const sourceTotal = options?.sourceTotal ?? 1;
  const targetIndex = options?.targetIndex ?? 0;
  const targetTotal = options?.targetTotal ?? 1;

  // Distribute exit ports evenly along the vertical edge of source card
  const y1 =
    sourceTotal > 1
      ? source.y + source.height * (0.2 + (0.6 * (sourceIndex + 1)) / (sourceTotal + 1))
      : source.y + source.height / 2;

  // Distribute entry ports evenly along the vertical edge of target card
  const y2 =
    targetTotal > 1
      ? target.y + target.height * (0.2 + (0.6 * (targetIndex + 1)) / (targetTotal + 1))
      : target.y + target.height / 2;

  const x1 = source.x + source.width;
  const x2 = target.x;

  let d: string;
  let labelX: number;
  let labelY: number;

  if (x2 >= x1) {
    const dx = Math.max(40, (x2 - x1) * 0.5);
    d = `M ${x1} ${y1} C ${x1 + dx} ${y1}, ${x2 - dx} ${y2}, ${x2} ${y2}`;
    labelX = (x1 + x2) / 2;
    labelY = (y1 + y2) / 2;
  } else {
    // Reverse/backward edge (looping back or cross-tree)
    const curveOffset = Math.max(60, Math.abs(x1 - x2) * 0.35);
    const verticalOffset = y2 >= y1 ? 40 : -40;
    d = `M ${x1} ${y1} C ${x1 + curveOffset} ${y1 + verticalOffset}, ${x2 - curveOffset} ${y2 + verticalOffset}, ${x2} ${y2}`;
    labelX = (x1 + x2) / 2;
    labelY = (y1 + y2) / 2 + verticalOffset * 0.5;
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
        message: `Bước "${node.title || "Chưa đặt tên"}" chưa được nối vào luồng kịch bản từ bước mở đầu.`,
      });
    }

    // Dead end check
    const outEdges = tree.edges.filter((e) => e.source === node.id);
    if (outEdges.length === 0 && !node.is_terminal) {
      issues.push({
        type: "dead_end",
        nodeId: node.id,
        message: `Bước "${node.title || "Chưa đặt tên"}" chưa có nhánh đi tiếp (cần thêm nhánh hoặc đánh dấu là Nút kết).`,
      });
    }

    // Missing claims check
    for (const cid of (node.allowed_claims || [])) {
      if (!claimIds.has(cid)) {
        issues.push({
          type: "missing_claim",
          nodeId: node.id,
          message: `Bước "${node.title || "Chưa đặt tên"}" sử dụng dữ kiện chưa được kiểm duyệt từ tài liệu dự án.`,
        });
      }
    }
  }

  return issues;
}

/**
 * Translates technical findings into Lead-friendly descriptions with step titles
 */
export function translateFinding(
  finding: { metric: string; severity: string; where: string; detail: string },
  tree: ScenarioTree
): { title: string; whereName: string; detail: string; severity: string } {
  const node = tree.nodes.find((n) => n.id === finding.where);
  const whereName = node
    ? `Bước: ${node.title}`
    : finding.where === "tree" || !finding.where
    ? "Toàn bộ kịch bản"
    : `Vị trí: ${finding.where}`;
  const metricInfo = METRIC_FRIENDLY_NAMES[finding.metric] || {
    title: `Tiêu chuẩn ${finding.metric}`,
    hint: "",
  };
  return {
    title: metricInfo.title,
    whereName,
    detail: finding.detail,
    severity: finding.severity,
  };
}
