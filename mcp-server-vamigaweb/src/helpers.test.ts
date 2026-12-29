import { describe, it } from "node:test";
import * as assert from "node:assert/strict";
import * as fs from "fs";
import * as os from "os";
import * as path from "path";
import {
  clampDurationMs,
  LogBuffer,
  MAX_ADF_BYTES,
  requireString,
  validateAdfPath,
} from "./helpers.js";

function withTempDir(fn: (dir: string) => void): void {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "vamiga-mcp-test-"));
  try {
    fn(dir);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
}

describe("requireString", () => {
  it("accepts non-empty strings", () => {
    assert.equal(requireString("abc", "field"), "abc");
  });

  it("rejects missing, empty, whitespace, and non-string values", () => {
    for (const bad of [undefined, null, "", "   ", 123, {}]) {
      assert.throws(() => requireString(bad, "field"));
    }
  });
});

describe("clampDurationMs", () => {
  it("uses default when undefined and preserves explicit 0", () => {
    assert.equal(clampDurationMs(undefined), 100);
    assert.equal(clampDurationMs(0), 0);
  });

  it("clamps negative and oversized values", () => {
    assert.equal(clampDurationMs(-50), 0);
    assert.equal(clampDurationMs(999999), 10000);
    assert.equal(clampDurationMs(123.6), 124);
  });

  it("rejects NaN, Infinity, and non-numbers", () => {
    for (const bad of [Number.NaN, Number.POSITIVE_INFINITY, "100", null]) {
      assert.throws(() => clampDurationMs(bad));
    }
  });
});

describe("LogBuffer", () => {
  it("caps stored entries and clears", () => {
    const buf = new LogBuffer(3);
    buf.push("a");
    buf.push("b");
    buf.push("c");
    buf.push("d");
    assert.deepEqual(buf.list(), ["b", "c", "d"]);
    buf.clear();
    assert.deepEqual(buf.list(), []);
  });
});

describe("validateAdfPath", () => {
  it("accepts valid .adf file inside allowed dir", () => {
    withTempDir((dir) => {
      const adf = path.join(dir, "demo.adf");
      fs.writeFileSync(adf, Buffer.alloc(1024, 1));
      assert.equal(validateAdfPath(adf, dir), fs.realpathSync(adf));
    });
  });

  it("rejects non-.adf extensions, missing files, directories, empty and oversized files", () => {
    withTempDir((dir) => {
      const txt = path.join(dir, "notes.txt");
      fs.writeFileSync(txt, "hi");
      assert.throws(() => validateAdfPath(txt));

      assert.throws(() => validateAdfPath(path.join(dir, "missing.adf")));

      const sub = path.join(dir, "folder.adf");
      fs.mkdirSync(sub);
      assert.throws(() => validateAdfPath(sub));

      const empty = path.join(dir, "empty.adf");
      fs.writeFileSync(empty, Buffer.alloc(0));
      assert.throws(() => validateAdfPath(empty));

      const big = path.join(dir, "big.adf");
      fs.writeFileSync(big, Buffer.alloc(MAX_ADF_BYTES + 1, 1));
      assert.throws(() => validateAdfPath(big));
    });
  });

  it("rejects files outside VAMIGA_ALLOWED_DIR including symlinks", () => {
    withTempDir((root) => {
      const allowed = path.join(root, "allowed");
      const outside = path.join(root, "outside");
      fs.mkdirSync(allowed);
      fs.mkdirSync(outside);

      const outsideAdf = path.join(outside, "secret.adf");
      fs.writeFileSync(outsideAdf, Buffer.alloc(512, 1));
      assert.throws(() => validateAdfPath(outsideAdf, allowed));

      const link = path.join(allowed, "escape.adf");
      fs.symlinkSync(outsideAdf, link);
      assert.throws(() => validateAdfPath(link, allowed));
    });
  });
});
