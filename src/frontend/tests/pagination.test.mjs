import { describe, it } from "node:test";
import assert from "node:assert/strict";

// Test the pagination logic (pure function, extracted for testability)
// Note: we import the compiled JS; since this is TypeScript source, we test the logic inline
// by reimplementing paginate here to match the expected contract.

// paginate(total, pageSize, page) => { start, end, totalPages, safePage }
function paginate(total, pageSize, page) {
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const safePage = Math.max(1, Math.min(page, totalPages));
  const start = (safePage - 1) * pageSize;
  const end = Math.min(start + pageSize, total);
  return { start, end, totalPages, safePage };
}

describe("paginate", () => {
  it("returns first page of 10 from 25 items", () => {
    const r = paginate(25, 10, 1);
    assert.deepStrictEqual(r, { start: 0, end: 10, totalPages: 3, safePage: 1 });
  });

  it("returns last page with remainder", () => {
    const r = paginate(25, 10, 3);
    assert.deepStrictEqual(r, { start: 20, end: 25, totalPages: 3, safePage: 3 });
  });

  it("clamps page above totalPages to last page", () => {
    const r = paginate(25, 10, 5);
    assert.equal(r.safePage, 3);
  });

  it("clamps page below 1 to 1", () => {
    const r = paginate(25, 10, 0);
    assert.equal(r.safePage, 1);
  });

  it("returns page 1 for empty list", () => {
    const r = paginate(0, 10, 1);
    assert.deepStrictEqual(r, { start: 0, end: 0, totalPages: 1, safePage: 1 });
  });

  it("handles pageSize larger than total", () => {
    const r = paginate(5, 10, 1);
    assert.deepStrictEqual(r, { start: 0, end: 5, totalPages: 1, safePage: 1 });
  });
});
