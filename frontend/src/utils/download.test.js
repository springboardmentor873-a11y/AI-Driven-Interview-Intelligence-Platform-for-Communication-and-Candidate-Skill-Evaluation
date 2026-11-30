import test from "node:test";
import assert from "node:assert/strict";
import { downloadErrorMessage, filenameFromDisposition } from "./download.js";

test("filenameFromDisposition reads a quoted or plain name", () => {
  assert.equal(filenameFromDisposition('attachment; filename="SmartHire-interview-4-2026-11-30.pdf"', "x.pdf"), "SmartHire-interview-4-2026-11-30.pdf");
  assert.equal(filenameFromDisposition("attachment; filename=report.csv", "x.csv"), "report.csv");
});

test("filenameFromDisposition prefers the UTF-8 form and decodes it", () => {
  assert.equal(filenameFromDisposition("attachment; filename=\"a.pdf\"; filename*=UTF-8''r%C3%A9sum%C3%A9.pdf", "x.pdf"), "résumé.pdf");
});

test("filenameFromDisposition never lets a name leave the downloads folder", () => {
  assert.equal(filenameFromDisposition('attachment; filename="../../evil.pdf"', "x.pdf"), ".._.._evil.pdf");
  assert.equal(filenameFromDisposition("attachment; filename*=UTF-8''a%2Fb%5Cc.pdf", "x.pdf"), "a_b_c.pdf");
});

test("filenameFromDisposition falls back when there is nothing usable", () => {
  assert.equal(filenameFromDisposition(undefined, "x.pdf"), "x.pdf");
  assert.equal(filenameFromDisposition("attachment", "x.pdf"), "x.pdf");
  assert.equal(filenameFromDisposition("attachment; filename*=UTF-8''%E0%A4%A", "x.pdf"), "x.pdf");
});

test("downloadErrorMessage reads the message the server sent, even inside a blob", async () => {
  const blob = new Blob([JSON.stringify({ detail: "There are no scored interviews to report yet." })], { type: "application/json" });
  assert.equal(await downloadErrorMessage({ response: { status: 400, data: blob } }), "There are no scored interviews to report yet.");
  assert.equal(await downloadErrorMessage({ response: { status: 400, data: { detail: "Plain." } } }), "Plain.");
});

test("downloadErrorMessage covers a limit, no connection and an odd answer", async () => {
  assert.match(await downloadErrorMessage({ response: { status: 429, data: null } }), /lot of reports/);
  assert.match(await downloadErrorMessage({}), /Could not reach the server/);
  assert.match(await downloadErrorMessage({ response: { status: 500, data: new Blob(["<html>oops</html>"]) } }), /Could not create the report/);
});
