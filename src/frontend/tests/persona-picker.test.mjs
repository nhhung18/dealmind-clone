import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { test } from "node:test";
import vm from "node:vm";
import ts from "typescript";

const module = { exports: {} };
vm.runInNewContext(ts.transpileModule(readFileSync(new URL("../components/app/trainee/PersonaPicker.tsx", import.meta.url), "utf8"), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX },
}).outputText, { module, exports: module.exports, require: createRequire(import.meta.url) });
const Picker = module.exports.default;
const axes = { behavior_style: ["Dè dặt", "Nóng tính", "Phân tích", "Cả tin"],
  buying_intent: ["Thăm dò", "Đang so sánh", "Sẵn sàng chốt"], primary_objection: ["Quan tâm giá", "Quan tâm pháp lý", "Quan tâm dòng tiền"] };
const personas = axes.behavior_style.flatMap((behavior_style, s) => axes.buying_intent.flatMap((buying_intent, i) => axes.primary_objection.map((primary_objection, o) => ({
  id: `${s}-${i}-${o}`, name: `${behavior_style} · ${buying_intent} · ${primary_objection}`, description: `Hồ sơ ${s}-${i}-${o}`,
  matrix: { behavior_style, buying_intent, primary_objection }, primary_objection, traits: { behavior_style, buying_intent, background: "Gia đình trẻ", xung_ho: "anh – em" },
}))));
const legacy = { id: "legacy", name: "Khách cũ", description: "Giữ hồ sơ cũ", matrix: null };
function nodes(node) {
  if (Array.isArray(node)) return node.flatMap(nodes);
  if (!node || typeof node !== "object") return [];
  return [node, ...nodes(node.props?.children)];
}
function text(node) {
  if (Array.isArray(node)) return node.map(text).join(" ");
  return node && typeof node === "object" ? text(node.props?.children) : String(node ?? "");
}

test("compact picker has five quick choices and reaches all 36 through three axes", () => {
  let value = personas[0].id;
  const render = () => Picker({ personas: [...personas, legacy], value, onChange: (id) => { value = id; } });
  assert.equal(nodes(render()).filter((n) => n.type === "button").length, 5); // 4 presets + random.
  assert.equal(nodes(render()).filter((n) => n.type === "select").length, 4); // Three axes + legacy.
  for (const target of personas) {
    for (const [field, label] of [["behavior_style", "Phong cách"], ["buying_intent", "Ý định mua"], ["primary_objection", "Mối quan tâm chính"]]) {
      nodes(render()).find((n) => n.type === "select" && n.props["aria-label"] === label)
        .props.onChange({ target: { value: target.matrix[field] } });
    }
    assert.equal(value, target.id);
    assert.match(text(render()), new RegExp(target.description));
    assert.equal(personas.filter((p) => text(render()).includes(p.description)).length, 1);
  }
  nodes(render()).find((n) => n.type === "button" && text(n).includes("Khách ngẫu nhiên")).props.onClick();
  assert.notEqual(value, personas.at(-1).id);
  assert.ok(personas.some((p) => p.id === value));
  nodes(render()).find((n) => n.type === "select" && n.props["aria-label"] === "Chân dung khác").props.onChange({ target: { value: "legacy" } });
  assert.equal(value, "legacy");
  assert.match(text(render()), /Giữ hồ sơ cũ/);
});

test("locked picker blocks all selection; unavailable combinations are disabled", () => {
  const changes = [];
  const locked = Picker({ personas, value: "0-0-0", onChange: (id) => changes.push(id), disabled: true });
  for (const node of nodes(locked).filter((n) => ["select", "button"].includes(n.type))) {
    assert.equal(node.props.disabled, true);
    node.props.onClick?.();
    node.props.onChange?.({ target: { value: "Nóng tính" } });
  }
  assert.deepEqual(changes, []);
  const tree = Picker({ personas: personas.filter((p) => p.id !== "1-0-0"), value: "0-0-0", onChange: (id) => changes.push(id) });
  const style = nodes(tree).find((n) => n.type === "select" && n.props["aria-label"] === "Phong cách");
  assert.equal(nodes(style).find((n) => n.type === "option" && n.props.value === "Nóng tính").props.disabled, true);
  style.props.onChange({ target: { value: "Nóng tính" } });
  assert.deepEqual(changes, []);
});
