#!/usr/bin/env node
/**
 * Generic, spec-driven layout capture runner for PIRL (`pirl-implement`).
 *
 * Reads a data-only `capture-spec.json` (URLs, viewports, languages, API mocks,
 * per-state actions, CSS selectors to measure and extra computed-style names),
 * opens a fresh Playwright BrowserContext per (language x state x viewport) to prevent DOM state leaks,
 * writes PNG screenshots and valid UTF-8 measurement JSONs, and fails fast if
 * any required measured selector is missing or has a 0x0 bounding box.
 *
 * Zero package.json dependencies: dynamically resolves `playwright` or
 * `playwright-core` from the target repository or global Node path, returning a
 * clean JSON fallback hint for Playwright MCP if unavailable.
 */

import fs from "node:fs";
import path from "node:path";
import process from "node:process";
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";

const DEFAULT_VIEWPORTS = [
  { name: "desktop", width: 1920, height: 1080 },
  { name: "tablet", width: 768, height: 1024 },
  { name: "mobile", width: 390, height: 844 },
];

const DEFAULT_STYLE_PROPS = [
  "display",
  "visibility",
  "opacity",
  "position",
  "fontSize",
  "lineHeight",
  "overflowX",
  "overflowY",
  "transform",
];

// Computed-style names (camelCase) a spec adds to the defaults through `styleProps`, so a Plan that asks
// for other properties (for example colors) needs no second measurement tool.
function normalizeStyleProps(raw) {
  if (raw === undefined) {
    return [...DEFAULT_STYLE_PROPS];
  }
  if (!Array.isArray(raw)) {
    throw new Error("`styleProps` must be an array of computed-style property names");
  }
  const names = [...DEFAULT_STYLE_PROPS];
  for (const entry of raw) {
    if (typeof entry !== "string" || !/^[a-z][A-Za-z]*$/.test(entry)) {
      throw new Error(`Invalid \`styleProps\` entry ${JSON.stringify(entry)}: expected a camelCase computed-style name such as "color"`);
    }
    if (!names.includes(entry)) {
      names.push(entry);
    }
  }
  return names;
}

function sanitizeSegment(raw) {
  return String(raw || "item")
    .trim()
    .replace(/[^A-Za-z0-9._-]+/g, "-")
    .replace(/^-+|-+$/g, "") || "item";
}

function parseArgs(argv) {
  const args = {
    spec: null,
    out: null,
    prefix: "",
    playwrightPath: null,
    dryRun: false,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const token = argv[i];
    if (token === "--spec" && i + 1 < argv.length) {
      args.spec = argv[++i];
    } else if (token === "--out" && i + 1 < argv.length) {
      args.out = argv[++i];
    } else if (token === "--prefix" && i + 1 < argv.length) {
      args.prefix = argv[++i];
    } else if (token === "--playwright-path" && i + 1 < argv.length) {
      args.playwrightPath = argv[++i];
    } else if (token === "--dry-run") {
      args.dryRun = true;
    } else {
      throw new Error(`Unknown or incomplete argument: ${token}`);
    }
  }
  if (!args.spec) {
    throw new Error("Missing required argument: --spec <capture-spec.json>");
  }
  if (!args.out && !args.dryRun) {
    throw new Error("Missing required argument: --out <layout-run-dir>");
  }
  return args;
}

function normalizeViewports(rawViewports) {
  if (!rawViewports || rawViewports.length === 0) {
    return DEFAULT_VIEWPORTS.map((v) => ({ ...v }));
  }
  if (!Array.isArray(rawViewports)) {
    throw new Error("`viewports` must be an array of { name, width, height }");
  }
  return rawViewports.map((vp, idx) => {
    const width = Number(vp?.width);
    const height = Number(vp?.height);
    if (!Number.isFinite(width) || width <= 0 || !Number.isFinite(height) || height <= 0) {
      throw new Error(`Invalid viewport at index ${idx}: width and height must be positive numbers`);
    }
    const name = vp.name ? String(vp.name) : `${width}x${height}`;
    return { name, width: Math.round(width), height: Math.round(height) };
  });
}

function normalizeLanguages(rawLanguages) {
  if (!rawLanguages || rawLanguages.length === 0) {
    return [{ name: "default", pathPrefix: "", locale: undefined, headers: undefined, localStorage: undefined }];
  }
  if (!Array.isArray(rawLanguages)) {
    throw new Error("`languages` must be an array");
  }
  return rawLanguages.map((entry, idx) => {
    if (typeof entry === "string") {
      return { name: entry, pathPrefix: "", locale: undefined, headers: undefined, localStorage: undefined };
    }
    if (!entry || typeof entry !== "object" || !entry.name) {
      throw new Error(`Invalid language entry at index ${idx}: expected string or object with \`name\``);
    }
    return {
      name: String(entry.name),
      pathPrefix: entry.pathPrefix ? String(entry.pathPrefix) : "",
      locale: entry.locale ? String(entry.locale) : undefined,
      headers: entry.headers && typeof entry.headers === "object" ? entry.headers : undefined,
      localStorage: entry.localStorage && typeof entry.localStorage === "object" ? entry.localStorage : undefined,
    };
  });
}

function resolveTargetUrl(baseUrl, state, lang) {
  if (state.url) {
    return String(state.url);
  }
  if (!baseUrl) {
    throw new Error(`State \`${state.name}\` must define \`url\` when top-level \`baseUrl\` is omitted`);
  }
  const cleanBase = String(baseUrl).replace(/\/+$/, "");
  const prefix = lang.pathPrefix ? `/${String(lang.pathPrefix).replace(/^\/+|\/+$/g, "")}` : "";
  const rawPath = state.path ? String(state.path) : "/";
  const cleanPath = rawPath.startsWith("/") ? rawPath : `/${rawPath}`;
  return `${cleanBase}${prefix}${cleanPath}`;
}

function buildCapturePlan(spec) {
  if (!spec || typeof spec !== "object") {
    throw new Error("Spec file must contain a JSON object");
  }
  if (!Array.isArray(spec.states) || spec.states.length === 0) {
    throw new Error("Spec must define a non-empty `states` array");
  }

  const viewports = normalizeViewports(spec.viewports);
  const viewportByName = new Map(viewports.map((v) => [v.name, v]));
  const languages = normalizeLanguages(spec.languages);
  const langByName = new Map(languages.map((l) => [l.name, l]));
  const defaultFullPage = Boolean(spec.fullPage);
  const defaultWaitUntil = spec.waitUntil ? String(spec.waitUntil) : "networkidle";

  const jobs = [];
  for (let i = 0; i < spec.states.length; i += 1) {
    const state = spec.states[i];
    if (!state || typeof state !== "object" || !state.name) {
      throw new Error(`Invalid state at index ${i}: missing \`name\``);
    }

    let stateViewports = viewports;
    if (Array.isArray(state.viewports) && state.viewports.length > 0) {
      stateViewports = state.viewports.map((vpName) => {
        const found = viewportByName.get(String(vpName));
        if (!found) {
          throw new Error(`State \`${state.name}\` references unknown viewport \`${vpName}\``);
        }
        return found;
      });
    }

    let stateLanguages = languages;
    if (Array.isArray(state.languages) && state.languages.length > 0) {
      stateLanguages = state.languages.map((langName) => {
        const found = langByName.get(String(langName));
        if (!found) {
          throw new Error(`State \`${state.name}\` references unknown language \`${langName}\``);
        }
        return found;
      });
    }

    for (const lang of stateLanguages) {
      const url = resolveTargetUrl(spec.baseUrl, state, lang);
      for (const vp of stateViewports) {
        jobs.push({
          stateName: String(state.name),
          language: lang,
          viewport: vp,
          url,
          fullPage: state.fullPage !== undefined ? Boolean(state.fullPage) : defaultFullPage,
          waitUntil: state.waitUntil ? String(state.waitUntil) : defaultWaitUntil,
          actions: Array.isArray(state.actions) ? state.actions : [],
          measureSelectors: Array.isArray(state.measureSelectors) ? state.measureSelectors.map(String) : [],
          allowZeroBoxSelectors: new Set(
            Array.isArray(state.allowZeroBoxSelectors) ? state.allowZeroBoxSelectors.map(String) : [],
          ),
        });
      }
    }
  }

  return {
    viewports,
    languages: languages.map((l) => l.name),
    mocks: Array.isArray(spec.mocks) ? spec.mocks : [],
    styleProps: normalizeStyleProps(spec.styleProps),
    jobs,
  };
}

async function loadPlaywright(explicitPath) {
  if (explicitPath) {
    const resolved = path.resolve(explicitPath);
    const mod = await import(pathToFileURL(resolved).href);
    return mod.default && mod.default.chromium ? mod.default : mod;
  }

  const candidates = ["playwright", "playwright-core"];
  const localRequire = createRequire(pathToFileURL(path.join(process.cwd(), "package.json")).href);

  for (const pkg of candidates) {
    try {
      const mod = await import(pkg);
      if (mod?.chromium || mod?.default?.chromium) {
        return mod.chromium ? mod : mod.default;
      }
    } catch {
      // Try resolving from cwd/node_modules next.
    }
    try {
      const resolvedPath = localRequire.resolve(pkg);
      const mod = await import(pathToFileURL(resolvedPath).href);
      if (mod?.chromium || mod?.default?.chromium) {
        return mod.chromium ? mod : mod.default;
      }
    } catch {
      // Continue to next candidate.
    }
  }

  const err = new Error(
    "Playwright Node package (`playwright` or `playwright-core`) is not installed or resolvable; " +
      "fall back to Playwright MCP (following the clean-reload and non-zero box rules in layout-verification.instructions.md)",
  );
  err.fallback = "playwright-mcp";
  throw err;
}

async function runAction(page, action) {
  const type = String(action?.type || "");
  if (type === "click") {
    await page.locator(String(action.selector)).first().click();
  } else if (type === "fill") {
    await page.locator(String(action.selector)).first().fill(String(action.value ?? ""));
  } else if (type === "press") {
    if (action.selector) {
      await page.locator(String(action.selector)).first().press(String(action.key));
    } else {
      await page.keyboard.press(String(action.key));
    }
  } else if (type === "hover") {
    await page.locator(String(action.selector)).first().hover();
  } else if (type === "selectOption") {
    await page.locator(String(action.selector)).first().selectOption(action.value);
  } else if (type === "scrollTo") {
    const x = Number(action.x || 0);
    const y = Number(action.y || 0);
    await page.evaluate(([sx, sy]) => window.scrollTo(sx, sy), [x, y]);
  } else if (type === "waitForSelector") {
    await page.waitForSelector(String(action.selector), {
      state: action.state || "visible",
      timeout: Number(action.timeout || 10000),
    });
  } else if (type === "waitForTimeout") {
    await page.waitForTimeout(Number(action.ms || 200));
  } else {
    throw new Error(`Unsupported action type: \`${type}\``);
  }
}

async function registerMocks(context, mocks) {
  for (const mock of mocks) {
    if (!mock || !mock.urlPattern) {
      continue;
    }
    const status = Number(mock.status ?? 200);
    const contentType = mock.contentType ? String(mock.contentType) : "application/json; charset=utf-8";
    const body = typeof mock.body === "string" ? mock.body : JSON.stringify(mock.body ?? {});
    await context.route(String(mock.urlPattern), (route) =>
      route.fulfill({ status, contentType, body }),
    );
  }
}

function buildStem(prefix, job) {
  const parts = [];
  if (prefix) {
    parts.push(sanitizeSegment(prefix));
  }
  if (job.language.name !== "default") {
    parts.push(sanitizeSegment(job.language.name));
  }
  parts.push(sanitizeSegment(job.stateName));
  parts.push(`${job.viewport.width}x${job.viewport.height}`);
  return parts.join("_");
}

async function executePlan(plan, outDir, prefix, playwright) {
  fs.mkdirSync(outDir, { recursive: true });
  const browser = await playwright.chromium.launch({ headless: true });
  const captures = [];
  const zeroBoxErrors = [];

  try {
    for (const job of plan.jobs) {
      const contextOptions = {
        viewport: { width: job.viewport.width, height: job.viewport.height },
      };
      if (job.language.locale) {
        contextOptions.locale = job.language.locale;
      }
      if (job.language.headers) {
        contextOptions.extraHTTPHeaders = job.language.headers;
      }

      const context = await browser.newContext(contextOptions);
      try {
        await registerMocks(context, plan.mocks);
        const page = await context.newPage();

        if (job.language.localStorage) {
          const entries = Object.entries(job.language.localStorage);
          await page.addInitScript((pairs) => {
            for (const [k, v] of pairs) {
              window.localStorage.setItem(k, String(v));
            }
          }, entries);
        }

        await page.goto(job.url, { waitUntil: job.waitUntil });
        for (const action of job.actions) {
          await runAction(page, action);
        }

        const measurements = await page.evaluate(
          ({ selectors, styleProps }) => {
            const docEl = document.documentElement;
            const pageMetrics = {
              url: window.location.href,
              innerWidth: window.innerWidth,
              innerHeight: window.innerHeight,
              scrollWidth: docEl ? docEl.scrollWidth : 0,
              scrollHeight: docEl ? docEl.scrollHeight : 0,
              scrollX: window.scrollX,
              scrollY: window.scrollY,
              horizontalOverflow: docEl ? docEl.scrollWidth > window.innerWidth : false,
            };

            const elements = {};
            for (const sel of selectors) {
              const matches = Array.from(document.querySelectorAll(sel));
              elements[sel] = matches.map((el) => {
                const rect = el.getBoundingClientRect();
                const cs = window.getComputedStyle(el);
                const styles = {};
                for (const prop of styleProps) {
                  // null, not a dropped key, when the browser computes no such property (for example a misspelled name)
                  styles[prop] = cs[prop] ?? null;
                }
                return {
                  x: Math.round(rect.x * 100) / 100,
                  y: Math.round(rect.y * 100) / 100,
                  width: Math.round(rect.width * 100) / 100,
                  height: Math.round(rect.height * 100) / 100,
                  zeroBox: rect.width === 0 || rect.height === 0,
                  textLength: (el.textContent || "").trim().length,
                  styles,
                };
              });
            }
            return { page: pageMetrics, elements };
          },
          { selectors: job.measureSelectors, styleProps: plan.styleProps },
        );

        const stem = buildStem(prefix, job);
        const screenshotFile = path.join(outDir, `${stem}.png`);
        const measurementFile = path.join(outDir, `${stem}.json`);

        await page.screenshot({ path: screenshotFile, fullPage: job.fullPage });

        const captureZeroBoxIssues = [];
        for (const sel of job.measureSelectors) {
          if (job.allowZeroBoxSelectors.has(sel)) {
            continue;
          }
          const items = measurements.elements?.[sel] || [];
          if (items.length === 0) {
            captureZeroBoxIssues.push({
              capture: stem,
              selector: sel,
              reason: "selector matched 0 elements",
            });
          } else if (items.every((item) => item.zeroBox || item.width === 0 || item.height === 0)) {
            captureZeroBoxIssues.push({
              capture: stem,
              selector: sel,
              reason: "measured bounding box is 0x0 (element is hidden or state not opened)",
            });
          }
        }
        zeroBoxErrors.push(...captureZeroBoxIssues);

        const record = {
          state: job.stateName,
          language: job.language.name,
          viewport: job.viewport,
          url: job.url,
          fullPage: job.fullPage,
          screenshot: path.basename(screenshotFile),
          page: measurements.page,
          elements: measurements.elements,
          zeroBoxIssues: captureZeroBoxIssues,
        };
        fs.writeFileSync(measurementFile, `${JSON.stringify(record, null, 2)}\n`, "utf8");

        captures.push({
          stem,
          state: job.stateName,
          language: job.language.name,
          viewport: `${job.viewport.width}x${job.viewport.height}`,
          screenshot: screenshotFile,
          measurement: measurementFile,
          horizontalOverflow: Boolean(measurements.page?.horizontalOverflow),
          zeroBoxIssues: captureZeroBoxIssues.length,
        });
      } finally {
        await context.close();
      }
    }
  } finally {
    await browser.close();
  }

  return { captures, zeroBoxErrors };
}

async function main() {
  try {
    const args = parseArgs(process.argv.slice(2));
    const specPath = path.resolve(args.spec);
    if (!fs.existsSync(specPath)) {
      throw new Error(`Spec file does not exist: ${args.spec}`);
    }
    const rawSpec = JSON.parse(fs.readFileSync(specPath, "utf8"));
    const plan = buildCapturePlan(rawSpec);

    if (args.dryRun) {
      const payload = {
        passed: true,
        dry_run: true,
        viewports: plan.viewports,
        languages: plan.languages,
        style_props: plan.styleProps,
        captures_planned: plan.jobs.map((job) => ({
          stem: buildStem(args.prefix, job),
          state: job.stateName,
          language: job.language.name,
          viewport: `${job.viewport.width}x${job.viewport.height}`,
          url: job.url,
          fullPage: job.fullPage,
          actions_count: job.actions.length,
          measure_selectors: job.measureSelectors,
        })),
      };
      console.log(JSON.stringify(payload, null, 2));
      process.exit(0);
    }

    const playwright = await loadPlaywright(args.playwrightPath);
    const { captures, zeroBoxErrors } = await executePlan(
      plan,
      path.resolve(args.out),
      args.prefix,
      playwright,
    );

    const passed = zeroBoxErrors.length === 0;
    const payload = {
      passed,
      captures_count: captures.length,
      captures,
      zero_box_errors: zeroBoxErrors,
    };
    if (!passed) {
      payload.errors = zeroBoxErrors.map(
        (e) => `${e.capture}: selector \`${e.selector}\` — ${e.reason}`,
      );
    }
    console.log(JSON.stringify(payload, null, 2));
    process.exit(passed ? 0 : 1);
  } catch (err) {
    const payload = {
      passed: false,
      errors: [err instanceof Error ? err.message : String(err)],
    };
    if (err && typeof err === "object" && err.fallback) {
      payload.fallback = err.fallback;
    }
    console.log(JSON.stringify(payload, null, 2));
    process.exit(1);
  }
}

main();
