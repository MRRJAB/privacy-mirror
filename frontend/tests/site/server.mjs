// Serves dist-site from a subfolder, like GitHub Pages: static files, no special header, 404.html for the rest.
import process from "node:process";
import { createReadStream, existsSync, statSync } from "node:fs";
import { createServer } from "node:http";
import { URL, fileURLToPath } from "node:url";
import { extname, join, normalize } from "node:path";

const root = fileURLToPath(new URL("../../dist-site", import.meta.url));
const BASE = "/privacy-mirror/";
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png", ".json": "application/json", ".woff2": "font/woff2", ".gz": "application/gzip", ".mp4": "video/mp4" };
createServer((request, response) => {
  const path = decodeURIComponent(new URL(request.url, "http://x").pathname);
  let file = path.startsWith(BASE) ? normalize(join(root, path.slice(BASE.length))) : "";
  if (file.startsWith(root) && existsSync(file) && statSync(file).isDirectory()) file = join(file, "index.html");
  const found = file.startsWith(root) && existsSync(file);
  response.writeHead(found ? 200 : 404, { "content-type": TYPES[extname(found ? file : "404.html")] ?? "application/octet-stream" });
  createReadStream(found ? file : join(root, "404.html")).pipe(response);
}).listen(Number(process.argv[2] ?? 4180), "127.0.0.1");
