import { render, screen, fireEvent } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, test, vi, beforeEach } from "vitest";
import { formatDuration, isOverdue } from "../lib/format";
import { classifySeq, mergeEntries } from "../lib/useIncidentSocket";
import { api, setAccessToken } from "../lib/api";
import { StaleBanner } from "../features/incidents/IncidentDetailPage";
import type { Incident, TimelineEntry } from "../lib/types";

const entry = (seq: number) => ({ seq, id: seq }) as TimelineEntry;

describe("format (DSH-TC-17, ACT-TC-31)", () => {
  test("durations", () => {
    expect(formatDuration(3900)).toBe("1h 05m");
    expect(formatDuration(null)).toBe("—");
  });
  test("overdue", () => {
    expect(isOverdue("2000-01-01", "OPEN")).toBe(true);
    expect(isOverdue("2000-01-01", "DONE")).toBe(false);
  });
});

describe("realtime seq handling (RT-TC-16/17)", () => {
  test("classify", () => {
    expect(classifySeq(5, 5)).toBe("drop");
    expect(classifySeq(5, 6)).toBe("apply");
    expect(classifySeq(3, 6)).toBe("gap");
  });
  test("merge keeps order and dedupes", () => {
    expect(mergeEntries([entry(1), entry(3)], [entry(2), entry(3)]).map((e) => e.seq)).toEqual([1, 2, 3]);
  });
});

describe("api client silent refresh (AUTH-TC-21)", () => {
  beforeEach(() => setAccessToken("old"));
  test("retries once after refresh", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ error: { code: "UNAUTHORIZED" } }), { status: 401 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ access_token: "new" }), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ ok: 1 }), { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    await expect(api("/api/v1/incidents")).resolves.toEqual({ ok: 1 });
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(fetchMock.mock.calls[2][1].headers.get("Authorization")).toBe("Bearer new");
  });
});

describe("stale banner (UPD-TC-21)", () => {
  test("shows only when stale", () => {
    const { rerender } = render(<StaleBanner incident={{ stale_update: true } as Incident} />);
    expect(screen.getByRole("status")).toHaveTextContent("No update in 30+ minutes");
    rerender(<StaleBanner incident={{ stale_update: false } as Incident} />);
    expect(screen.queryByRole("status")).toBeNull();
  });
});

describe("declare modal (DSH-TC-18)", () => {
  test("declare button disabled until title and service chosen", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response(JSON.stringify([{ id: 1, name: "API", tier: 1, health: "OPERATIONAL" }]), { status: 200 })),
    );
    const { default: DeclareIncidentModal } = await import("../components/DeclareIncidentModal");
    render(
      <QueryClientProvider client={new QueryClient()}>
        <MemoryRouter>
          <DeclareIncidentModal onClose={() => undefined} />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    const submit = screen.getByRole("button", { name: "Declare" });
    expect(submit).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "DB down" } });
    fireEvent.click(await screen.findByLabelText("API"));
    expect(submit).toBeEnabled();
  });
});
