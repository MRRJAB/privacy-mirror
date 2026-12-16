/** Draw a synthetic screenshot in the browser. Credentials are random and assembled here: none of them is real. */
const random = (n: number, alphabet = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789") =>
  Array.from(crypto.getRandomValues(new Uint32Array(n)), (v) => alphabet[v % alphabet.length]).join("");

export async function syntheticScreenshot(): Promise<Blob> {
  const canvas = document.createElement("canvas");
  canvas.width = 1280;
  canvas.height = 720;
  const c = canvas.getContext("2d");
  if (!c) throw new Error("This browser cannot draw the example.");
  c.fillStyle = "#0f1420";
  c.fillRect(0, 0, 1280, 720);
  c.fillStyle = "#1b2233";
  c.fillRect(0, 0, 1280, 44);
  ["#f87171", "#fbbf24", "#34d399"].forEach((color, i) => {
    c.fillStyle = color;
    c.beginPath();
    c.arc(26 + i * 24, 22, 7, 0, 7);
    c.fill();
  });
  const lines: [string, string][] = [
    ["# billing-service/.env", "#7d8aa5"], ["NODE_ENV=production", "#d7deea"],
    [`DATABASE_URL=${"postgres"}://billing:${random(12)}@db.example.com:5432/main`, "#d7deea"],
    [`STRIPE_API_KEY=${"sk"}_live_${random(24)}`, "#d7deea"], [`GITHUB_TOKEN=${"gh"}p_${random(36)}`, "#d7deea"], ["LOG_LEVEL=info", "#d7deea"], ["", ""],
    ["# on-call handover", "#7d8aa5"], ["Contact: Sarah Martin, sarah.martin@example.com, +33 6 12 34 56 78", "#d7deea"],
    ["Refund sent to IBAN FR76 3000 6000 0112 3456 7890 189", "#d7deea"], ["Public help desk: support@example.com", "#d7deea"], ["Next deploy: Thursday, version 2.14.3", "#d7deea"],
  ];
  c.font = "20px Consolas, Menlo, 'DejaVu Sans Mono', monospace";
  lines.forEach(([text, color], i) => {
    c.fillStyle = color;
    c.fillText(text, 40, 100 + i * 48);
  });
  return new Promise((resolve, reject) => canvas.toBlob((b) => (b ? resolve(b) : reject(new Error("This browser cannot draw the example."))), "image/png"));
}
