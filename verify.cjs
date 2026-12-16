const {
  chromium,
} = require(require.resolve("@playwright/test", { paths: [__dirname, require("node:path").resolve(__dirname, "../../rm+botlab-all/botlab2/apps/e2e")] }));
(async () => {
  const b = await chromium.launch({ channel: "chrome" });
  try {
    const context = await b.newContext({ viewport: { width: 1450, height: 1000 } });
    const p = await context.newPage();
    p.setDefaultTimeout(13000);
    p.on("pageerror", (e) => console.log(e.message.slice(0, 100)));
    const base = "http://127.0.0.1:18088";
    await p.goto(base + "/login/");
    await p.locator("#username").fill("admin");
    await p
      .locator("#password")
      .fill(require("fs").readFileSync("native/password", "utf8").trim());
    await p.locator("#password").press("Enter");
    await p.waitForURL((url) => !url.pathname.includes("login"));
    const expected = JSON.parse(
      require("node:child_process").execFileSync(".venv/bin/python", [
        "verify_metrics.py",
      ]),
    );
    await p.goto(
      base +
        "/explore/?datasource_type=table&datasource_id=" +
        expected.dataset,
    );
    await p.getByText("Showing 14 of 14 items", { exact: true }).waitFor();
    await p.getByText("Showing 7 of 7 items", { exact: true }).waitFor();
    const editorQuery = p.waitForResponse(
      (r) =>
        r.url().includes("/chart/data") &&
        r.request().postData()?.includes("Contact Reach Rate"),
    );
    await p.goto(base + "/explore/?slice_id=" + expected.example);
    await p.getByPlaceholder("Search Metrics & Columns").waitFor();
    if (!(await editorQuery).ok()) throw Error("Derived chart query failed");
    console.log(
      "PASS: Explore 14 metrics, 7 columns and Contact Reach Rate editor",
    );
    const assert = require("node:assert/strict");
    const editor = await p.context().newPage();
    await editor.goto(base + "/explore/?slice_id=" + expected.speech);
    await editor
      .locator('[data-test="adhoc_filters"]')
      .getByText(/NOT IN/i)
      .last()
      .click();
    await editor.locator('[data-test="Comparator option"]').click();
    await editor
      .locator(".ant-select-item-option")
      .filter({ hasText: /^E$/ })
      .first()
      .click();
    await editor.keyboard.press("Escape");
    await editor
      .getByRole("button", { name: "Save", exact: true })
      .last()
      .click();
    const recalc = editor.waitForResponse(
      (r) =>
        r.url().includes("/chart/data") &&
        r.request().postData()?.includes('"E"'),
    );
    await editor.getByText("Update chart", { exact: true }).last().click();
    const rows = (await (await recalc).json()).result[0].data;
    assert.deepEqual(
      Object.fromEntries(
        rows.map((row) => [row.version_code, row["Connected Call Count"]]),
      ),
      expected.excluded,
    );
    await editor.close();
    console.log("PASS: editable native Label NOT IN F, G, E");
    const seen = new Set();
    p.on("response", async (r) => {
      if (!r.url().includes("/chart/data")) return;
      const q = r.request().postDataJSON();
      const result = await r.json().catch(() => ({}));
      if (!r.ok() || result.result?.[0]?.error)
        console.log("ERROR", JSON.stringify(result).slice(0, 400));
      else if (q.form_data?.slice_id) seen.add(q.form_data.slice_id);
    });
    await p.goto(base + "/superset/dashboard/monitor-demo/");
    await p.waitForTimeout(4000);
    for (let i = 0; i < 7; i++) {
      await p.mouse.move(1050, 700);
      await p.mouse.wheel(0, 710);
      await p.waitForTimeout(550);
    }
    await p.waitForTimeout(1500);
    assert.equal(seen.size, 21);
    const response = await p.evaluate(
      async ({ dataset, measures, start, end }) => {
        const csrf = (
          await (await fetch("/api/v1/security/csrf_token/")).json()
        ).result;
        const data = [];
        for (const filtered of [false, true]) {
          const query = {
            columns: [],
            metrics: measures,
            filters: [],
            row_limit: 100,
          };
          if (filtered) {
            query.filters = [
              ["robot_id", "IN", [10001]],
              ["version_code", "IN", ["V17"]],
              ["intention", "IN", ["A", "C"]],
              ["intention", "NOT IN", ["F", "G"]],
              ["bill_sec", ">", 10],
              ["valid_talk_round", ">=", 3],
              ["call_date", "TEMPORAL_RANGE", start + " : " + end],
            ].map(([col, op, val]) => ({ col, op, val }));
          }
          const res = await fetch("/api/v1/chart/data", {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "X-CSRFToken": csrf,
            },
            body: JSON.stringify({
              datasource: { type: "table", id: dataset },
              queries: [query],
              result_format: "json",
              result_type: "full",
              force: true,
            }),
          });
          const json = await res.json();
          if (!res.ok) throw Error(JSON.stringify(json).slice(0, 500));
          data.push(json.result[0].data[0]);
        }
        return data;
      },
      expected,
    );
    for (const [i, group] of ["full", "subset"].entries()) {
      for (const [name, value] of Object.entries(expected[group])) {
        assert.ok(
          Math.abs(response[i][name] - value) < 1e-6,
          name + " " + response[i][name] + " expected " + value,
        );
      }
      console.log(
        group,
        Object.keys(expected[group]).length,
        "metrics match DuckDB, connected",
        response[i]["Connected Call Count"],
      );
    }
    await p.locator(".ant-select").nth(1).click();
    await p
      .locator(".ant-select-item-option")
      .filter({ hasText: "V17" })
      .first()
      .click();
    await p.keyboard.press("Escape");
    const changed = p.waitForResponse(
      (r) =>
        r.url().includes("/chart/data") &&
        r.request().postData()?.includes("Contacts Dialed") &&
        r.request().postData()?.includes("V17"),
    );
    await p.getByRole("button", { name: "Apply filters" }).click();
    const updated = (await (await changed).json()).result[0].data;
    assert.deepEqual(
      updated.map((row) => row.version_code),
      ["V17"],
    );
    console.log("PASS: 21 chart queries and Version filter", updated);
  } finally {
    await b.close();
  }
})();
