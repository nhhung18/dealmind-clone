import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";
import ts from "typescript";

const options = { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX };
const source = readFileSync(new URL("../components/app/trainee/PreCallBriefing.tsx", import.meta.url), "utf8");
const TARGET = { scenario_id: "6f1c2a7e-1111-4222-8333-444455556666", project_id: "P1",
  persona_id: "0b6e8f8a-1111-4222-8333-444455556666", session_date: "2026-10-15" };
const CARD = {
  tree_version: "v1", persona_key: "gia:nong_tinh", generated_by: "llm", warnings: ["[C008] hết hiệu lực từ 25/09/2026, không đưa lên tờ phao."],
  customer_radar: { name: "Chị Hà", xung_ho: "chị", badge: "Nóng tính · hay ngắt lời", badge_tone: "flag", buy_readiness: 0.5,
    readiness_label: "Đang so sánh", personality: "Nói nhanh, ghét vòng vo", pain_point: "Sợ tổng tiền quá sức",
    tactic_tip: "Trả lời thẳng, có số ngay", core_tactic: "Ghi nhận rồi đưa số ngay" },
  must_remember_numbers: [
    { claim_id: "C004", topic: "tai_chinh_vay", group: "tai_chinh", label: "Vay tối đa", value: "70% · 24 tháng",
      claim_text: "Ngân hàng liên kết hỗ trợ vay tối đa 70 phần trăm giá trị căn hộ, ân hạn gốc 24 tháng", node_ids: ["N031"], focus: true },
    { claim_id: "C003", topic: "phap_ly", group: "phap_ly", label: "Sổ hồng", value: "quý 4 năm 2027",
      claim_text: "Sổ hồng dự kiến bàn giao quý 4 năm 2027, chưa có cam kết chính thức", node_ids: ["N021"], focus: false },
  ],
  objection_cheatsheet: [{ edge_id: "E011", topic: "chinh_sach_gia", opening: "Giá này cao quá em ơi", customer_says: "Bên kia rẻ hơn mà",
    node_id: "N012", must_cite: ["C004"], key_points: [
      { step: "ghi_nhan", text: "Ghi nhận khách thấy đắt, đừng cãi ngay", claim_id: null, value: null },
      { step: "du_kien", text: "Ngân hàng liên kết hỗ trợ vay tối đa 70 phần trăm giá trị căn hộ, ân hạn gốc 24 tháng", claim_id: "C004", value: "70% · 24 tháng" },
      { step: "tranh", text: "Không hứa thời điểm ra sổ", claim_id: null, value: null },
    ] }],
  red_lines: [
    { kind: "claim", text: "Chủ đầu tư có chương trình cho thuê lại 8 phần trăm mỗi năm", claim_id: "C007", node_id: null },
    { kind: "phrase", text: "cam kết ra sổ", claim_id: null, node_id: null },
  ],
};

const ok = (card) => ({ status: "available", decided_by: "project", message: "Có tài liệu hỗ trợ cho cuộc gọi này.", card });

// Một vm cho mỗi test: cache tờ phao trong module là riêng của test đó.
function setup(replies) {
  const calls = [];
  const module = { exports: {} };
  const instances = [];
  const react = {
    useState(initial) {
      const me = react.current, i = me.cursor++;
      me.hooks[i] ??= { value: typeof initial === "function" ? initial() : initial };
      return [me.hooks[i].value, (value) => { me.hooks[i].value = typeof value === "function" ? value(me.hooks[i].value) : value; }];
    },
    useEffect(fn, deps) {
      const me = react.current, i = me.cursor++, previous = me.hooks[i];
      if (!previous || deps.some((value, j) => value !== previous.deps[j])) {
        previous?.cleanup?.();
        me.hooks[i] = { deps };
        me.effects.push(() => { me.hooks[i].cleanup = fn(); });
      }
    },
  };
  const jsx = (type, props) => ({ type, props });
  vm.runInNewContext(ts.transpileModule(source, { compilerOptions: options }).outputText, {
    module, exports: module.exports, AbortController, Map, JSON, Math,
    fetch: async (url, init) => { calls.push({ url, ...init }); return replies.shift()(); },
    require(name) {
      if (name === "react") return react;
      if (name === "react/jsx-runtime") return { jsx, jsxs: jsx, Fragment: "fragment" };
      if (name === "lucide-react") return new Proxy({}, { get: (_, key) => `icon-${String(key)}` });
      if (name === "@/lib/quota") return { reportQuotaError() {} };
      throw new Error(name);
    },
  });
  function mount(props) {
    const me = { hooks: [], effects: [], cursor: 0, tree: null };
    const render = () => {
      me.cursor = 0; react.current = me; me.tree = module.exports.default(props);
      me.effects.splice(0).forEach((fn) => fn());
      return me.tree;
    };
    const settle = async () => { for (let i = 0; i < 5; i++) { await new Promise(setImmediate); render(); } };
    instances.push(me);
    render();
    return { render, settle, tree: () => me.tree, text: () => text(me.tree), nodes: () => nodes(me.tree) };
  }
  return { calls, mount };
}

function expand(node) { return node && typeof node === "object" && typeof node.type === "function" ? expand(node.type(node.props)) : node; }
function nodes(node) {
  node = expand(node);
  if (Array.isArray(node)) return node.flatMap(nodes);
  if (!node || typeof node !== "object") return [];
  return [node, ...nodes(node.props?.children ?? null)];
}
function text(node) {
  node = expand(node);
  if (Array.isArray(node)) return node.map(text).join("");
  if (node && typeof node === "object") return text(node.props?.children ?? null);
  return typeof node === "string" || typeof node === "number" ? String(node) : "";
}

test("battlecard asks for the session's own target and shows four scannable blocks from backend data only", async () => {
  const s = setup([() => Response.json(ok(CARD))]);
  const pinned = [];
  const full = s.mount({ target: TARGET, pinAllowed: true, pinned: true, onPinnedChange: (v) => pinned.push(v) });
  assert.match(full.text(), /Đang tải tài liệu hỗ trợ/);
  await full.settle();
  assert.equal(s.calls.length, 1);
  assert.equal(s.calls[0].url, "/api/practice-chat/briefing");
  assert.equal(s.calls[0].method, "POST");
  assert.deepEqual(JSON.parse(s.calls[0].body), TARGET);
  const shown = full.text();
  for (const part of ["Hồ sơ đối kháng", "Con số sống còn", "Phao xử lý từ chối", "Vùng cấm", "Nóng tính · hay ngắt lời",
    "70% · 24 tháng", "[C004]", "Nếu khách nói: “Bên kia rẻ hơn mà”", "Sau câu mở: “Giá này cao quá em ơi”",
    "Không hứa: Chủ đầu tư", "«cam kết ra sổ»", "tối đa 40 điểm", "Có tài liệu hỗ trợ · AI viết lời, số do hệ thống đối chiếu"]) {
    assert.ok(shown.includes(part), `missing ${part}`);
  }
  const meter = full.nodes().find((n) => n.props?.role === "meter");
  assert.equal(meter.props["aria-valuenow"], 50);
  const pin = full.nodes().find((n) => n.type === "input" && n.props.type === "checkbox");
  assert.equal(pin.props.checked, true);
  pin.props.onChange({ target: { checked: false } });
  assert.deepEqual(pinned, [false]);

  // Bản ghim khi đang gọi dùng lại đúng tờ phao đã tải: chỉ con số và vùng cấm, không thẻ giằng co
  let closed = 0;
  const pocket = s.mount({ target: TARGET, variant: "pocket", onClose: () => closed++ });
  await pocket.settle();
  assert.equal(s.calls.length, 1);
  const compact = pocket.text();
  assert.ok(compact.includes("70% · 24 tháng") && compact.includes("[C003]") && compact.includes("Không hứa: Chủ đầu tư"));
  assert.ok(!compact.includes("Bên kia rẻ hơn mà") && !compact.includes("Hồ sơ đối kháng"));
  pocket.nodes().find((n) => n.type === "button" && n.props["aria-label"] === "Ẩn tờ phao").props.onClick();
  assert.equal(closed, 1);
});

test("load failure is explicit with a retry, solo mode has no pin, and no target sends nothing", async () => {
  const s = setup([
    () => Response.json({ error: "Kịch bản này chưa kèm dữ kiện trích từ tài liệu." }, { status: 422 }),
    () => Response.json(ok({ ...CARD, generated_by: "code", warnings: [] })),
  ]);
  const view = s.mount({ target: TARGET, pinAllowed: false });
  await view.settle();
  const failed = view.text();
  assert.match(failed, /chưa kèm dữ kiện/);
  assert.ok(!failed.includes("Con số sống còn") && !failed.includes("70%"));
  view.nodes().find((n) => n.type === "button" && text(n).includes("Thử lại")).props.onClick();
  await view.settle();
  assert.equal(s.calls.length, 2);
  assert.match(view.text(), /bản hệ thống dựng từ kịch bản/);
  assert.match(view.text(), /70% · 24 tháng/);
  assert.match(view.text(), /Chế độ tự lực: tờ phao ẩn khi bắt đầu gọi/);
  assert.ok(!view.nodes().some((n) => n.type === "input"));

  const empty = s.mount({ target: null });
  await empty.settle();
  assert.equal(empty.tree(), null);
  assert.equal(s.calls.length, 2);
});

test("a switched-off or data-less scenario shows a clear notice, no battlecard, no pin and no pocket", async () => {
  for (const [status, decided_by, message, badge] of [
    ["disabled", "project", "Trưởng nhóm đã tắt tài liệu hỗ trợ cho dự án này. Hãy luyện bằng kiến thức dự án của bạn.", "Không có tài liệu hỗ trợ"],
    ["no_data", "default", "Kịch bản này chưa kèm dữ kiện trích từ tài liệu nên chưa có tài liệu hỗ trợ.", "Chưa có tài liệu hỗ trợ"],
  ]) {
    const s = setup([() => Response.json({ status, decided_by, message, card: null })]);
    const statuses = [];
    const view = s.mount({ target: TARGET, pinAllowed: true, pinned: true, onStatus: (v) => statuses.push(v) });
    await view.settle();
    const shown = view.text();
    assert.ok(shown.includes(message) && shown.includes(badge), shown);
    assert.ok(!shown.includes("Con số sống còn") && !shown.includes("Ghim tờ phao"));
    assert.ok(!view.nodes().some((n) => n.type === "input" || n.props?.role === "alert"));
    assert.deepEqual(statuses, ["loading", status]);
    const pocket = s.mount({ target: TARGET, variant: "pocket" });
    await pocket.settle();
    assert.equal(pocket.tree(), null);
    assert.equal(s.calls.length, 1);
  }
});
