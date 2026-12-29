import { Server } from "@modelcontextprotocol/sdk/server/index.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
} from "@modelcontextprotocol/sdk/types.js";
import { chromium, Browser, Page } from "playwright";
import * as crypto from "crypto";
import * as fs from "fs";
import * as path from "path";
import {
  clampDurationMs,
  LogBuffer,
  requireString,
  validateAdfPath,
} from "./helpers.js";

interface Session {
  browser: Browser;
  page: Page;
  logs: LogBuffer;
}

const sessions = new Map<string, Session>();

async function closeAllSessions(): Promise<void> {
  const active = [...sessions.entries()];
  sessions.clear();
  await Promise.allSettled(
    active.map(async ([, session]) => {
      await session.browser.close().catch(() => {});
    })
  );
}

// Create the MCP Server
const server = new Server(
  {
    name: "mcp-server-vamigaweb",
    version: "1.0.0",
  },
  {
    capabilities: {
      tools: {},
    },
  }
);

// Define Tools list
server.setRequestHandler(ListToolsRequestSchema, async () => {
  return {
    tools: [
      {
        name: "launch_emulator",
        description: "Launch the vAmigaWeb emulator and insert a custom local ADF disk.",
        inputSchema: {
          type: "object",
          properties: {
            adfPath: {
              type: "string",
              description: "Absolute path to the local .adf floppy disk image.",
            },
            headful: {
              type: "boolean",
              description: "Show the browser window (useful for debugging).",
            },
          },
          required: ["adfPath"],
        },
      },
      {
        name: "take_screenshot",
        description: "Capture the current visual output of the running Amiga emulator.",
        inputSchema: {
          type: "object",
          properties: {
            sessionId: { type: "string" },
          },
          required: ["sessionId"],
        },
      },
      {
        name: "get_console_logs",
        description: "Return recent browser console logs captured from the emulator session.",
        inputSchema: {
          type: "object",
          properties: {
            sessionId: { type: "string" },
            clear: {
              type: "boolean",
              description: "Clear the log buffer after reading.",
            },
          },
          required: ["sessionId"],
        },
      },
      {
        name: "send_input",
        description: "Simulate keyboard keypresses or joystick triggers in the emulator.",
        inputSchema: {
          type: "object",
          properties: {
            sessionId: { type: "string" },
            key: { type: "string", description: "e.g., 'Space', 'ArrowDown', 'Enter'" },
            durationMs: {
              type: "number",
              description: "How long to hold the key in milliseconds (0-10000).",
            },
          },
          required: ["sessionId", "key"],
        },
      },
      {
        name: "close_session",
        description: "Close the running emulator session and free up resources.",
        inputSchema: {
          type: "object",
          properties: {
            sessionId: { type: "string" },
          },
          required: ["sessionId"],
        },
      },
    ],
  };
});

// Implement Tool Logic
server.setRequestHandler(CallToolRequestSchema, async (request) => {
  const { name, arguments: args } = request.params;

  try {
    switch (name) {
      case "launch_emulator": {
        const adfPath = validateAdfPath(
          args?.adfPath,
          process.env.VAMIGA_ALLOWED_DIR
        );
        const headful = Boolean(args?.headful);

        const sessionId = `amiga_${crypto.randomUUID()}`;
        const browser = await chromium.launch({ headless: !headful });
        try {
          const context = await browser.newContext();
          const page = await context.newPage();

          const logs = new LogBuffer(500);
          page.on("console", (msg) =>
            logs.push(`[Console] ${msg.type()}: ${msg.text()}`)
          );

          // 1. Navigate to vAmigaWeb
          await page.goto("https://vamigaweb.github.io/");

          // Wait for WebAssembly emulator load
          await page.waitForSelector("#canvas", { timeout: 15000 });

          // 2. Perform File Drop Simulation in Page Context
          const buffer = fs.readFileSync(adfPath);
          const fileName = path.basename(adfPath);
          const base64File = buffer.toString("base64");

          await page.evaluate(
            async ({ base64, fileName: dropName }) => {
              const res = await fetch(
                `data:application/octet-stream;base64,${base64}`
              );
              const blob = await res.blob();
              const file = new File([blob], dropName, {
                type: "application/octet-stream",
              });

              const target = document.querySelector("#canvas") || document.body;
              const dataTransfer = new DataTransfer();
              dataTransfer.items.add(file);

              target.dispatchEvent(
                new DragEvent("dragover", {
                  bubbles: true,
                  cancelable: true,
                  dataTransfer,
                })
              );
              target.dispatchEvent(
                new DragEvent("drop", {
                  bubbles: true,
                  cancelable: true,
                  dataTransfer,
                })
              );
            },
            { base64: base64File, fileName }
          );

          sessions.set(sessionId, { browser, page, logs });

          // Give the emulator 3 seconds to spin up and load the bootblock
          await page.waitForTimeout(3000);

          return {
            content: [
              {
                type: "text",
                text: JSON.stringify({
                  status: "success",
                  sessionId,
                  message: `Amiga booted successfully with disk: ${fileName}`,
                }),
              },
            ],
          };
        } catch (err) {
          sessions.delete(sessionId);
          await browser.close().catch(() => {});
          throw err;
        }
      }

      case "take_screenshot": {
        const sessionId = requireString(args?.sessionId, "sessionId");
        const session = sessions.get(sessionId);

        if (!session) {
          throw new Error(`Active session not found for ID: ${sessionId}`);
        }

        const canvas = await session.page.$("#canvas");
        const target = canvas || session.page;
        const screenshotBuffer = await target.screenshot({ type: "png" });

        return {
          content: [
            {
              type: "image",
              data: screenshotBuffer.toString("base64"),
              mimeType: "image/png",
            },
          ],
        };
      }

      case "get_console_logs": {
        const sessionId = requireString(args?.sessionId, "sessionId");
        const clear = Boolean(args?.clear);
        const session = sessions.get(sessionId);

        if (!session) {
          throw new Error(`Active session not found for ID: ${sessionId}`);
        }

        const entries = session.logs.list();
        if (clear) {
          session.logs.clear();
        }

        return {
          content: [
            {
              type: "text",
              text: JSON.stringify({ sessionId, count: entries.length, logs: entries }),
            },
          ],
        };
      }

      case "send_input": {
        const sessionId = requireString(args?.sessionId, "sessionId");
        const key = requireString(args?.key, "key");
        const duration = clampDurationMs(args?.durationMs);

        const session = sessions.get(sessionId);
        if (!session) {
          throw new Error(`Active session not found for ID: ${sessionId}`);
        }

        // Target the canvas element for keystrokes (click fallback if not focusable)
        try {
          await session.page.focus("#canvas");
        } catch {
          await session.page.click("#canvas");
        }

        await session.page.keyboard.down(key);
        try {
          await session.page.waitForTimeout(duration);
        } finally {
          await session.page.keyboard.up(key).catch(() => {});
        }

        return {
          content: [{ type: "text", text: `Sent key press: ${key} for ${duration}ms` }],
        };
      }

      case "close_session": {
        const sessionId = requireString(args?.sessionId, "sessionId");
        const session = sessions.get(sessionId);

        if (!session) {
          throw new Error(`Active session not found for ID: ${sessionId}`);
        }

        try {
          await session.browser.close();
        } finally {
          sessions.delete(sessionId);
        }

        return {
          content: [{ type: "text", text: `Session ${sessionId} closed successfully.` }],
        };
      }

      default:
        throw new Error(`Unsupported tool: ${name}`);
    }
  } catch (error: unknown) {
    const message = error instanceof Error ? error.message : String(error);
    return {
      isError: true,
      content: [{ type: "text", text: message || "Unknown error" }],
    };
  }
});

server.onclose = () => {
  void closeAllSessions();
};

const handleShutdown = () => {
  void closeAllSessions().finally(() => process.exit(0));
};
process.on("SIGINT", handleShutdown);
process.on("SIGTERM", handleShutdown);

// Setup Stdio Transport connection
const transport = new StdioServerTransport();
await server.connect(transport);
console.error("vAmigaWeb MCP Server is running and listening on Stdio!");
