import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";

describe("App health check", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders the /health response status ok", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          status: "ok",
          database: "ok",
          dry_run: true,
          kill_switch: false,
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      )
    );

    render(<App />);

    await waitFor(() => {
      expect(screen.getByText("API: ok")).toBeInTheDocument();
    });
    expect(screen.getByText("enabled")).toBeInTheDocument();
    expect(screen.getByText("off")).toBeInTheDocument();
  });
});
