import { test, expect } from "@playwright/test";

// Minimal valid text PDF containing skills, experience, project, and education
function buildSamplePdf(): Buffer {
  const bodyText =
    "BT /F1 12 Tf 50 700 Td (Jane E2E Engineer - 4 years experience) Tj 0 -20 Td " +
    "(Skills: Python, FastAPI, PostgreSQL, React, Docker) Tj 0 -20 Td " +
    "(Projects: CloudHire Platform - built with FastAPI and React) Tj 0 -20 Td " +
    "(Education: B.Tech in Computer Science, 2020) Tj ET";
  const objects = [
    "1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
    "2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
    "3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
    `4 0 obj << /Length ${bodyText.length} >> stream\n${bodyText}\nendstream endobj\n`,
    "5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
  ];
  let pdf = "%PDF-1.4\n";
  const offsets: number[] = [];
  for (const obj of objects) {
    offsets.push(pdf.length);
    pdf += obj;
  }
  const xrefStart = pdf.length;
  pdf += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
  for (const off of offsets) {
    pdf += `${String(off).padStart(10, "0")} 00000 n \n`;
  }
  pdf += `trailer << /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xrefStart}\n%%EOF\n`;
  return Buffer.from(pdf, "utf8");
}

test("end-to-end candidate auth, role guard, resume upload, and interview workflow", async ({ page }) => {
  const uniqueEmail = `e2e_${Date.now()}@example.com`;

  // 1. Register candidate
  await page.goto("/login");
  await page.getByRole("button", { name: /create account/i }).click();
  await page.getByPlaceholder("Alex Rivera").fill("E2E Candidate");
  await page.getByPlaceholder("you@example.com").fill(uniqueEmail);
  await page.getByPlaceholder("Minimum 8 characters").fill("StrongPass123!");
  await page.getByRole("button", { name: /register as candidate/i }).click();

  await expect(page.getByRole("heading", { name: /candidate dashboard/i })).toBeVisible({ timeout: 15000 });

  // 2. Role-based route guard: candidate cannot stay on /admin or /recruiter
  await page.goto("/admin");
  await expect(page).toHaveURL(/\/$/);
  await page.goto("/recruiter");
  await expect(page).toHaveURL(/\/$/);

  // 3. Resume upload & structured extraction display
  await page.goto("/resumes");
  const fileInput = page.locator('input[type="file"]');
  await fileInput.setInputFiles({
    name: "e2e-resume.pdf",
    mimeType: "application/pdf",
    buffer: buildSamplePdf(),
  });
  await expect(page.getByText(/successfully analyzed/i)).toBeVisible({ timeout: 90000 });
  await expect(page.getByText("Professional Summary")).toBeVisible();
  await expect(page.getByText("Technical & Domain Skills")).toBeVisible();
  await expect(page.getByText("python", { exact: true }).first()).toBeVisible();

  // 4. Interview workflow: create -> consent -> start -> answer -> complete -> results
  await page.goto("/interview");
  await page.getByRole("button", { name: /continue to consent/i }).click();
  await page.getByText(/acknowledge the limitations/i).click();
  await page.getByRole("button", { name: /confirm consent/i }).click();
  await page.getByRole("button", { name: /start interview/i }).click();

  await expect(page.getByText(/question 1 of/i)).toBeVisible({ timeout: 90000 });
  await page
    .getByPlaceholder(/type or dictate your response here/i)
    .fill("In our Python and FastAPI backend service we used PostgreSQL indexing and Docker containers to keep latency low.");
  await page.getByRole("button", { name: /submit answer/i }).click();

  await expect(
    page.getByText(/question 2 of|all questions answered/i).first()
  ).toBeVisible({ timeout: 90000 });
  const completeBtn = page.getByRole("button", { name: /complete & view results/i });
  if (await completeBtn.isVisible().catch(() => false)) {
    await completeBtn.click();
  } else {
    await page.getByRole("button", { name: /end & evaluate early/i }).click();
  }

  await expect(page).toHaveURL(/\/results/, { timeout: 90000 });
  await expect(page.getByRole("heading", { name: /evaluation dashboard/i })).toBeVisible();
  await expect(page.getByRole("heading", { name: /category scores/i })).toBeVisible();

  // 5. Logout & login again
  await page.getByTitle("Sign out").click();
  await expect(page).toHaveURL(/\/login/);
  await page.getByPlaceholder("you@example.com").fill(uniqueEmail);
  await page.getByPlaceholder("Minimum 8 characters").fill("StrongPass123!");
  await page.locator("form").getByRole("button", { name: /^sign in$/i }).click();
  await expect(page.getByRole("heading", { name: /candidate dashboard/i })).toBeVisible({ timeout: 15000 });
});
