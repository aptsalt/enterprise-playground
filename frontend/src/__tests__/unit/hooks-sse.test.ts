import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useSSEGenerate } from "@/lib/hooks/use-sse-generate";

describe("useSSEGenerate", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("finishes when the stream closes without a done event", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response('data: {"type":"chunk","content":"<p>hi</p>"}\n'),
      ),
    );
    const { result } = renderHook(() => useSSEGenerate());

    await act(() => result.current.start({ prompt: "x" } as never));

    expect(result.current.html).toBe("<p>hi</p>");
    expect(result.current.state).toBe("done");
  });
});
