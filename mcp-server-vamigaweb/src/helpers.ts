import * as fs from "fs";
import * as path from "path";

export const MAX_ADF_BYTES = 2 * 1024 * 1024; // 2 MB covers 880 KB DD and 1.76 MB HD ADFs

export function requireString(value: unknown, fieldName: string): string {
  if (typeof value !== "string" || value.trim().length === 0) {
    throw new Error(`Invalid or missing required string argument: ${fieldName}`);
  }
  return value;
}

export function validateAdfPath(rawPath: unknown, allowedDir?: string): string {
  const adfPath = requireString(rawPath, "adfPath");
  if (path.extname(adfPath).toLowerCase() !== ".adf") {
    throw new Error(`ADF path must have an .adf extension: ${adfPath}`);
  }
  if (!fs.existsSync(adfPath)) {
    throw new Error(`ADF file not found at path: ${adfPath}`);
  }

  const realAdfPath = fs.realpathSync(adfPath);
  if (path.extname(realAdfPath).toLowerCase() !== ".adf") {
    throw new Error(`Resolved ADF path must have an .adf extension: ${realAdfPath}`);
  }

  const stat = fs.statSync(realAdfPath);
  if (!stat.isFile()) {
    throw new Error(`ADF path is not a regular file: ${adfPath}`);
  }
  if (stat.size === 0) {
    throw new Error(`ADF file is empty: ${adfPath}`);
  }
  if (stat.size > MAX_ADF_BYTES) {
    throw new Error(
      `ADF file exceeds maximum allowed size (${MAX_ADF_BYTES} bytes): ${stat.size} bytes`
    );
  }

  if (allowedDir && allowedDir.trim().length > 0) {
    const realAllowedDir = fs.realpathSync(allowedDir);
    const rel = path.relative(realAllowedDir, realAdfPath);
    if (rel.startsWith("..") || path.isAbsolute(rel)) {
      throw new Error(
        `ADF path must reside inside VAMIGA_ALLOWED_DIR (${realAllowedDir}): ${realAdfPath}`
      );
    }
  }

  return realAdfPath;
}

export function clampDurationMs(
  value: unknown,
  defaultMs = 100,
  maxMs = 10000
): number {
  if (value === undefined) {
    return defaultMs;
  }
  if (typeof value !== "number" || !Number.isFinite(value)) {
    throw new Error(`Invalid durationMs: expected a finite number, got ${String(value)}`);
  }
  if (value < 0) {
    return 0;
  }
  if (value > maxMs) {
    return maxMs;
  }
  return Math.round(value);
}

export class LogBuffer {
  private readonly maxEntries: number;
  private entries: string[] = [];

  constructor(maxEntries = 500) {
    this.maxEntries = maxEntries;
  }

  push(entry: string): void {
    this.entries.push(entry);
    if (this.entries.length > this.maxEntries) {
      this.entries.splice(0, this.entries.length - this.maxEntries);
    }
  }

  list(): string[] {
    return [...this.entries];
  }

  clear(): void {
    this.entries = [];
  }
}
