import { expect, test } from "@playwright/test";

// The five rooms own their first-turn copy. The personas own the scripted
// replies; this file pins the room chrome that must not collapse back to one
// generic welcome (#355). The strings are the browser contract mirror of
// `web/src/data/subjects.ts`; update both together.
const ROOMS = [
  {
    slug: "defence-against-the-dark-arts",
    name: "Defence Against the Dark Arts",
    professor: "Professor Alistair Crane",
    greeting:
      "Welcome to the Defence room. Caution first: know what could go wrong before the wand moves.",
    abstain:
      "Caution applies here too: an answer without evidence is worse than none.",
    source: "the department's notes or the reference books",
    placeholder: "Ask about a defence…",
  },
  {
    slug: "potions",
    name: "Potions",
    professor: "Professor Edith Vale",
    greeting:
      "Welcome to the Potions room. The measure comes before the flame, and a guess is not a method.",
    abstain: "A method without a source is only an assertion.",
    source: "the reference books",
    placeholder: "Ask about a potion…",
  },
  {
    slug: "transfiguration",
    name: "Transfiguration",
    professor: "Professor Marcus Hale",
    greeting:
      "Welcome to the Transfiguration room. Name the original form and the intended form before the wand.",
    abstain: "A change needs a form to start from.",
    source: "the reference books",
    placeholder: "Ask what a thing must become…",
  },
  {
    slug: "charms",
    name: "Charms",
    professor: "Professor Priya Raman",
    greeting:
      "Welcome to the Charms room. Say why the effect should work before you cast.",
    abstain: "An effect without a principle behind it is only noise.",
    source: "the reference books",
    placeholder: "Ask why a charm should work…",
  },
  {
    slug: "herbology",
    name: "Herbology",
    professor: "Professor Nell Ashby",
    greeting:
      "Welcome to the Herbology room. Look at the soil before the book.",
    abstain: "The bed comes before the answer.",
    source: "the reference books",
    placeholder: "Ask about a plant…",
  },
];

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    window.localStorage.setItem("owl.student.name", "Test Student");
  });
});

for (const room of ROOMS) {
  test(`${room.name} opens with its own professor and room copy`, async ({
    page,
  }) => {
    await page.goto(`/venue/${room.slug}`);
    await expect(
      page.getByRole("heading", { level: 1, name: room.name }),
    ).toBeVisible();
    await expect(page.locator(".venue-professor")).toHaveText(room.professor);
    await expect(page.locator(".chat-text").first()).toContainText(
      room.greeting,
    );
    await expect(page.getByPlaceholder(room.placeholder)).toBeVisible();
    await expect(
      page.locator(".venue-head .silhouette svg").first(),
    ).toBeVisible();
  });
}

test("the five rooms keep distinct copy, accents and silhouettes", async ({
  page,
}) => {
  const greetings: string[] = [];
  const accents: string[] = [];
  const silhouettes: string[] = [];

  for (const room of ROOMS) {
    await page.goto(`/venue/${room.slug}`);
    greetings.push((await page.locator(".chat-text").first().innerText()).trim());
    accents.push(
      await page
        .locator("main.venue")
        .evaluate((element) =>
          getComputedStyle(element).getPropertyValue("--accent").trim(),
        ),
    );
    silhouettes.push(
      (
        await page.locator(".venue-head .silhouette svg").first().innerHTML()
      ).replace(/sil-(rim|clip)-[A-Za-z0-9_-]+/g, "sil-$1"),
    );
  }

  expect(new Set(greetings).size).toBe(ROOMS.length);
  expect(new Set(accents).size).toBe(ROOMS.length);
  expect(new Set(silhouettes).size).toBe(ROOMS.length);
});

test("the DADA abstain keeps the card refusal and the room note", async ({
  page,
}) => {
  await page.goto("/venue/defence-against-the-dark-arts");
  await page.getByLabel("Your question").fill("What is the capital of France?");
  await page.getByRole("button", { name: "Ask" }).click();
  // The full suite can be slower than one spec, so wait on the DOM nodes
  // rather than a page-wide text match with the default timeout.
  await expect(page.locator(".chat-text").last()).toContainText(/confirm/i, {
    timeout: 15_000,
  });
  await expect(page.locator(".abstain-note")).toContainText(
    "Caution applies here too: an answer without evidence is worse than none.",
    { timeout: 15_000 },
  );
});

const ABSTAIN_ANSWER = "That is not something I can confirm. I will not guess at it.";
const ABSTAIN_SSE = [
  'event: mode\ndata: {"mode":"abstain"}\n\n',
  `event: final\ndata: {"answer":${JSON.stringify(ABSTAIN_ANSWER)},"citations":[],"abstained":true,"scope":null,"mode":"abstain"}\n\n`,
].join("");

test("each room shows its own abstain note beside the card refusal", async ({
  page,
}) => {
  await page.route("**/v1/chat/stream", (route) => {
    // The stream is a credentialed cross-origin POST, so answer the preflight
    // explicitly; fulfilling it with the SSE body would fail the fetch.
    if (route.request().method() === "OPTIONS") {
      return route.fulfill({
        status: 204,
        headers: {
          "access-control-allow-origin": "http://127.0.0.1:5500",
          "access-control-allow-credentials": "true",
          "access-control-allow-methods": "POST, OPTIONS",
          "access-control-allow-headers": "content-type",
        },
      });
    }
    return route.fulfill({
      status: 200,
      headers: {
        "content-type": "text/event-stream",
        "access-control-allow-origin": "http://127.0.0.1:5500",
        "access-control-allow-credentials": "true",
      },
      body: ABSTAIN_SSE,
    });
  });

  for (const room of ROOMS) {
    await page.goto(`/venue/${room.slug}`);
    await page.getByLabel("Your question").fill("What is off topic?");
    await page.getByRole("button", { name: "Ask" }).click();
    await expect(page.locator(".chat-text").last()).toHaveText(ABSTAIN_ANSWER, {
      timeout: 10_000,
    });
    const note = page.locator(".abstain-note");
    await expect(note).toContainText(room.abstain);
    await expect(note).toContainText(
      `I could not ground it in ${room.source}.`,
    );
  }
});

test("a practice abstain names the sources for this room, not the books", async ({
  page,
}) => {
  await page.route("**/v1/chat/stream", (route) => {
    if (route.request().method() === "OPTIONS") {
      return route.fulfill({
        status: 204,
        headers: {
          "access-control-allow-origin": "http://127.0.0.1:5500",
          "access-control-allow-credentials": "true",
          "access-control-allow-methods": "POST, OPTIONS",
          "access-control-allow-headers": "content-type",
        },
      });
    }
    return route.fulfill({
      status: 200,
      headers: {
        "content-type": "text/event-stream",
        "access-control-allow-origin": "http://127.0.0.1:5500",
        "access-control-allow-credentials": "true",
      },
      body: ABSTAIN_SSE,
    });
  });

  await page.goto("/venue/defence-against-the-dark-arts");
  await page.getByRole("tab", { name: "Practice" }).click();
  await page.getByLabel("Your question").fill("Give me a practice question.");
  await page.getByRole("button", { name: "Practise" }).click();
  const note = page.locator(".abstain-note");
  await expect(note).toContainText(
    "I could not ground it in the sources for this room.",
    { timeout: 10_000 },
  );
  await expect(note).not.toContainText("reference books");
});
