"use client";

import React, { useRef, useState, useCallback, useEffect, useMemo } from "react";
import type {
  GateReport,
  HealthFilter,
  NodeKind,
  RoleFilter,
  ScenarioTree,
  TreeLayout,
} from "./types";
import { ScenarioNodeCard } from "./ScenarioNodeCard";
import { CanvasControls } from "./CanvasControls";
import {
  calculateTreeLayout,
  calculateTreeStatistics,
  generateEdgePath,
  getConnectedPath,
  getDescendantNodeIds,
  getNodeHealth,
  isNodeMatchedByFilter,
  truncate,
} from "./utils";
import {
  Plus,
  Sparkles,
  Compass,
  Info,
  ChevronUp,
  ChevronDown,
  CheckCircle2,
  AlertTriangle,
  AlertCircle,
  ArrowUpRight,
  ArrowDownRight,
} from "lucide-react";

interface TreeCanvasProps {
  tree: ScenarioTree | null;
  selectedNodeId: string | null;
  selectedEdgeId: string | null;
  collapsedSubtrees: Set<string>;
  onSelectNode: (nodeId: string | null) => void;
  onSelectEdge: (edgeId: string | null) => void;
  onToggleCollapse: (nodeId: string) => void;
  onAddNode: () => void;
  onOpenDocModal: () => void;
  onAddBranch: (id: string) => void;
  onMoveNode: (id: string, position: { x: number; y: number }) => void;
  onAutoLayout: () => void;
  onCollapseAll?: () => void;
  onExpandAll?: () => void;
  gateReport?: GateReport | null;
}

export function TreeCanvas({
  tree,
  selectedNodeId,
  selectedEdgeId,
  collapsedSubtrees,
  onSelectNode,
  onSelectEdge,
  onToggleCollapse,
  onAddNode,
  onOpenDocModal,
  onAddBranch,
  onMoveNode,
  onAutoLayout,
  onCollapseAll,
  onExpandAll,
  gateReport,
}: TreeCanvasProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [expandedNodes, setExpandedNodes] = useState(new Set<string>());
  const [dragPosition, setDragPosition] = useState<{ id: string; x: number; y: number } | null>(null);
  const dragRef = useRef<{ id: string; startX: number; startY: number; x: number; y: number; nextX: number; nextY: number } | null>(null);

  // View state: zoom scale (k) and pan offset (x, y)
  const [view, setView] = useState({ k: 0.9, x: 40, y: 40 });
  const [isPanning, setIsPanning] = useState(false);
  const panStartRef = useRef({ x: 0, y: 0, viewX: 0, viewY: 0 });

  // Floating controls toggles
  const [showEdgeLabels, setShowEdgeLabels] = useState(true);
  const [showMinimap, setShowMinimap] = useState(true);
  const [showLegend, setShowLegend] = useState(true);

  // Multi-criteria Filtering State
  const [searchQuery, setSearchQuery] = useState("");
  const [filterRole, setFilterRole] = useState<RoleFilter>("all");
  const [filterHealth, setFilterHealth] = useState<HealthFilter>("all");
  const [filterKind, setFilterKind] = useState<NodeKind | "all">("all");
  const [currentMatchIndex, setCurrentMatchIndex] = useState(0);
  const [currentProblemIndex, setCurrentProblemIndex] = useState(0);

  // Statistics calculation for the tree
  const statistics = useMemo(
    () => calculateTreeStatistics(tree, gateReport),
    [tree, gateReport]
  );

  // Layout calculation
  const layout = useMemo<TreeLayout | null>(() => {
    if (!tree || tree.nodes.length === 0) return null;
    const result = calculateTreeLayout(tree, collapsedSubtrees, expandedNodes);
    if (dragPosition && result.nodes[dragPosition.id]) {
      result.nodes[dragPosition.id] = {
        ...result.nodes[dragPosition.id],
        x: dragPosition.x,
        y: dragPosition.y,
      };
    }
    return result;
  }, [tree, collapsedSubtrees, expandedNodes, dragPosition]);

  // Connected flow path for the selected node (ancestors, descendants, path edges)
  const connectedPath = useMemo(
    () => getConnectedPath(selectedNodeId, tree),
    [selectedNodeId, tree]
  );

  const selectedEdge = useMemo(
    () => tree?.edges.find((e) => e.id === selectedEdgeId) || null,
    [tree, selectedEdgeId]
  );

  // Multi-filter matching
  const isFilterActive =
    searchQuery.trim().length > 0 ||
    filterRole !== "all" ||
    filterHealth !== "all" ||
    filterKind !== "all";

  const matchedNodeIds = useMemo(() => {
    if (!tree) return [];
    if (!isFilterActive) return tree.nodes.map((n) => n.id);

    return tree.nodes
      .filter((node) => {
        if (filterKind !== "all" && node.kind !== filterKind) return false;
        return isNodeMatchedByFilter(node, tree, {
          query: searchQuery,
          role: filterRole,
          health: filterHealth,
          gateReport,
        });
      })
      .map((n) => n.id);
  }, [tree, isFilterActive, filterKind, searchQuery, filterRole, filterHealth, gateReport]);

  const matchedNodeIdsSet = useMemo(
    () => new Set(matchedNodeIds),
    [matchedNodeIds]
  );

  // Problematic nodes (errors & warnings)
  const problemNodeIds = useMemo(() => {
    if (!tree) return [];
    return tree.nodes
      .filter((n) => {
        const h = getNodeHealth(n, tree, gateReport);
        return h.status === "error" || h.status === "warning";
      })
      .map((n) => n.id);
  }, [tree, gateReport]);

  // Focus view on a specific node coordinates
  const focusOnNode = useCallback(
    (nodeId: string) => {
      if (!layout || !layout.nodes[nodeId] || !containerRef.current) return;
      const rect = containerRef.current.getBoundingClientRect();
      const nodePos = layout.nodes[nodeId];
      const targetX = rect.width / 2 - (nodePos.x + nodePos.width / 2) * view.k;
      const targetY = rect.height / 2 - (nodePos.y + nodePos.height / 2) * view.k;
      setView((prev) => ({ ...prev, x: targetX, y: targetY }));
    },
    [layout, view.k]
  );

  // Cycle through search matches
  const handleNextMatch = () => {
    if (matchedNodeIds.length === 0) return;
    const nextIdx = (currentMatchIndex + 1) % matchedNodeIds.length;
    setCurrentMatchIndex(nextIdx);
    const targetId = matchedNodeIds[nextIdx];
    onSelectNode(targetId);
    focusOnNode(targetId);
  };

  const handlePrevMatch = () => {
    if (matchedNodeIds.length === 0) return;
    const prevIdx =
      (currentMatchIndex - 1 + matchedNodeIds.length) % matchedNodeIds.length;
    setCurrentMatchIndex(prevIdx);
    const targetId = matchedNodeIds[prevIdx];
    onSelectNode(targetId);
    focusOnNode(targetId);
  };

  // Jump to root node
  const handleJumpToRoot = useCallback(() => {
    const rootId = tree?.root || tree?.nodes[0]?.id;
    if (rootId) {
      onSelectNode(rootId);
      focusOnNode(rootId);
    }
  }, [tree, onSelectNode, focusOnNode]);

  // Jump to next problem node
  const handleJumpToNextIssue = useCallback(() => {
    if (problemNodeIds.length === 0) return;
    const nextIdx = (currentProblemIndex + 1) % problemNodeIds.length;
    setCurrentProblemIndex(nextIdx);
    const targetId = problemNodeIds[nextIdx];
    onSelectNode(targetId);
    focusOnNode(targetId);
  }, [problemNodeIds, currentProblemIndex, onSelectNode, focusOnNode]);

  // Zoom handlers
  const handleZoomIn = () => {
    setView((v) => ({ ...v, k: Math.min(2.5, v.k * 1.2) }));
  };

  const handleZoomOut = () => {
    setView((v) => ({ ...v, k: Math.max(0.08, v.k * 0.8) }));
  };

  const handleFitScreen = useCallback(() => {
    if (!layout || !containerRef.current) return;
    const rect = containerRef.current.getBoundingClientRect();
    const nodes = Object.values(layout.nodes);
    if (!nodes.length) return;
    const left = Math.min(...nodes.map((n) => n.x));
    const top = Math.min(...nodes.map((n) => n.y));
    const width = Math.max(...nodes.map((n) => n.x + n.width)) - left;
    const height = Math.max(...nodes.map((n) => n.y + n.height)) - top;
    const k = Math.min(
      1.2,
      Math.max(0.08, Math.min((rect.width - 100) / width, (rect.height - 140) / height))
    );
    setView({
      k,
      x: (rect.width - width * k) / 2 - left * k,
      y: (rect.height - height * k) / 2 - top * k - 20,
    });
  }, [layout]);

  // Pan via mouse/pointer drag
  const handlePointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    const target = e.target as HTMLElement;
    if (
      e.button !== 0 ||
      target.closest("article, button, input, select, path, foreignObject") ||
      target.closest(".canvas-control") ||
      target.closest("aside")
    ) {
      return;
    }
    setIsPanning(true);
    panStartRef.current = {
      x: e.clientX,
      y: e.clientY,
      viewX: view.x,
      viewY: view.y,
    };
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    const drag = dragRef.current;
    if (drag) {
      drag.nextX = Math.min(100000, Math.max(0, drag.x + (e.clientX - drag.startX) / view.k));
      drag.nextY = Math.min(100000, Math.max(0, drag.y + (e.clientY - drag.startY) / view.k));
      setDragPosition({ id: drag.id, x: drag.nextX, y: drag.nextY });
      return;
    }
    if (!isPanning) return;
    const dx = e.clientX - panStartRef.current.x;
    const dy = e.clientY - panStartRef.current.y;
    setView((v) => ({
      ...v,
      x: panStartRef.current.viewX + dx,
      y: panStartRef.current.viewY + dy,
    }));
  };

  const handlePointerUp = (e: React.PointerEvent<HTMLDivElement>) => {
    const drag = dragRef.current;
    if (drag) {
      dragRef.current = null;
      setDragPosition(null);
      if (e.type !== "pointercancel" && (drag.nextX !== drag.x || drag.nextY !== drag.y)) {
        onMoveNode(drag.id, { x: drag.nextX, y: drag.nextY });
      }
      return;
    }
    if (isPanning) {
      setIsPanning(false);
      try {
        (e.currentTarget as HTMLElement).releasePointerCapture(e.pointerId);
      } catch {}
    }
  };

  // Wheel zoom
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    const handleWheel = (e: WheelEvent) => {
      if ((e.target as HTMLElement).closest("[data-canvas-scroll], .canvas-control")) {
        e.stopPropagation();
        return;
      }
      e.preventDefault();
      e.stopPropagation();
      const rect = container.getBoundingClientRect();
      const mouseX = e.clientX - rect.left;
      const mouseY = e.clientY - rect.top;
      const zoomFactor = Math.exp(-Math.max(-80, Math.min(80, e.deltaY)) * 0.004);
      setView((view) => {
        const newK = Math.min(2.5, Math.max(0.08, view.k * zoomFactor));
        return {
          k: newK,
          x: mouseX - (mouseX - view.x) * (newK / view.k),
          y: mouseY - (mouseY - view.y) * (newK / view.k),
        };
      });
    };
    container.addEventListener("wheel", handleWheel, { passive: false });
    return () => container.removeEventListener("wheel", handleWheel);
  }, [tree?.id]);

  // Auto fit on initial load
  useEffect(() => {
    if (tree && tree.nodes.length > 0) {
      handleFitScreen();
    }
  }, [tree?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  // Empty state rendering
  if (!tree || tree.nodes.length === 0) {
    return (
      <div className="relative flex h-full w-full items-center justify-center bg-canvas p-6">
        <div className="max-w-md rounded-2xl border border-line bg-paper p-8 text-center shadow-card">
          <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-soft text-blue border border-blue-edge">
            <Compass className="h-7 w-7" />
          </div>
          <h2 className="font-display text-lg font-bold text-ink">
            Kịch bản chưa có bước nào
          </h2>
          <p className="mt-2 text-xs text-muted leading-relaxed">
            Bắt đầu tạo cây kịch bản phân nhánh bằng cách thêm bước mở đầu hoặc sinh
            cây tự động từ tài liệu dự án với AI.
          </p>

          <div className="mt-6 flex flex-col gap-2.5 sm:flex-row sm:justify-center">
            <button
              type="button"
              onClick={onAddNode}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-blue px-4 py-2.5 text-xs font-semibold text-paper hover:bg-blue-hi shadow-sm transition-colors"
            >
              <Plus className="h-4 w-4" />
              Thêm bước mở đầu
            </button>
            <button
              type="button"
              onClick={onOpenDocModal}
              className="inline-flex items-center justify-center gap-2 rounded-xl border border-line bg-paper px-4 py-2.5 text-xs font-semibold text-ink2 hover:bg-mist transition-colors"
            >
              <Sparkles className="h-4 w-4 text-blue" />
              Sinh cây từ tài liệu
            </button>
          </div>
        </div>
      </div>
    );
  }

  // Pre-calculate edge grouping for smart non-overlapping port offsets
  const sourceEdgeMap = new Map<string, string[]>();
  const targetEdgeMap = new Map<string, string[]>();
  for (const edge of tree.edges) {
    if (!sourceEdgeMap.has(edge.source)) sourceEdgeMap.set(edge.source, []);
    sourceEdgeMap.get(edge.source)!.push(edge.id);

    if (!targetEdgeMap.has(edge.target)) targetEdgeMap.set(edge.target, []);
    targetEdgeMap.get(edge.target)!.push(edge.id);
  }

  const isAnyNodeOrEdgeSelected = Boolean(selectedNodeId || selectedEdgeId);

  return (
    <div
      ref={containerRef}
      role="region"
      aria-label="Cây kịch bản hội thoại"
      onPointerDown={handlePointerDown}
      onPointerMove={handlePointerMove}
      onPointerUp={handlePointerUp}
      onPointerCancel={handlePointerUp}
      style={{
        backgroundImage: `radial-gradient(circle, var(--dm-line) 1px, transparent 1px)`,
        backgroundSize: "24px 24px",
      }}
      className={`relative h-full min-h-0 w-full touch-none overscroll-none overflow-hidden bg-canvas ${
        isPanning ? "cursor-grabbing" : "cursor-grab"
      }`}
    >
      {/* Zoomable & Pannable Canvas World Container */}
      <div
        style={{
          transform: `translate3d(${view.x}px, ${view.y}px, 0) scale(${view.k})`,
          transformOrigin: "0 0",
          width: `${layout?.canvasWidth || 1600}px`,
          height: `${layout?.canvasHeight || 1000}px`,
        }}
        className="pointer-events-auto absolute left-0 top-0"
      >
        {/* SVG Connection Layer */}
        <svg
          aria-label="Các nhánh hội thoại"
          className="pointer-events-none absolute left-0 top-0 h-full w-full overflow-visible"
        >
          <defs>
            <marker
              id="edge-arrow"
              viewBox="0 0 10 10"
              refX="8"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto"
            >
              <path d="M 0 1 L 9 5 L 0 9 z" fill="var(--dm-muted)" />
            </marker>
            <marker
              id="edge-arrow-active"
              viewBox="0 0 10 10"
              refX="8"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto"
            >
              <path d="M 0 1 L 9 5 L 0 9 z" fill="var(--dm-blue)" />
            </marker>
            <marker
              id="edge-arrow-path"
              viewBox="0 0 10 10"
              refX="8"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto"
            >
              <path d="M 0 1 L 9 5 L 0 9 z" fill="var(--dm-accent)" />
            </marker>
          </defs>

          {/* Render Connections */}
          {layout &&
            tree.edges.map((edge) => {
              const src = layout.nodes[edge.source];
              const tgt = layout.nodes[edge.target];
              if (!src || !tgt) return null;

              const isEdgeSelected = selectedEdgeId === edge.id;
              const isPathEdge =
                connectedPath.pathEdgeIds.has(edge.id) ||
                (selectedEdgeId === edge.id);
              const isSpan = layout.spanEdges.has(edge.id);

              const sEdges = sourceEdgeMap.get(edge.source) || [];
              const tEdges = targetEdgeMap.get(edge.target) || [];

              const { d, labelX, labelY } = generateEdgePath(src, tgt, {
                sourceIndex: sEdges.indexOf(edge.id),
                sourceTotal: sEdges.length,
                targetIndex: tEdges.indexOf(edge.id),
                targetTotal: tEdges.length,
              });

              const saidExample =
                edge.examples[0] || edge.condition || edge.intent;
              const shortCustomerText = truncate(saidExample, 24);

              // Dim edges if another node/edge is selected and this edge is not in flow path
              const isEdgeDimmed =
                isAnyNodeOrEdgeSelected && !isEdgeSelected && !isPathEdge;

              return (
                <g
                  key={edge.id}
                  className={`group transition-opacity duration-200 ${
                    isEdgeDimmed ? "opacity-25" : "opacity-100"
                  }`}
                >
                  {/* Background thicker hit path */}
                  <path
                    d={d}
                    fill="none"
                    stroke="transparent"
                    strokeWidth="20"
                    className="cursor-pointer pointer-events-stroke"
                    onClick={(e) => {
                      e.stopPropagation();
                      onSelectEdge(edge.id);
                    }}
                  />

                  {/* Visual Connection line */}
                  <path
                    d={d}
                    fill="none"
                    markerEnd={
                      isEdgeSelected
                        ? "url(#edge-arrow-active)"
                        : isPathEdge
                        ? "url(#edge-arrow-path)"
                        : "url(#edge-arrow)"
                    }
                    stroke={
                      isEdgeSelected
                        ? "var(--dm-blue)"
                        : isPathEdge
                        ? "var(--dm-accent)"
                        : isSpan
                        ? "var(--dm-line)"
                        : "var(--dm-slate-edge)"
                    }
                    strokeWidth={
                      isEdgeSelected ? 3 : isPathEdge ? 2.5 : 1.8
                    }
                    strokeDasharray={
                      isSpan && !isPathEdge && !isEdgeSelected ? undefined : isSpan ? undefined : "5 4"
                    }
                    className={`transition-all duration-200 ${
                      isPathEdge
                        ? "stroke-accent"
                        : "group-hover:stroke-blue"
                    }`}
                  />

                  {/* Customer speech label pill */}
                  {showEdgeLabels && (
                    <foreignObject
                      x={labelX - 90}
                      y={labelY - 13}
                      width={180}
                      height={26}
                      className="overflow-visible pointer-events-auto"
                    >
                      <button
                        type="button"
                        aria-label={`Lời khách: "${saidExample}"`}
                        onClick={(e) => {
                          e.stopPropagation();
                          onSelectEdge(edge.id);
                        }}
                        title={`Câu khách nói: "${saidExample}"`}
                        className={`mx-auto flex h-6 max-w-full items-center justify-center truncate rounded-full border px-2.5 text-[10px] font-medium shadow-sm transition-all hover:scale-105 ${
                          isEdgeSelected
                            ? "border-warn bg-warn text-paper font-semibold shadow-md"
                            : isPathEdge
                            ? "border-accent bg-paper text-accent font-semibold ring-1 ring-accent/30"
                            : "border-warn-edge bg-warn-soft/90 text-warn hover:border-warn hover:bg-warn-soft"
                        }`}
                      >
                        «{shortCustomerText}»
                      </button>
                    </foreignObject>
                  )}
                </g>
              );
            })}
        </svg>

        {/* HTML Node Cards Layer */}
        {layout &&
          tree.nodes.map((node) => {
            const coords = layout.nodes[node.id];
            if (!coords) return null;

            const isSelected = selectedNodeId === node.id;
            const isOrphan = layout.orphans.has(node.id);

            const incomingCount = tree.edges.filter(
              (e) => e.target === node.id
            ).length;
            const outgoingCount = tree.edges.filter(
              (e) => e.source === node.id
            ).length;

            const isAncestor =
              connectedPath.ancestorNodeIds.has(node.id) ||
              (selectedEdge ? node.id === selectedEdge.source : false);
            const isDescendant =
              connectedPath.descendantNodeIds.has(node.id) ||
              (selectedEdge ? node.id === selectedEdge.target : false);

            const isMatched = matchedNodeIdsSet.has(node.id);

            // Node dimming logic
            let isDimmed = false;
            if (isFilterActive && !isMatched) {
              isDimmed = true;
            } else if (
              isAnyNodeOrEdgeSelected &&
              !isSelected &&
              !isAncestor &&
              !isDescendant
            ) {
              isDimmed = true;
            }

            const isCollapsed = collapsedSubtrees.has(node.id);
            const collapsedChildCount = isCollapsed
              ? getDescendantNodeIds(node.id, tree).size
              : 0;

            return (
              <ScenarioNodeCard
                key={node.id}
                node={node}
                claims={tree.claims}
                tree={tree}
                gateReport={gateReport}
                coords={coords}
                isSelected={isSelected}
                isOrphan={isOrphan}
                hasIssues={isOrphan || (outgoingCount === 0 && !node.is_terminal)}
                incomingCount={incomingCount}
                outgoingCount={outgoingCount}
                isAncestor={isAncestor}
                isDescendant={isDescendant}
                isDimmed={isDimmed}
                isMatchedByFilter={isFilterActive && isMatched}
                isCollapsed={isCollapsed}
                collapsedChildCount={collapsedChildCount}
                onToggleCollapse={onToggleCollapse}
                onSelect={(id) => onSelectNode(id)}
                onAddBranch={onAddBranch}
                expanded={expandedNodes.has(node.id)}
                onExpand={(id) =>
                  setExpandedNodes((current) => {
                    const next = new Set(current);
                    if (next.has(id)) next.delete(id);
                    else next.add(id);
                    return next;
                  })
                }
                onDragStart={(event, id) => {
                  if (event.button !== 0) return;
                  event.preventDefault();
                  event.stopPropagation();
                  event.currentTarget.setPointerCapture(event.pointerId);
                  dragRef.current = {
                    id,
                    startX: event.clientX,
                    startY: event.clientY,
                    x: coords.x,
                    y: coords.y,
                    nextX: coords.x,
                    nextY: coords.y,
                  };
                }}
                onNudge={(id, dx, dy) =>
                  onMoveNode(id, {
                    x: Math.min(100000, Math.max(0, coords.x + dx)),
                    y: Math.min(100000, Math.max(0, coords.y + dy)),
                  })
                }
              />
            );
          })}
      </div>

      {/* Persistent Accessible Legend (Top Right) */}
      <div className="canvas-control absolute right-4 top-4 z-20 pointer-events-auto max-w-[280px]">
        <div className="rounded-xl border border-line bg-paper/95 p-3 shadow-card backdrop-blur-md">
          <div className="flex items-center justify-between gap-2 border-b border-line pb-1.5">
            <span className="flex items-center gap-1.5 text-xs font-bold text-ink">
              <Info className="h-3.5 w-3.5 text-blue" />
              Chú giải kịch bản
            </span>
            <button
              type="button"
              onClick={() => setShowLegend(!showLegend)}
              className="rounded p-1 text-muted hover:bg-mist hover:text-ink transition-colors"
              title={showLegend ? "Thu gọn chú giải" : "Mở rộng chú giải"}
            >
              {showLegend ? (
                <ChevronUp className="h-3.5 w-3.5" />
              ) : (
                <ChevronDown className="h-3.5 w-3.5" />
              )}
            </button>
          </div>

          {showLegend && (
            <div className="mt-2 space-y-2.5 text-[11px]">
              {/* Sức khỏe bước (Health status with Dual Visual Cues: Color + Icon + Label) */}
              <div>
                <span className="mb-1 block text-[10px] font-bold uppercase tracking-wider text-muted">
                  Sức khỏe bước
                </span>
                <div className="space-y-1">
                  <div className="flex items-center gap-1.5">
                    <span className="inline-flex items-center gap-0.5 rounded border border-ok-edge bg-ok-soft px-1.5 py-0.5 text-[10px] font-bold text-ok">
                      <CheckCircle2 className="h-2.5 w-2.5" /> Ổn
                    </span>
                    <span className="text-muted">Đạt chuẩn, đủ câu trả lời &amp; dữ kiện</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className="inline-flex items-center gap-0.5 rounded border border-warn-edge bg-warn-soft px-1.5 py-0.5 text-[10px] font-bold text-warn">
                      <AlertTriangle className="h-2.5 w-2.5" /> Xem lại
                    </span>
                    <span className="text-muted">Câu chuẩn ngắn hoặc có cảnh báo</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className="inline-flex items-center gap-0.5 rounded border border-flag-edge bg-flag-soft px-1.5 py-0.5 text-[10px] font-bold text-flag">
                      <AlertCircle className="h-2.5 w-2.5" /> Cần sửa
                    </span>
                    <span className="text-muted">Nút cụt, thiếu câu hoặc sai số liệu</span>
                  </div>
                </div>
              </div>

              {/* Vai trò nhánh (6 Business Roles) */}
              <div>
                <span className="mb-1 block text-[10px] font-bold uppercase tracking-wider text-muted">
                  Vai trò nhánh
                </span>
                <div className="grid grid-cols-2 gap-1 text-[10.5px]">
                  <div className="flex items-center gap-1.5">
                    <span className="h-2 w-2 rounded-full bg-blue shrink-0" />
                    <span className="text-ink">Mở đầu</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className="h-2 w-2 rounded-full bg-accent shrink-0" />
                    <span className="text-ink">Khách hỏi</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className="h-2 w-2 rounded-full bg-blue shrink-0" />
                    <span className="text-ink">Tư vấn</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className="h-2 w-2 rounded-full bg-warn shrink-0" />
                    <span className="text-ink">Phản bác</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className="h-2 w-2 rounded-full bg-ok shrink-0" />
                    <span className="text-ink">Câu chốt</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className="h-2 w-2 rounded-full bg-slate shrink-0" />
                    <span className="text-ink">Từ chối khéo</span>
                  </div>
                </div>
              </div>

              {/* Đường luồng quan hệ */}
              <div>
                <span className="mb-1 block text-[10px] font-bold uppercase tracking-wider text-muted">
                  Luồng quan hệ khi chọn bước
                </span>
                <div className="space-y-1">
                  <div className="flex items-center gap-1.5">
                    <span className="inline-flex items-center gap-0.5 rounded border border-blue-edge bg-blue-soft px-1.5 py-0.5 text-[10px] font-bold text-blue">
                      <ArrowUpRight className="h-2.5 w-2.5" /> Bước trước
                    </span>
                    <span className="text-muted">Bước tiền đề dẫn tới bước này</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className="inline-flex items-center gap-0.5 rounded border border-accent/40 bg-accent/15 px-1.5 py-0.5 text-[10px] font-bold text-accent">
                      <ArrowDownRight className="h-2.5 w-2.5" /> Bước tiếp
                    </span>
                    <span className="text-muted">Bước con phát triển từ bước này</span>
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Floating Canvas Controls Toolbar (Bottom Left) */}
      <button
        type="button"
        onClick={onAutoLayout}
        className="canvas-control absolute left-4 top-4 z-20 rounded-lg border border-line bg-paper px-3 py-2 text-xs font-semibold text-ink shadow-sm hover:bg-mist transition-colors"
      >
        Tự sắp xếp cây
      </button>

      <CanvasControls
        zoom={view.k}
        showEdgeLabels={showEdgeLabels}
        showMinimap={showMinimap}
        searchQuery={searchQuery}
        filterKind={filterKind}
        filterRole={filterRole}
        filterHealth={filterHealth}
        matchedCount={matchedNodeIds.length}
        totalNodesCount={tree.nodes.length}
        currentMatchIndex={currentMatchIndex}
        statistics={statistics}
        onZoomIn={handleZoomIn}
        onZoomOut={handleZoomOut}
        onFitScreen={handleFitScreen}
        onToggleEdgeLabels={setShowEdgeLabels}
        onToggleMinimap={setShowMinimap}
        onSearchChange={(q) => {
          setSearchQuery(q);
          setCurrentMatchIndex(0);
        }}
        onFilterKindChange={setFilterKind}
        onFilterRoleChange={(role) => {
          setFilterRole(role);
          setCurrentMatchIndex(0);
        }}
        onFilterHealthChange={(health) => {
          setFilterHealth(health);
          setCurrentMatchIndex(0);
        }}
        onNextMatch={handleNextMatch}
        onPrevMatch={handlePrevMatch}
        onJumpToRoot={handleJumpToRoot}
        onJumpToNextIssue={handleJumpToNextIssue}
        onCollapseAll={onCollapseAll}
        onExpandAll={onExpandAll}
        collapsedCount={collapsedSubtrees.size}
      />

      {/* Minimap (Bottom Right) with interactive viewport navigation */}
      {showMinimap && layout && (
        <div
          aria-label="Bản đồ thu nhỏ"
          onClick={(e) => {
            const rect = e.currentTarget.getBoundingClientRect();
            const clickX = (e.clientX - rect.left) / rect.width;
            const clickY = (e.clientY - rect.top) / rect.height;
            const targetCanvasX = clickX * layout.canvasWidth;
            const targetCanvasY = clickY * layout.canvasHeight;
            if (containerRef.current) {
              const contRect = containerRef.current.getBoundingClientRect();
              setView((v) => ({
                ...v,
                x: contRect.width / 2 - targetCanvasX * v.k,
                y: contRect.height / 2 - targetCanvasY * v.k,
              }));
            }
          }}
          className="absolute right-6 bottom-6 z-20 h-32 w-48 rounded-xl border border-line bg-paper/90 p-1.5 shadow-card backdrop-blur-md hidden sm:block pointer-events-auto cursor-crosshair"
          title="Nhấp để di chuyển góc nhìn nhanh"
        >
          <div className="relative h-full w-full overflow-hidden rounded-lg bg-canvas">
            {/* Render miniature nodes */}
            {tree.nodes.map((node) => {
              const pos = layout.nodes[node.id];
              if (!pos) return null;
              const miniX = (pos.x / layout.canvasWidth) * 100;
              const miniY = (pos.y / layout.canvasHeight) * 100;
              const isSelected = selectedNodeId === node.id;
              const isAncestor = connectedPath.ancestorNodeIds.has(node.id);
              const isDescendant = connectedPath.descendantNodeIds.has(node.id);

              return (
                <div
                  key={node.id}
                  style={{
                    left: `${miniX}%`,
                    top: `${miniY}%`,
                    width: "8px",
                    height: "5px",
                  }}
                  className={`absolute rounded-[1px] transition-colors ${
                    isSelected
                      ? "bg-blue ring-1 ring-blue z-10"
                      : isAncestor
                      ? "bg-blue ring-1 ring-blue/40"
                      : isDescendant
                      ? "bg-accent ring-1 ring-accent/40"
                      : node.kind === "root"
                      ? "bg-blue"
                      : node.is_terminal
                      ? "bg-ok"
                      : "bg-muted/60"
                  }`}
                />
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
